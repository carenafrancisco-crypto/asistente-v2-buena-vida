# -*- coding: utf-8 -*-
"""Arma la lista de lo que tiene que haber en el carrito, SACADA DEL PEDIDO.

    python preparar-pedido.py "<parte del nombre del pedido>" <salida.json>

Ejemplo:
    python preparar-pedido.py "CONSCIENCIA VEGANA (SAN JORGE)" listas/cv-sj.json

Escribe dos archivos:
    <salida>.json           lo que se va a cargar, listo para resolver-id-odoo.js
    <salida>-revisar.json   lo que NO se puede cargar solo y tiene que mirar Tati

POR QUE EXISTE
El 2026-09-15 la lista se armaba leyendo el CARRITO, asi que conservaba fielmente lo que
ya estaba mal: una linea de "Caja x16u - Boost" con 10 cajas (160 barritas, $145.433)
cuando el pedido pedia 10 UNIDADES, o sea 1 caja. La lista tiene que salir del pedido.

EL TAMANO DEL ENVASE SE RECALCULA SIEMPRE, no se usa el guardado. Medido el 2026-09-15:
de 169 equivalencias de Consciencia Vegana San Jorge, 136 tenian package_size guardado en
null, y 76 de esas eran cajas de N unidades. Esa es la fuente del error de las cajas. La
funcion que lo lee del titulo esta bien; lo que estaba mal era el valor guardado.
"""
import io
import json
import os
import re
import sys

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.join(AQUI, "..")
sys.path.insert(0, os.path.join(RAIZ, "app_local"))

from matcher_store import package_size_from_title, normalize_unit  # noqa: E402
from server import unidades_a_comprar, to_base_amount  # noqa: E402

SESION = os.path.join(RAIZ, "datos", "sesion_dashboard_asistente.json")
DUPLICADOS = os.path.join(AQUI, "memoria", "duplicados.json")


def clave_bv(nombre):
    """Nombre BV comparable: sin acentos, mayusculas, espacios simples. El Excel trae la Ñ
    rota ("BA�ADO"): se toma como N, igual que la Ñ buena."""
    import unicodedata
    s = str(nombre or "").replace("�", "N")
    s = unicodedata.normalize("NFD", s).encode("ascii", "ignore").decode()
    return re.sub(r"[^A-Z0-9]+", " ", s.upper()).strip()


def cuanto_comprar(cantidad, pack):
    """Cuantas unidades del producto DEL PROVEEDOR hay que poner.

    Devuelve (unidades, como_se_decidio) o (None, motivo) si no se puede decidir sola.
    """
    valor = cantidad.get("valor")
    unidad = normalize_unit(str(cantidad.get("unidad") or ""))
    if valor is None:
        return None, "el pedido no dice cantidad"

    # El pedido dice kilos o litros: se divide por lo que trae el envase.
    if unidad:
        base = to_base_amount(float(valor), unidad)
        if not base:
            return None, "no entiendo la unidad '%s'" % unidad
        if not pack:
            return None, "el pedido viene en %s y no puedo leer el tamano del envase" % unidad
        if pack.get("family") != base["family"]:
            return None, ("el pedido viene en %s y el proveedor lo vende por %s"
                          % (base["family"], pack.get("family")))
        u = unidades_a_comprar(base["value"], float(pack["value"]))
        return u, "%g %s / envase de %g = %d" % (base["value"], unidad, pack["value"], u)

    # El pedido dice un numero pelado: son unidades del producto de Buena Vida.
    valor = float(valor)
    if pack and pack.get("family") == "unidad":
        # El proveedor lo vende en caja de N. Esta es la cuenta que fallaba.
        u = unidades_a_comprar(valor, float(pack["value"]))
        return u, "%g unidades / caja de %g = %d cajas" % (valor, pack["value"], u)
    if pack:
        # El proveedor lo vende de a uno (una botella, una bolsa): el numero son unidades.
        return max(1, int(round(valor))), "%g unidades sueltas" % valor
    # No se pudo leer el envase. Se cargan como unidades sueltas y se avisa.
    return max(1, int(round(valor))), "AVISAR: no pude leer el tamano del envase, cargo %g unidades" % valor


def tamano_bv(nombre):
    """Tamano del paquete de Buena Vida segun su nombre en Dux. En Dux "X100" a secas son
    100 gramos (lo fraccionado), y el lector general no lo entiende sin la G."""
    pack = package_size_from_title(nombre)
    if pack and pack.get("multiplier", 1) == 1 and pack.get("family") in ("peso", "volumen"):
        return pack
    if re.search(r"\bX\s*100\s*$", nombre.strip(), re.I):
        return {"value": 0.1, "family": "peso"}
    return None


