# -*- coding: utf-8 -*-
"""Arma la hoja de trabajo para que el PILOTO decida, mirando, que producto es cada uno.

    python candidatos-proveedor.py <PROVEEDOR EN DUX> <PROVEEDOR para equivalencias> <web.json> <salida.txt>

Ejemplo:
    python candidatos-proveedor.py BENSOR BENSOR_DISTRIBUIDORA listas/bensor-web.json listas/bensor-candidatos.txt

NO DECIDE. Junta lo que hay que mirar:
- los productos que Dux dice que son de ese proveedor (datos/catalogo_dux.json)
- MAS los que aparecieron en pedidos viejos de ese proveedor (Dux a veces tiene mal el proveedor)
y saltea los que ya tienen equivalencia confirmada cuyo id SIGUE en la web de hoy.

Para cada uno muestra los 6 de la web con mas palabras en comun. Es un ayuda-memoria para
buscar, como la lupa de la pagina: el piloto lee, y si no esta ahi, busca por marca en web.json.
Con lo que decida escribe el decisiones.json de aprender-proveedor.py.
"""
import io
import json
import os
import re
import sys
import unicodedata
from pathlib import Path

RAIZ = Path(os.path.dirname(os.path.abspath(__file__))).parent
sys.path.insert(0, str(RAIZ / "app_local"))
from matcher_store import normalize_product_key as nk, resolve_provider_key  # noqa: E402

VACIAS = {"con", "sin", "tacc", "por", "para", "los", "las", "del", "caja", "x"}


def palabras(s):
    s = unicodedata.normalize("NFKD", str(s).lower())
    s = "".join(c for c in s if not unicodedata.combining(c))
    return {t for t in re.findall(r"[a-z]+", s) if len(t) > 2 and t not in VACIAS}


def main():
    if len(sys.argv) < 5:
        print(__doc__)
        return 2
    prov_dux, prov_eq, web_path, salida = sys.argv[1:5]
    clave = resolve_provider_key(prov_eq)
    web = json.load(io.open(web_path, encoding="utf-8"))
    ids_vivos = {str(w.get("id") or w.get("cod")) for w in web}
    for w in web:
        w["_p"] = palabras(w["nombre"])

    dux = [p for p in json.load(io.open(RAIZ / "datos" / "catalogo_dux.json", encoding="utf-8"))["productos"]
           if prov_dux.upper() in p["proveedor_dux"].upper()]
    en_dux = {nk(p["producto"]) for p in dux}
    ses = json.load(io.open(RAIZ / "datos" / "sesion_dashboard_asistente.json", encoding="utf-8"))
    de_pedidos = set()
    for o in ses.get("orders", []):
        if prov_dux.upper() in str((o.get("meta") or {}).get("source_name", "")).upper():
            for it in o["payload"]["contract"]["items"]:
                de_pedidos.add(it.get("producto_interno"))
    todos = [(p["codigo"], p["producto"]) for p in dux] + [("N:" + n, n) for n in sorted(de_pedidos) if nk(n) not in en_dux]

    eq = [x for x in json.load(io.open(RAIZ / "datos" / "equivalencias_proveedores.json", encoding="utf-8"))["equivalencias"]
          if x.get("proveedor_key") == clave]
    por_cod = {x["codigo_buena_vida"]: x for x in eq if x.get("codigo_buena_vida")}
    por_nom = {nk(x["producto_buena_vida"]): x for x in eq}

    vivas = muertas = n = 0
    out = []
    for clave_dec, nombre in todos:
        x = (por_cod.get(clave_dec) if not clave_dec.startswith("N:") else None) or por_nom.get(nk(nombre))
        pid = str((x or {}).get("product_id_proveedor") or (x or {}).get("sku_proveedor") or "")
        if x and str(x.get("estado", "")).startswith("confirmado") and pid in ids_vivos:
            vivas += 1
            continue
        if x and str(x.get("estado", "")).startswith("confirmado"):
            muertas += 1
        n += 1
        antes = ""
        if x:
            antes = "  [antes: %s -> %s %s %s]" % (x.get("estado"), pid, str(x.get("producto_proveedor", ""))[:45],
                                                 "VIVO" if pid in ids_vivos else "NO ESTA EN LA WEB")
        out.append("\n%d. [%s] %s%s" % (n, clave_dec, nombre, antes))
        p = palabras(nombre)
        for w in sorted(web, key=lambda w: -len(p & w["_p"]))[:6]:
            if p & w["_p"]:
                extra = "" if w.get("en_stock", True) else "  SIN STOCK"
                out.append("     %8s %s%s" % (w.get("id") or w.get("cod"), w["nombre"][:78], extra))
    out.append("\n\nRESUMEN: confirmadas vivas %d | confirmadas muertas %d | a resolver %d" % (vivas, muertas, n))
    io.open(salida, "w", encoding="utf-8").write("\n".join(out))
    print(out[-1].strip())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
