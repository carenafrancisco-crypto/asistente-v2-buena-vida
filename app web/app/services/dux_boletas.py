"""Cruce de un pedido mandado con las boletas de compra cargadas en Dux (solo lectura).

Medido 07/12 contra la cuenta real: San Jorge son las sucursales 1 y 4, El Trebol la 2. El "recibido" de Dux
no sirve (solo difiere en compras anuladas): lo que falto sale de comparar lo pedido con la boleta.
La app no cierra nada sola: muestra lo que encontro y Tati confirma con "Llego".
"""
import threading
import time
import unicodedata
from datetime import datetime, timedelta

import httpx

from app.core.config import get_settings

SUCURSALES = {"san-jorge": {1, 4}, "el-trebol": {2}}
CACHE_SEG = 600
DIAS_ATRAS = 30  # mas viejo que esto no se cruza: la descarga crece y el contenedor tiene 350 MB
PAGINAS_MAX = 100  # 2000 compras
PLAZO_SEG = 90  # mas que esto y la pantalla sigue a mano: no se deja a Tati esperando minutos
MAX_429 = 6  # Dux pide esperar: 6 veces x 5 s y se corta
_cache: dict[str, tuple[float, list[dict]]] = {}
_bajando = threading.Lock()  # las dos sucursales a la vez: la segunda espera y usa lo que bajo la primera


def _norm(s: str) -> str:
    s = unicodedata.normalize("NFD", str(s or "")).encode("ascii", "ignore").decode()
    return " ".join(s.upper().replace(",", " ").split())


# Nombre en la planilla -> nombre en Dux, cuando no son iguales (medido 07/12 con 60 dias de compras).
ALIAS = {"LOW CARB": "LOW CARB PANIFICACIONES", "PISTACHO": "PISTACHO DANIELA NOVERO"}


def mismo_proveedor(nuestro: str, dux: str) -> bool:
    """Igualdad exacta (sin acentos ni comas) o alias. Nada de "contiene": REAL esta dentro de CEREAL."""
    a, b = _norm(nuestro), _norm(dux)
    return bool(a) and (a == b or _norm(ALIAS.get(a, "")) == b)


def bajar_compras(desde: str, hasta: str) -> list[dict]:
    """Compras de Dux entre dos fechas (AAAA-MM-DD), con renglones. Cache de 10 minutos."""
    clave = f"{desde}|{hasta}"
    with _bajando:
        hit = _cache.get(clave)
        if hit and time.time() - hit[0] < CACHE_SEG:
            return hit[1]
        return _bajar(clave, desde, hasta)


def _bajar(clave: str, desde: str, hasta: str) -> list[dict]:
    s = get_settings()
    url = f"{s.dux_base_url}/v2/compras"
    headers = {"Authorization": f"Bearer {s.dux_token}"}
    todas, offset, esperas = [], 0, 0
    fin = time.monotonic() + PLAZO_SEG
    with httpx.Client(timeout=30) as cli:
        for _ in range(PAGINAS_MAX):
            if time.monotonic() > fin:
                raise RuntimeError("Dux tarda demasiado: no se cruza")
            r = cli.get(url, headers=headers, params={"fecha_desde": desde, "fecha_hasta": hasta,
                                                      "incluir_detalle": "true", "offset": offset, "limit": 20})
            if r.status_code == 429:
                esperas += 1
                if esperas > MAX_429:
                    raise RuntimeError("Dux pide esperar: no se cruza")
                time.sleep(5)
                continue
            r.raise_for_status()
            d = r.json()
            datos = d.get("datos") or []
            todas.extend(datos)
            if not (d.get("paginacion") or {}).get("hay_mas") or not datos:
                break
            offset += len(datos)
            time.sleep(0.4)
        else:  # a medias marcaria como faltante lo que si llego
            raise RuntimeError("Demasiadas compras en Dux: no se cruza")
    ahora = time.time()
    for k in [k for k, (t, _) in _cache.items() if ahora - t >= CACHE_SEG]:
        del _cache[k]
    _cache[clave] = (ahora, todas)
    return todas


def cruzar(pedido: dict, compras: list[dict]) -> dict:
    """Boletas del mismo proveedor y sucursal, desde que se genero hasta 10 dias despues de mandarlo. Varias se suman."""
    mandado = datetime.strptime(pedido["mandado"][:10], "%Y-%m-%d")
    desde = pedido["creado"][:10]  # una boleta de antes de generar el pedido es de la entrega anterior
    hasta = (mandado + timedelta(days=10)).strftime("%Y-%m-%d")  # que no se mezcle con el pedido de la semana siguiente
    sucs = SUCURSALES.get(pedido["sucursal"], set())
    boletas = [c for c in compras
               if not c.get("anulada") and c.get("id_sucursal") in sucs and desde <= (c.get("fecha") or "") <= hasta
               and mismo_proveedor(pedido["proveedor"], (c.get("proveedor") or {}).get("razon_social", ""))]
    recibido: dict[str, float] = {}
    for b in boletas:
        for it in b.get("items") or []:
            cod = str(it.get("cod_item") or "").strip()
            recibido[cod] = recibido.get(cod, 0.0) + float(it.get("ctd") or 0)
    faltan, menos, sin_codigo = [], [], []
    if boletas:
        for it in pedido["items"]:
            if not it["sku"]:
                sin_codigo.append(it["id"])
            elif recibido.get(it["sku"], 0) <= 0:
                faltan.append(it["id"])
            elif recibido[it["sku"]] < it["cantidad"] * 0.9:  # 10% de tolerancia por los kilos
                menos.append({"id": it["id"], "vino": recibido[it["sku"]]})
    return {
        "boletas": [{"fecha": b.get("fecha"), "nro": b.get("nro_comprobante"),
                     "total": (b.get("montos") or {}).get("total"), "renglones": len(b.get("items") or [])} for b in boletas],
        "faltan": faltan, "menos": menos, "sin_codigo": sin_codigo,
    }


def boletas_de(pedidos: list[dict]) -> dict:
    """Para la pantalla: {pedido_id: cruce}. Si no hay token de Dux, no hace nada."""
    tope = (datetime.now() - timedelta(days=DIAS_ATRAS)).strftime("%Y-%m-%d")
    pedidos = [p for p in pedidos if p["creado"][:10] >= tope]  # los mas viejos no se muestran con Dux
    if not get_settings().dux_token or not pedidos:
        return {"disponible": False, "pedidos": {}}
    desde = min(p["creado"][:10] for p in pedidos)
    compras = bajar_compras(desde, datetime.now().strftime("%Y-%m-%d"))
    return {"disponible": True, "pedidos": {p["id"]: cruzar(p, compras) for p in pedidos}}
