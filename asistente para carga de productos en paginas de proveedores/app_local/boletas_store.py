"""Boletas de proveedor: leer lo que llego y dejarlo listo para que alguien de el OK.

Una boleta pendiente es un archivo en `boletas/pendientes/`. Lo escribe quien lee la foto,
con los renglones tal como figuran en el papel. Este modulo nunca lee fotos: hace las
cuentas, le pregunta a Dux como esta el producto hoy, y arma lo que se muestra en pantalla.

La conversion de unidades se calcula **aca**, no viene hecha en el archivo: el archivo trae
la cantidad y el precio del papel mas el factor, y de ahi salen la cantidad y el precio que
van a Dux. Asi no puede pasar que el stock quede bien y la plata quede multiplicada.
"""

from __future__ import annotations

import json
import os
import re
from datetime import datetime, timezone
from pathlib import Path

# La sucursal es a nombre de quien queda la compra en Dux; el deposito es donde entra la
# mercaderia. Son cosas distintas y no se llaman igual: la sucursal 1 "CASA CENTRAL TATIANA"
# es la de San Jorge, y la 4 "FRANCISCO GABRIEL CARENA" no es un local.
DEPOSITOS = {
    "SAN JORGE": {
        "id_deposito": 10752,
        "nombre": "DEPOSITO SAN JORGE",
        "id_sucursal": 1,
        "id_personal": 6341352,
    },
    "EL TREBOL": {
        "id_deposito": 10754,
        "nombre": "DEPOSITO EL TREBOL",
        "id_sucursal": 2,
        "id_personal": 6440418,
    },
}

DUX_BASE_V2 = "https://erp.duxsoftware.com.ar/WSERP/rest/services/v2"

# Medido contra la cuenta el 2026-10-20: "FACTURA A", "FACTURA B" y "FACTURA C" devuelven
# 400 "Comprobante no reconocido.". El valor que acepta es "FACTURA", a secas.
TIPO_COMPROBANTE = "FACTURA"

ID_EMPRESA = 5462

# Un renglon "excluido" lo saco la persona a proposito (no llego, lo devolvio): no se carga
# pero tampoco frena. Los otros dos son dudas sin resolver, y esas si frenan.
ESTADOS_QUE_NO_SE_CARGAN = {"dudoso", "sin-equivalencia", "excluido"}
ESTADOS_SIN_RESOLVER = {"dudoso", "sin-equivalencia"}


def boletas_dir(root: Path) -> Path:
    return root / "boletas"


def pendientes_dir(root: Path) -> Path:
    return boletas_dir(root) / "pendientes"


def cargadas_dir(root: Path) -> Path:
    return boletas_dir(root) / "cargadas"


def _dux_get(path: str, params: dict) -> dict:
    """GET contra la v2 de Dux.

    Va con `requests` a proposito: `urllib` recibe 403 de Cloudflare (error 1010) en estas
    rutas, sin importar el token.
    """
    import requests  # import tardio: el resto del asistente anda sin esta libreria

    token = os.environ.get("DUX_TOKEN", "").strip()
    if not token:
        raise ValueError("Falta DUX_TOKEN en el .env. Sin eso no se puede preguntarle nada a Dux.")

    response = requests.get(
        DUX_BASE_V2 + path,
        headers={"Authorization": f"Bearer {token}", "Accept": "application/json"},
        params=params,
        timeout=45,
    )
    response.raise_for_status()
    return response.json()


def _numero(valor, por_defecto: float = 0.0) -> float:
    try:
        return float(valor)
    except (TypeError, ValueError):
        return por_defecto


def _redondear(valor: float, decimales: int = 2) -> float:
    return round(valor + 0.0, decimales)


def boleta_id_desde_archivo(path: Path) -> str:
    return path.stem


