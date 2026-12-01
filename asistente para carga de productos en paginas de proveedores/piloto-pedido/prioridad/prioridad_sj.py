"""Prioridad de pedido por distribuidora para SAN JORGE.
python prioridad_sj.py hojas.json ventas.json meses(ej 2026-09,2026-10,2026-11) salida.json
"""
import json
import re
import sys
import unicodedata

hojas = json.load(open(sys.argv[1], encoding="utf-8"))
ventas = json.load(open(sys.argv[2], encoding="utf-8"))["productos"]
MESES = sys.argv[3].split(",")
SEM_MES = 4.33


def num(x):
    try:
        return float(str(x).replace(",", "."))
    except ValueError:
        return None


def normp(s):
    s = unicodedata.normalize("NFKD", str(s or "").strip().upper()).encode("ascii", "ignore").decode()
    s = re.sub(r"\([^)]*\)", " ", s)
    s = re.sub(r"[.,;:_/-]+", " ", s)
    return re.sub(r"\s+", " ", s).strip()


frac = lambda n: bool(re.search(r"x\s*100\s*g", str(n), re.I))
validos = {normp(p["Proveedor"]): p["Proveedor"] for p in hojas["proveedores"] if p["Proveedor"].strip()}
real = {r["CODIGO"].strip(): r for r in hojas["stock_real"]}

filas = []
for s in hojas["stock"]:
    cod = s["CODIGO"].strip()
    ideal = num(s["Stock Ideal San Jorge"])
    prov = normp(s["Proveedor"])
    if not cod or cod not in real or not ideal or ideal <= 0 or prov not in validos:
        continue
    r = real[cod]
    st = max(0.0, num(r["Stock Real San Jorge"]) or 0.0)
    costo = num(r.get("Costo Dux")) or 0.0
    f = frac(s["Producto"])
    v = ventas.get(cod, {}).get("sucursales", {}).get("SAN JORGE", {}).get("por_mes", {})
    vm = sum(v.get(m, 0.0) for m in MESES) / len(MESES)
    filas.append({"producto": s["Producto"], "cod": cod, "prov": validos[prov], "frac": f,
                  "stock": st, "ideal": ideal, "venta_mes": vm, "costo": costo})
json.dump(filas, open(sys.argv[4], "w", encoding="utf-8"), ensure_ascii=False, indent=0)
print("productos SJ con proveedor e ideal:", len(filas))
print("con venta en", MESES, ":", sum(1 for f in filas if f["venta_mes"] > 0))
