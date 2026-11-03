# -*- coding: utf-8 -*-
"""Graba las equivalencias que el PILOTO decidio mirando la web de un proveedor.

    python aprender-proveedor.py <proveedor> <web.json> <decisiones.json>

Ejemplo:
    python aprender-proveedor.py ALMACEN_DEL_CELIACO listas/almacen-web.json listas/almacen-decisiones.json

NO DECIDE NADA. Las decisiones las toma el piloto mirando la lista completa de la web
(listas/<prov>-web.json) y las escribe a mano en <decisiones.json>:

    { "<codigo Dux>": ["<id en la web>", "nota"],        <- es este producto
      "<codigo Dux>": [null, "por que no lo vende"],      <- el proveedor no lo tiene
      "N:<NOMBRE BUENA VIDA>": [...] }                    <- producto sin codigo en Dux

web.json: lista de {"id" o "cod", "nombre", "url"?} bajada en vivo ese dia.

Lo que hace:
- graba cada "si" con upsert_equivalence_record (estado confirmado, origen piloto_web,
  id del carrito, url y el motivo en criterio_decision)
- NO pisa una equivalencia que eligio Tati (confirmado_por_usuario) si su producto sigue
  vivo en la web: la deja y lo informa
- los "no lo vende" van a datos/rechazos_matcheo_<prov>.jsonl (la memoria de lo que NO)
"""
import datetime
import io
import json
import os
import sys
from pathlib import Path

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = Path(AQUI).parent
sys.path.insert(0, str(RAIZ / "app_local"))

from matcher_store import (  # noqa: E402
    build_equivalence_record, equivalence_record_key, equivalences_lock, load_equivalences_db,
    resolve_provider_key, upsert_equivalence_records,
)

URL_POR_PROVEEDOR = {"almacendelceliaco": "/index.php?cod={id}"}


def main():
    if len(sys.argv) < 4:
        print(__doc__)
        return 2
    proveedor, web_path, dec_path = sys.argv[1], sys.argv[2], sys.argv[3]
    clave = resolve_provider_key(proveedor)
    web = {str(w.get("id") or w.get("cod")): w for w in json.load(io.open(web_path, encoding="utf-8"))}
    dec = json.load(io.open(dec_path, encoding="utf-8"))
    dux = {p["codigo"]: p for p in json.load(io.open(RAIZ / "datos" / "catalogo_dux.json", encoding="utf-8"))["productos"]}
    # El candado cubre leer -> decidir -> guardar: nadie escribe las equivalencias en el medio.
    with equivalences_lock(RAIZ):
        return aprender(proveedor, clave, web, dec, dux)


def aprender(proveedor, clave, web, dec, dux):
    db = load_equivalences_db(RAIZ)
    existentes = {equivalence_record_key(x.get("proveedor", ""), str(x.get("codigo_buena_vida", "") or ""),
                                         x.get("producto_buena_vida", "")): x for x in db["equivalencias"]}
    hoy = datetime.date.today().isoformat()
    guardadas, de_tati, no_vende, errores = 0, [], [], []
    registros = []

    for k, (pid, nota) in dec.items():
        if k.startswith("N:"):
            codigo, nombre_bv = "", k[2:]
        elif k in dux:
            codigo, nombre_bv = k, dux[k]["producto"]
        else:
            errores.append("%s: no esta en el catalogo de Dux" % k)
            continue
        if pid is None:
            no_vende.append((codigo, nombre_bv, nota))
            continue
        w = web.get(str(pid))
        if not w:
            errores.append("%s: el id %s no esta en la web bajada" % (nombre_bv, pid))
            continue
        prev = existentes.get(equivalence_record_key(proveedor, codigo, nombre_bv))
        if prev and prev.get("origen") == "confirmado_por_usuario":
            prev_id = str(prev.get("product_id_proveedor") or prev.get("sku_proveedor") or "")
            if prev_id != str(pid) and prev_id in web:
                de_tati.append("%s: Tati eligio %s, el piloto %s. Queda la de Tati."
                               % (nombre_bv, prev.get("producto_proveedor"), w["nombre"]))
                continue
        url = w.get("url") or URL_POR_PROVEEDOR.get(clave, "").format(id=pid)
        try:
            registros.append(build_equivalence_record({
                "proveedor": proveedor, "codigo_buena_vida": codigo, "producto_buena_vida": nombre_bv,
                "producto_proveedor": w["nombre"], "product_id_proveedor": str(pid),
                "sku_proveedor": str(pid) if clave == "almacendelceliaco" else "",
                "url_proveedor": url, "estado": "confirmado", "origen": "piloto_web",
                "criterio_decision": {"fecha": hoy, "fuente": "web del proveedor en vivo (%d productos)" % len(web),
                                      "como": "mirado por el piloto contra la lista completa, no por parecido automatico",
                                      "nota": nota}}))
        except ValueError as exc:
            errores.append("%s: %s" % (nombre_bv, exc))
            continue
        guardadas += 1

    # Un solo guardado (y un solo backup) para toda la corrida.
    upsert_equivalence_records(RAIZ, registros)

    with io.open(RAIZ / "datos" / ("rechazos_matcheo_%s.jsonl" % clave), "a", encoding="utf-8") as f:
        for codigo, nombre_bv, motivo in no_vende:
            f.write(json.dumps({"ts": datetime.datetime.now().astimezone().isoformat(timespec="seconds"),
                                "proveedor": proveedor, "producto_buena_vida": nombre_bv, "codigo_buena_vida": codigo,
                                "candidato_rechazado": None, "no_lo_vende": True, "motivo": motivo},
                               ensure_ascii=False) + "\n")

    print("  guardadas: %d | de Tati, se respetan: %d | no lo vende: %d | errores: %d"
          % (guardadas, len(de_tati), len(no_vende), len(errores)))
    for t in de_tati:
        print("  TATI: " + t)
    for e in errores:
        print("  ERROR: " + e)
    return 1 if errores else 0


if __name__ == "__main__":
    raise SystemExit(main())
