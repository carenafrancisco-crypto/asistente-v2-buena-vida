# -*- coding: utf-8 -*-
"""Cruza cada linea del carrito que viene en caja contra lo que pide el pedido.

    python auditar-cajas.py <deseado.json> <proveedor_key> <indice_orden>

Existe porque el 2026-09-15, en Consciencia Vegana El Trebol, habia una linea de
"Caja x16u - Boost" con 10 cajas = 160 unidades, $145.433, cuando el pedido pedia
10 UNIDADES: una sola caja. El reconciliador no lo veia porque la lista deseada se
arma desde el carrito, asi que conserva fielmente lo que ya estaba mal.

NO TOCA NADA. Solo lee y avisa.
"""
import json, io, re, math, sys, unicodedata, os

RAIZ = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
EQUIV = os.path.join(RAIZ, "datos", "equivalencias_proveedores.json")
SESION = os.path.join(RAIZ, "datos", "sesion_dashboard_asistente.json")


def norm(s):
    s = unicodedata.normalize("NFD", str(s or ""))
    s = "".join(c for c in s if unicodedata.category(c) != "Mn")
    return re.sub(r"[^a-z0-9]+", " ", s.lower()).strip()


def cuantas_trae(nombre):
    """Unidades por caja, leidas del nombre del proveedor. None si no dice."""
    t = str(nombre or "")
    m = re.search(r"\b(?:caja|pack|display|blister|estuche)\s*(?:de\s*)?x?\s*(\d+)\s*u?\b", t, re.I)
    if m:
        return int(m.group(1))
    m = re.search(r"\bx\s*(\d+)\s*u\b", t, re.I)
    if m:
        return int(m.group(1))
    return None


def cuantas_cajas(unidades, por_caja):
    """C-004 y C-013: al mas cercano, y se pide la caja cerrada si falta el 60% o mas."""
    enteras = math.floor(unidades / por_caja)
    sobra = unidades - enteras * por_caja
    return max(1, enteras + (1 if sobra >= 0.6 * por_caja else 0))


def main():
    deseado_path, prov_key, idx = sys.argv[1], sys.argv[2], int(sys.argv[3])

    eq = json.load(io.open(EQUIV, encoding="utf-8"))["equivalencias"]
    # El nombre del carrito viene cortado a 60 caracteres, por eso tambien se busca por prefijo.
    cat = [(norm(x.get("producto_proveedor")), x) for x in eq if x.get("proveedor_key") == prov_key]

    def equivalencia(nombre):
        n = norm(nombre)
        for k, x in cat:
            if k == n:
                return x
        for k, x in cat:
            if k.startswith(n) and len(n) >= 25:
                return x
        return None

    ses = json.load(io.open(SESION, encoding="utf-8"))
    orden = ses["orders"][idx]
    print("  pedido: %s" % orden["meta"].get("source_name"))
    pedido = {norm(i.get("producto_interno")): i for i in orden["payload"]["contract"]["items"]}

    carro = json.load(io.open(deseado_path, encoding="utf-8"))
    mal, sin_cruzar, revisadas = [], [], 0

    for l in carro:
        por_caja = cuantas_trae(l.get("nombre"))
        if not por_caja or por_caja < 2:
            continue
        e = equivalencia(l.get("nombre"))
        bv = e.get("producto_buena_vida") if e else None
        it = pedido.get(norm(bv)) if bv else None
        if not it:
            sin_cruzar.append(l)
            continue
        c = it.get("cantidad") or {}
        # Los kilos son otra cuenta (se divide por el tamaño del pack, no por unidades).
        if (c.get("unidad") or "").strip():
            continue
        revisadas += 1
        debe = cuantas_cajas(c.get("valor"), por_caja)
        if debe != l.get("cant"):
            mal.append({"pid": l.get("pid"), "tiene": l.get("cant"), "deberia": debe,
                        "pide_unidades": c.get("valor"), "por_caja": por_caja,
                        "nombre": l.get("nombre"), "bv": bv})

    print("\n  lineas de caja cruzadas contra el pedido: %d" % revisadas)
    print("  MAL: %d" % len(mal))
    for m in mal:
        print("     %-7s tiene %3s -> deberia %3s   (el pedido pide %s unidades, la caja trae %s)  %s"
              % (m["pid"], m["tiene"], m["deberia"], m["pide_unidades"], m["por_caja"], m["nombre"][:44]))
    if sin_cruzar:
        print("\n  no pude cruzarlas con el pedido (%d), hay que mirarlas a mano:" % len(sin_cruzar))
        for s in sin_cruzar:
            print("     %-7s x%-4s %s" % (s.get("pid"), s.get("cant"), str(s.get("nombre"))[:52]))

    salida = deseado_path.replace(".json", "-cajas-mal.json")
    io.open(salida, "w", encoding="utf-8").write(json.dumps(mal, ensure_ascii=False, indent=1))
    print("\n  escrito: %s" % salida)


if __name__ == "__main__":
    main()