def listar_pendientes(root: Path) -> list[dict]:
    carpeta = pendientes_dir(root)
    if not carpeta.exists():
        return []

    resumenes = []
    for path in sorted(carpeta.glob("*.json")):
        try:
            boleta = json.loads(path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            resumenes.append({
                "id": boleta_id_desde_archivo(path),
                "roto": True,
                "detalle": "No se pudo leer el archivo.",
            })
            continue

        papel = boleta.get("papel", {}) if isinstance(boleta.get("papel"), dict) else {}
        renglones = boleta.get("renglones", []) if isinstance(boleta.get("renglones"), list) else []
        resumenes.append({
            "id": boleta_id_desde_archivo(path),
            "distribuidor": papel.get("distribuidor", ""),
            "numero": papel.get("numero", ""),
            "fecha": papel.get("fecha", ""),
            "sucursal": papel.get("sucursal", ""),
            "total_impreso": _numero(papel.get("total_impreso")),
            "renglones": len(renglones),
            "listos": len([r for r in renglones if r.get("estado") == "listo"]),
            "a_revisar": len([r for r in renglones if r.get("estado") in ESTADOS_QUE_NO_SE_CARGAN]),
            "enviando": bool(boleta.get("enviando")),
        })
    return resumenes


def leer_pendiente(root: Path, boleta_id: str) -> dict | None:
    path = ruta_pendiente(root, boleta_id)
    if path is None or not path.exists():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def ruta_pendiente(root: Path, boleta_id: str) -> Path | None:
    """Resuelve el archivo de una boleta sin dejar salir del directorio."""
    limpio = re.sub(r"[^A-Za-z0-9._-]", "", str(boleta_id or ""))
    if not limpio or limpio != str(boleta_id):
        return None
    return pendientes_dir(root) / f"{limpio}.json"


def preparar_renglones(boleta: dict) -> list[dict]:
    """Las cuentas de cada renglon, sin tocar Dux. Es la parte que se puede probar sola."""
    preparados = []
    for indice, renglon in enumerate(boleta.get("renglones", [])):
        if not isinstance(renglon, dict):
            continue

        cantidad_papel = _numero(renglon.get("cantidad_papel"))
        precio_papel = _numero(renglon.get("precio_papel"))
        porc_descuento = _numero(renglon.get("porc_descuento"))
        factor = _numero(renglon.get("factor"), 1.0) or 1.0

        importe_papel = renglon.get("importe_papel")
        importe_papel = _numero(importe_papel) if importe_papel is not None else cantidad_papel * precio_papel

        cantidad_dux = cantidad_papel * factor
        precio_dux = precio_papel / factor if factor else precio_papel

        # El importe no puede cambiar por convertir la unidad: si cambia, la conversion esta mal.
        importe_convertido = cantidad_dux * precio_dux
        conversion_sana = abs(importe_convertido - cantidad_papel * precio_papel) < 0.01

        # El importe impreso ya viene con la bonificacion aplicada, asi que hay que restarla.
        bruto = cantidad_papel * precio_papel
        esperado = _redondear(bruto - bruto * porc_descuento / 100.0)
        cierra = abs(esperado - _redondear(importe_papel)) <= 0.05

        estado = str(renglon.get("estado") or "listo")
        if not renglon.get("cod_item"):
            estado = "sin-equivalencia"
        elif not conversion_sana:
            estado = "dudoso"

        preparados.append({
            "indice": indice,
            "texto_papel": renglon.get("texto_papel", ""),
            "cantidad_papel": cantidad_papel,
            "precio_papel": precio_papel,
            "importe_papel": _redondear(importe_papel),
            "importe_calculado": esperado,
            "renglon_cierra": cierra,
            "porc_descuento": porc_descuento,
            "porc_iva": _numero(renglon.get("porc_iva")),
            "cod_item": str(renglon.get("cod_item") or ""),
            "item_dux": renglon.get("item_dux", ""),
            "factor": factor,
            "motivo_factor": renglon.get("motivo_factor", ""),
            "cantidad_dux": _redondear(cantidad_dux, 4),
            "precio_dux": _redondear(precio_dux, 4),
            "estado": estado,
            "nota": renglon.get("nota", ""),
            "se_carga": estado not in ESTADOS_QUE_NO_SE_CARGAN,
        })
    return preparados


def control_del_total(boleta: dict, renglones: list[dict]) -> dict:
    """La suma de los renglones contra el total impreso en el papel.

    Se compara el neto (lo que suman los renglones con su descuento) y el total con IVA por
    separado, porque hay distribuidoras que facturan con IVA discriminado y otras no.
    """
    neto = 0.0
    con_iva = 0.0
    for renglon in renglones:
        base = renglon["cantidad_papel"] * renglon["precio_papel"]
        base -= base * renglon["porc_descuento"] / 100.0
        neto += base
        con_iva += base + base * renglon["porc_iva"] / 100.0

    total_impreso = _numero((boleta.get("papel") or {}).get("total_impreso"))
    tolerancia = max(0.05, abs(total_impreso) * 0.0001)

    cierra_neto = abs(neto - total_impreso) <= tolerancia
    cierra_con_iva = abs(con_iva - total_impreso) <= tolerancia

    return {
        "neto": _redondear(neto),
        "con_iva": _redondear(con_iva),
        "total_impreso": _redondear(total_impreso),
        "cierra": bool(cierra_neto or cierra_con_iva),
        "cierra_por": "neto" if cierra_neto else ("con IVA" if cierra_con_iva else ""),
        "diferencia": _redondear(min(abs(neto - total_impreso), abs(con_iva - total_impreso))),
        "renglones_que_no_cierran": [r["indice"] for r in renglones if not r["renglon_cierra"]],
    }


def estado_en_dux(cod_items: list[str], id_deposito: int) -> dict:
    """Stock y costo de cada producto, pedidos a Dux en el momento.

    Se pide producto por producto con `/items?cod_item=`, que trae el stock de todos los
    depositos y ademas el costo. `/stock?cod_item=` devuelve 404 y `/stock?id_deposito=`
    obliga a recorrer los 5254 renglones del deposito.
    """
    resultado = {}
    for cod_item in cod_items:
        if not cod_item or cod_item in resultado:
            continue
        try:
            datos = _dux_get("/items", {"cod_item": cod_item}).get("datos") or []
        except Exception as error:  # noqa: BLE001 - lo que falle se muestra en pantalla
            resultado[cod_item] = {"error": str(error)}
            continue

        if not datos:
            resultado[cod_item] = {"error": "Dux no tiene ese codigo."}
            continue

        item = datos[0]
        stock_deposito = None
        for fila in item.get("stock") or []:
            if fila.get("id") == id_deposito:
                stock_deposito = _numero(fila.get("stock_real"))
                break

        resultado[cod_item] = {
            "item": item.get("item", ""),
            "stock": stock_deposito,
            "costo": _numero(item.get("costo")),
            "habilitado": bool(item.get("habilitado")),
        }
    return resultado


def armar_vista(root: Path, boleta_id: str, con_dux: bool = True) -> dict | None:
    """Todo lo que necesita la pantalla para una boleta."""
    boleta = leer_pendiente(root, boleta_id)
    if boleta is None:
        return None

    papel = boleta.get("papel", {}) if isinstance(boleta.get("papel"), dict) else {}
    sucursal = str(papel.get("sucursal") or "").upper()
    deposito = DEPOSITOS.get(sucursal, {})

    renglones = preparar_renglones(boleta)
    total = control_del_total(boleta, renglones)

    aviso_dux = ""
    if con_dux and deposito:
        try:
            estado = estado_en_dux([r["cod_item"] for r in renglones], deposito["id_deposito"])
        except ValueError as error:
            estado, aviso_dux = {}, str(error)
        for renglon in renglones:
            info = estado.get(renglon["cod_item"], {})
            renglon["stock_ahora"] = info.get("stock")
            renglon["costo_dux"] = info.get("costo")
            renglon["item_en_dux"] = info.get("item", "")
            renglon["problema_dux"] = info.get("error", "")
            if renglon["stock_ahora"] is not None and renglon["se_carga"]:
                renglon["stock_despues"] = _redondear(renglon["stock_ahora"] + renglon["cantidad_dux"], 4)
            else:
                renglon["stock_despues"] = None
            # El costo es de donde salen los precios de gondola: si cambia mucho, se avisa.
            costo = renglon.get("costo_dux")
            renglon["costo_sospechoso"] = bool(
                costo and renglon["precio_dux"] and (
                    renglon["precio_dux"] > costo * 3 or renglon["precio_dux"] < costo / 3
                )
            )

    id_sucursal, id_personal = quien_carga(papel, deposito)
    sin_resolver = [r for r in renglones if r["estado"] in ESTADOS_SIN_RESOLVER]
    se_cargan = [r for r in renglones if r["se_carga"]]
    return {
        "id": boleta_id,
        "papel": papel,
        "deposito": deposito,
        "renglones": renglones,
        "total": total,
        "a_revisar": len(sin_resolver),
        "excluidos": len([r for r in renglones if r["estado"] == "excluido"]),
        "se_cargan": len(se_cargan),
        "enviando": bool(boleta.get("enviando")),
        "leido_a_las": datetime.now().strftime("%H:%M"),
        "id_sucursal": id_sucursal,
        "id_personal": id_personal,
        "opciones": opciones_de_quien() if con_dux else {"sucursales": [], "personales": []},
        "aviso_dux": aviso_dux,
        "puede_cargar": bool(
            deposito
            and total["cierra"]
            and not sin_resolver
            and not boleta.get("enviando")
            and se_cargan
        ),
    }


def buscar_duplicado(id_proveedor: int, fecha: str, total: float) -> dict:
    """Busca si esa compra ya esta en Dux.

    Igual = mismo proveedor y mismo total: no se carga.
    Parecida = mismo proveedor, fecha cerca y total a menos del 5%: se avisa y decide la persona.
    """
    if not id_proveedor or not fecha:
        return {"consultado": False, "iguales": [], "parecidas": []}

    dia = datetime.strptime(fecha, "%Y-%m-%d")
    desde = dia.replace(day=1).strftime("%Y-%m-%d")
    hasta = datetime.now().strftime("%Y-%m-%d")

    datos = _dux_get("/compras", {
        "id_proveedor": id_proveedor,
        "fecha_desde": desde,
        "fecha_hasta": max(hasta, fecha),
        "limit": 50,
    }).get("datos") or []

    iguales, parecidas = [], []
    for compra in datos:
        total_compra = _numero((compra.get("montos") or {}).get("total"))
        resumen = {
            "fecha": compra.get("fecha", ""),
            "total": total_compra,
            "nro_comprobante": compra.get("nro_comprobante", ""),
            "id_compra": compra.get("id_compra"),
        }
        if abs(total_compra - total) < 0.5:
            iguales.append(resumen)
        elif total and abs(total_compra - total) / total < 0.05:
            parecidas.append(resumen)

    return {"consultado": True, "iguales": iguales, "parecidas": parecidas}


def marcar_enviando(root: Path, boleta_id: str) -> bool:
    """Deja escrito en el disco que esta boleta se esta mandando.

    Es el freno contra cargar dos veces: Dux no tiene forma de borrar una compra, asi que un
    doble click o un F5 dejarian un duplicado que despues hay que arreglar a mano.
    """
    path = ruta_pendiente(root, boleta_id)
    if path is None or not path.exists():
        return False

    boleta = json.loads(path.read_text(encoding="utf-8"))
    if boleta.get("enviando"):
        return False

    boleta["enviando"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    path.write_text(json.dumps(boleta, ensure_ascii=False, indent=2), encoding="utf-8")
    return True


def buscar_productos(root: Path, texto: str, limite: int = 12) -> list[dict]:
    """Busca productos en el catalogo de Buena Vida para que la persona elija uno.

    Es el catalogo guardado, no Dux: responde al toque y alcanza, porque lo unico que hace
    falta de aca es el codigo. El nombre y el stock de verdad se releen de Dux despues.
    """
    palabras = [p for p in re.split(r"\s+", (texto or "").strip().upper()) if p]
    if not palabras:
        return []

    path = root / "datos" / "catalogo_buena_vida.json"
    if not path.exists():
        return []

    productos = json.loads(path.read_text(encoding="utf-8")).get("productos", [])
    encontrados = []
    for producto in productos:
        nombre = str(producto.get("producto") or "").upper()
        if all(palabra in nombre for palabra in palabras):
            encontrados.append({
                "cod_item": str(producto.get("codigo") or ""),
                "producto": producto.get("producto", ""),
                "proveedor": producto.get("proveedor", ""),
            })
            if len(encontrados) >= limite:
                break
    return encontrados


def editar_renglon(root: Path, boleta_id: str, indice: int, accion: str, cod_item: str = "", factor: float | None = None) -> dict:
    """Arregla un renglon desde la pantalla: elegir el producto, excluirlo, o volver atras."""
    path = ruta_pendiente(root, boleta_id)
    if path is None or not path.exists():
        return {"ok": False, "error": "No encontre esa boleta."}

    boleta = json.loads(path.read_text(encoding="utf-8"))
    renglones = boleta.get("renglones", [])
    if not isinstance(indice, int) or indice < 0 or indice >= len(renglones):
        return {"ok": False, "error": "Ese renglon no existe."}

    renglon = renglones[indice]
    if accion == "asignar":
        if not cod_item:
            return {"ok": False, "error": "Falta el codigo del producto."}
        renglon["cod_item"] = str(cod_item)
        renglon["estado"] = "listo"
        renglon["nota"] = ""
        renglon["elegido_a_mano"] = True
        if factor:
            renglon["factor"] = factor
    elif accion == "excluir":
        renglon["estado"] = "excluido"
        renglon["nota"] = "Marcado a mano: no entra al stock."
    elif accion == "volver":
        renglon["estado"] = "dudoso" if renglon.get("cod_item") else "sin-equivalencia"
        renglon.pop("elegido_a_mano", None)
    else:
        return {"ok": False, "error": "No se que hacer con eso."}

    path.write_text(json.dumps(boleta, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"ok": True}


def quien_carga(papel: dict, deposito: dict) -> tuple[int, int]:
    """A nombre de que sucursal y de que persona queda la compra.

    Sale del local, salvo que alguien lo haya cambiado a mano en la pantalla.
    """
    return (
        int(papel.get("id_sucursal") or deposito.get("id_sucursal") or 0),
        int(papel.get("id_personal") or deposito.get("id_personal") or 0),
    )


def opciones_de_quien() -> dict:
    """Las sucursales y las personas que tiene la cuenta, para poder elegir."""
    try:
        sucursales = [
            {"id": s.get("id_sucursal"), "nombre": s.get("sucursal") or s.get("nombre") or ""}
            for s in (_dux_get("/sucursales", {"limit": 50}).get("datos") or [])
        ]
        personales = [
            {"id": p.get("id_personal"), "nombre": p.get("personal") or p.get("nombre") or ""}
            for p in (_dux_get("/personales", {"limit": 50}).get("datos") or [])
            if (p.get("personal") or p.get("nombre"))
        ]
    except Exception:  # noqa: BLE001 - sin esto la pantalla igual sirve
        return {"sucursales": [], "personales": []}
    return {"sucursales": sucursales, "personales": personales}


def guardar_quien(root: Path, boleta_id: str, id_sucursal: int, id_personal: int) -> dict:
    path = ruta_pendiente(root, boleta_id)
    if path is None or not path.exists():
        return {"ok": False, "error": "No encontre esa boleta."}
    boleta = json.loads(path.read_text(encoding="utf-8"))
    if id_sucursal:
        boleta.setdefault("papel", {})["id_sucursal"] = int(id_sucursal)
    if id_personal:
        boleta.setdefault("papel", {})["id_personal"] = int(id_personal)
    path.write_text(json.dumps(boleta, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"ok": True}


def armar_compra(vista: dict) -> dict:
    """El cuerpo del POST, armado desde lo que se vio en pantalla."""
    papel = vista["papel"]
    deposito = vista["deposito"]
    id_sucursal, id_personal = quien_carga(papel, deposito)
    return {
        "id_empresa": ID_EMPRESA,
        "id_sucursal": id_sucursal,
        "id_deposito": deposito["id_deposito"],
        "id_personal": id_personal,
        "id_proveedor": papel["id_proveedor"],
        "fecha": papel["fecha"],
        "tipo_comprobante": TIPO_COMPROBANTE,
        "nro_comprobante": str(papel.get("numero") or ""),
        "observaciones": f"Cargado desde el asistente. Papel: {papel.get('tipo') or ''} {papel.get('numero') or ''}".strip(),
        "productos": [
            {
                "cod_item": renglon["cod_item"],
                "ctd": renglon["cantidad_dux"],
                "precio_unitario": renglon["precio_dux"],
                "porc_descuento": renglon["porc_descuento"],
            }
            for renglon in vista["renglones"]
            if renglon["se_carga"]
        ],
    }


def cargar_en_dux(root: Path, boleta_id: str) -> dict:
    """Manda la compra a Dux. Una sola vez, y con freno de duplicados.

    Dux no tiene forma de borrar una compra, asi que todo el cuidado esta antes del POST:
    se revisa que la pantalla diera el visto bueno, que esa compra no este ya en Dux, y se
    deja marcado en el disco que se esta mandando.
    """
    vista = armar_vista(root, boleta_id)
    if vista is None:
        return {"ok": False, "error": "No encontre esa boleta."}
    if not vista["puede_cargar"]:
        return {"ok": False, "error": "La boleta todavia no esta lista para cargar."}

    papel = vista["papel"]
    duplicado = buscar_duplicado(
        papel.get("id_proveedor"), papel.get("fecha", ""), _numero(papel.get("total_impreso"))
    )
    if duplicado["iguales"]:
        igual = duplicado["iguales"][0]
        return {
            "ok": False,
            "error": (
                f"Esta compra ya esta en Dux: {papel.get('distribuidor')} por "
                f"$ {igual['total']:,.2f} con fecha {igual['fecha']}. No se carga de nuevo."
            ),
            "duplicado": duplicado,
        }

    if not marcar_enviando(root, boleta_id):
        return {"ok": False, "error": "Esta boleta ya se esta mandando. Esperá a que termine."}

    compra = armar_compra(vista)
    try:
        import requests

        token = os.environ.get("DUX_TOKEN", "").strip()
        response = requests.post(
            DUX_BASE_V2 + "/compras",
            headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
            json=compra,
            timeout=90,
        )
    except Exception as error:  # noqa: BLE001 - se corto antes de saber el resultado
        # Aca no se sabe si Dux llego a crear la compra. Se deja marcada a proposito, para
        # que nadie vuelva a apretar sin antes mirar en Dux.
        return {
            "ok": False,
            "sin_respuesta": True,
            "error": (
                "Se corto la comunicacion con Dux y no se sabe si la compra quedo cargada. "
                "Antes de volver a intentar, mirala adentro de Dux. "
                f"Detalle: {error}"
            ),
        }

    if response.status_code not in (200, 201):
        # Dux la rechazo: no quedo nada creado, asi que se libera para poder corregir.
        soltar_enviando(root, boleta_id)
        try:
            motivo = (response.json().get("error") or {}).get("mensaje") or response.text[:300]
        except ValueError:
            motivo = response.text[:300]
        return {"ok": False, "error": f"Dux no la acepto: {motivo}", "status": response.status_code}

    datos = (response.json() or {}).get("datos") or {}
    archivar(root, boleta_id, compra, datos)
    return {
        "ok": True,
        "id_compra": datos.get("id_compra"),
        "nro_comprobante": datos.get("nro_comprobante"),
        "productos": len(compra["productos"]),
        "deposito": vista["deposito"].get("nombre", ""),
        "aviso_duplicado_parecido": duplicado["parecidas"],
    }


def archivar(root: Path, boleta_id: str, compra: dict, respuesta: dict) -> None:
    """Saca la boleta de pendientes y la guarda con lo que se mando y lo que contesto Dux."""
    origen = ruta_pendiente(root, boleta_id)
    if origen is None or not origen.exists():
        return

    boleta = json.loads(origen.read_text(encoding="utf-8"))
    boleta.pop("enviando", None)
    boleta["cargada"] = {
        "cuando": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "se_mando": compra,
        "contesto_dux": respuesta,
    }

    destino = cargadas_dir(root)
    destino.mkdir(parents=True, exist_ok=True)
    (destino / f"{boleta_id}.json").write_text(
        json.dumps(boleta, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    origen.unlink()


def soltar_enviando(root: Path, boleta_id: str) -> None:
    path = ruta_pendiente(root, boleta_id)
    if path is None or not path.exists():
        return
    boleta = json.loads(path.read_text(encoding="utf-8"))
    boleta.pop("enviando", None)
    path.write_text(json.dumps(boleta, ensure_ascii=False, indent=2), encoding="utf-8")