def main():
    if len(sys.argv) < 3:
        print(__doc__)
        return 2
    filtro, salida = sys.argv[1], sys.argv[2]

    ses = json.load(io.open(SESION, encoding="utf-8"))
    candidatos = [o for o in ses.get("orders", [])
                  if filtro.lower() in str((o.get("meta") or {}).get("source_name", "")).lower()]
    if not candidatos:
        print("  No encontre ningun pedido que diga '%s'." % filtro)
        print("  Los que hay:")
        for o in ses.get("orders", [])[-10:]:
            print("     %s" % (o.get("meta") or {}).get("source_name"))
        return 1
    orden = candidatos[-1]  # el mas nuevo
    print("  pedido: %s" % (orden.get("meta") or {}).get("source_name"))

    items = orden["payload"]["contract"]["items"]
    revisar, avisos = [], []
    # Renglones que la planilla tiene dos veces (Tati, 2026-12-01): se saltean, los cubre el otro.
    dups = {}
    if os.path.exists(DUPLICADOS):
        dups = {clave_bv(k): v for k, v in
                json.load(io.open(DUPLICADOS, encoding="utf-8")).get("duplicados", {}).items()}

    # 1. Quedarse con las lineas que tienen una equivalencia usable.
    usables = []
    for it in items:
        mp = it.get("match_proveedor") or {}
        bv = it.get("producto_interno")
        nombre_prov = str(mp.get("nombre") or "")
        dup = dups.get(clave_bv(bv))
        if dup:
            avisos.append({"bv": bv, "prov": nombre_prov, "cant": 0,
                           "motivo": "NO SE PIDE: es el mismo producto que %s (Tati, %s)"
                                     % (dup["es_el_mismo_que"], dup["fecha"])})
            continue
        if not mp.get("product_id"):
            revisar.append({"bv": bv, "pide": it.get("cantidad"),
                            "motivo": "no hay equivalencia con este proveedor"})
            continue
        # "Products | ConscienciaV" es el titulo de la pagina de la tienda, no un producto.
        # Quedaron guardadas asi varias equivalencias y cargarlas mete cualquier cosa.
        if "|" in nombre_prov or not nombre_prov.strip():
            revisar.append({"bv": bv, "pide": it.get("cantidad"), "prov": nombre_prov,
                            "url": mp.get("url"),
                            "motivo": "la equivalencia apunta al titulo de la pagina, no a un producto"})
            continue
        if mp.get("requiere_revision") or mp.get("estado") not in ("confirmado",):
            revisar.append({"bv": bv, "pide": it.get("cantidad"), "prov": nombre_prov,
                            "url": mp.get("url"),
                            "motivo": "la equivalencia no esta confirmada (%s)" % mp.get("estado")})
            continue
        usables.append({"bv": bv, "cantidad": it.get("cantidad") or {}, "mp": mp,
                        "pid": str(mp.get("product_id")), "nombre": nombre_prov})

    # 2. El mismo producto del proveedor apuntado por dos ids distintos significa que una
    #    de las dos equivalencias esta mal (leccion L-019). No se elige: van las dos a Tati.
    ids_por_nombre = {}
    for u in usables:
        ids_por_nombre.setdefault(re.sub(r"\s+", " ", u["nombre"]).strip().lower(), set()).add(u["pid"])
    ambiguos = {n for n, ids in ids_por_nombre.items() if len(ids) > 1}

    # 3. Juntar por producto del proveedor ANTES de calcular. Si dos lineas del pedido piden
    #    6 y 39 unidades del mismo producto, son 45 y despues se divide por la caja: dividir
    #    cada una por separado y sumar las cajas da otro numero.
    grupos = {}
    for u in usables:
        if re.sub(r"\s+", " ", u["nombre"]).strip().lower() in ambiguos:
            revisar.append({"bv": u["bv"], "pide": u["cantidad"], "prov": u["nombre"],
                            "url": u["mp"].get("url"),
                            "motivo": "dos productos de Buena Vida apuntan a este mismo producto: una equivalencia esta mal"})
            continue
        grupos.setdefault(u["pid"], []).append(u)

    cargar = []
    for pid, lineas in grupos.items():
        unidades_pedidas = None
        familia = None
        ok = True
        pack_prov = package_size_from_title(lineas[0]["nombre"]) or {}
        for l in lineas:
            c = l["cantidad"]
            uni = normalize_unit(str(c.get("unidad") or ""))
            val = c.get("valor")
            if val is None:
                ok = False
                break
            fam = "pelado" if not uni else (to_base_amount(float(val), uni) or {}).get("family")
            if fam is None:
                ok = False
                break
            v = float(val) if not uni else to_base_amount(float(val), uni)["value"]
            # Un numero pelado son paquetes DE BUENA VIDA, no del proveedor. Si el de Buena Vida
            # dice su tamano ("X100G") y el proveedor vende por peso o volumen, se pasa a kilos:
            # el 2026-10-30 "MIX TROPICALISIMO X100" pedia 10 (= 1 kg) y se cargaron 10 bolsas de 1 kg.
            # Solo para lo fraccionado (la bolsa del proveedor es 2 veces o mas el paquete de
            # Buena Vida). Un envasado de otro tamano se pide por unidad: 11 panes de 700 g son
            # 11 panes de 600 g, no 13.
            if fam == "pelado" and pack_prov.get("family") in ("peso", "volumen"):
                pack_bv = tamano_bv(l["bv"])
                if (pack_bv and pack_bv["family"] == pack_prov["family"]
                        and float(pack_prov["value"]) >= 2 * pack_bv["value"]):
                    fam, v = pack_bv["family"], v * pack_bv["value"]
            if familia is None:
                familia = fam
            elif familia != fam:
                ok = False
                break
            unidades_pedidas = v if unidades_pedidas is None else unidades_pedidas + v
        primera = lineas[0]
        bvs = " + ".join(l["bv"] for l in lineas)
        if not ok:
            revisar.append({"bv": bvs, "pide": [l["cantidad"] for l in lineas],
                            "prov": primera["nombre"], "url": primera["mp"].get("url"),
                            "motivo": "el pedido pide este producto en unidades que no se pueden sumar"})
            continue

        pack = package_size_from_title(primera["nombre"])
        # Cuando el nombre no dice el envase ("Cubanito Pasta de Mani Proteico" es una caja de 10),
        # vale el que quedo grabado en la equivalencia, solo si alguien lo confirmo mirando.
        # El 2026-11-02 se cargaron 10 cajas por 10 cubanitos pedidos.
        ps = primera["mp"].get("package_size")
        if not pack and isinstance(ps, dict) and ps.get("confirmado_por"):
            pack = {"family": ps["family"], "value": float(ps["value"])}
        # CV Natural escribe la caja como "BARRA ... – 12U – SOMOS INTEGRA", sin "x": no se leia y
        # el 2026-11-02 se cargaron 20 cajas de 12 barras ($1.238.446) por 20 barras pedidas.
        # Si el de Buena Vida dice lo mismo ("SATYA ... 12U"), es lo que trae un paquete.
        if not pack and familia == "pelado":
            m = re.search(r"(?<![\w.,])(\d+)\s*U(?:NID\w*)?\b", primera["nombre"], re.I)
            if m:
                mismo = re.search(r"(?<!\d)%s\s*U" % m.group(1), bvs, re.I)
                pack = {"family": "contenido", "value": 1} if mismo else {"family": "unidad", "value": float(m.group(1))}
        # Bensor: "Pepas ... La Francia de Membrillo x kg." es la bolsa de 1 kg (2026-11-02).
        if not pack and re.search(r"\bx\s*(kg|kilo)\b", primera["nombre"], re.I):
            pack = {"family": "peso", "value": 1.0}
        # "Caldo x 10 sobres" es lo que trae UN paquete, no una caja de 10 paquetes: si el
        # producto de Buena Vida dice lo mismo ("10 SOBRES"), el numero del pedido son paquetes.
        if familia == "pelado" and pack and pack.get("family") == "unidad":
            m = re.search(r"\bx\s*(\d+)\s*([a-z]+)", primera["nombre"], re.I)
            # Sin \b: "X12U" (pegado) tiene que coincidir con "x 12 u".
            if m and re.search(r"(?<!\d)%s\s*%s" % (m.group(1), re.escape(m.group(2))), bvs, re.I):
                pack = {"family": "contenido", "value": 1}
        if familia == "pelado":
            cantidad = {"valor": unidades_pedidas, "unidad": ""}
        else:
            cantidad = {"valor": unidades_pedidas, "unidad": "kg" if familia == "peso" else ("l" if familia == "volumen" else "u")}
        unidades, como = cuanto_comprar(cantidad, pack)
        if unidades is None:
            revisar.append({"bv": bvs, "pide": cantidad, "prov": primera["nombre"],
                            "url": primera["mp"].get("url"), "motivo": como})
            continue
        if como.startswith("AVISAR"):
            avisos.append({"bv": bvs, "prov": primera["nombre"], "cant": unidades, "motivo": como})
        cargar.append({"product_id": pid, "cant": int(unidades), "nombre": primera["nombre"],
                       "bv": bvs, "url": primera["mp"].get("url"), "cuenta": como})

    carpeta = os.path.dirname(os.path.abspath(salida))
    if carpeta and not os.path.isdir(carpeta):
        os.makedirs(carpeta)
    io.open(salida, "w", encoding="utf-8").write(json.dumps(cargar, ensure_ascii=False, indent=1))
    rev = salida.replace(".json", "-revisar.json")
    io.open(rev, "w", encoding="utf-8").write(json.dumps({"revisar": revisar, "avisos": avisos},
                                                         ensure_ascii=False, indent=1))

    print("  lineas del pedido      : %d" % len(items))
    print("  se pueden cargar solas : %d" % len(cargar))
    print("  tiene que mirar Tati   : %d" % len(revisar))
    sin_envase = sum(1 for a in avisos if a["motivo"].startswith("AVISAR"))
    if sin_envase:
        print("  cargadas sin poder leer el envase (mirar en el informe): %d" % sin_envase)
    for a in avisos:
        if a["motivo"].startswith("NO SE PIDE"):
            print("  salteado (duplicado): %s" % a["bv"])
    print("  escrito: %s" % salida)
    print("  escrito: %s" % rev)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
