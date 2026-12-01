"""Lee (solo lectura) las hojas Stock / Stock real / proveedores datos y deja un JSON en el scratchpad.
Se corre con cwd = "app web" para que tome el .env."""
import json
import os
import sys

sys.path.insert(0, os.getcwd())
from app.repositories.sheets_orders import _read, _to_num, SHEET_STOCK_REAL, SHEET_STOCK, SHEET_PROVEEDORES  # noqa
from app.services.order_math import asegurar_columna_codigo, norm_cod, normalizar_proveedor, buscar_columna, es_frac  # noqa

sr = asegurar_columna_codigo(_read(SHEET_STOCK_REAL))
si = asegurar_columna_codigo(_read(SHEET_STOCK))
prov = _read(SHEET_PROVEEDORES)
print("stock real cols:", list(sr.columns))
print("stock cols:", list(si.columns))
print("proveedores cols:", list(prov.columns))

sr["CODIGO"] = norm_cod(sr["CODIGO"])
si["CODIGO"] = norm_cod(si["CODIGO"])
for c in sr.columns:
    if c.startswith("Stock Real") or c == "Costo Dux":
        sr[c] = _to_num(sr[c])
col_prov = buscar_columna(prov, ["Proveedor"]) or "Proveedor"
out = {
    "stock_real": sr.fillna("").astype(str).to_dict("records"),
    "stock": si.fillna("").astype(str).to_dict("records"),
    "proveedores": prov.fillna("").astype(str).to_dict("records"),
}
json.dump(out, open(sys.argv[1], "w", encoding="utf-8"), ensure_ascii=False)
print("filas:", len(sr), len(si), len(prov))
