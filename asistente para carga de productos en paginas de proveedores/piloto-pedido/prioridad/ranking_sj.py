"""Ranking de distribuidoras para San Jorge a partir de filas.json (prioridad_sj.py).
Urgente  = vende y le queda menos de 1 semana (o no hay).
Pronto   = le quedan entre 1 y 2 semanas.
Plata en riesgo = lo que esos productos venden por mes, a costo Dux.
Alfajores fuera: Tati, 1/12: con el calor no salen.
"""
import json
import sys
from collections import defaultdict

filas = json.load(open(sys.argv[1], encoding="utf-8"))
SEM_MES = 4.33
prov = defaultdict(lambda: {"urg": [], "pronto": [], "riesgo": 0.0, "venta_total": 0.0})
for f in filas:
    if "ALFAJOR" in f["producto"].upper():
        continue
    vm = f["venta_mes"]
    if vm <= 0:
        continue
    p = prov[f["prov"]]
    p["venta_total"] += vm * f["costo"]
    semanas = f["stock"] / (vm / SEM_MES)
    f["semanas"] = semanas
    if semanas < 1:
        p["urg"].append(f)
    elif semanas < 2:
        p["pronto"].append(f)
    else:
        continue
    p["riesgo"] += vm * f["costo"]

orden = sorted(prov.items(), key=lambda kv: -kv[1]["riesgo"])
res = []
for nombre, p in orden:
    if not p["urg"] and not p["pronto"]:
        continue
    top = sorted(p["urg"] + p["pronto"], key=lambda f: -f["venta_mes"] * f["costo"])[:5]
    res.append({"prov": nombre, "riesgo": round(p["riesgo"]), "urgentes": len(p["urg"]),
                "pronto": len(p["pronto"]), "venta_mes_total": round(p["venta_total"]),
                "top": [{"producto": f["producto"], "stock": f["stock"], "venta_mes": round(f["venta_mes"], 1),
                         "semanas": round(f["semanas"], 1), "frac": f["frac"]} for f in top]})
json.dump(res, open(sys.argv[2], "w", encoding="utf-8"), ensure_ascii=False, indent=1)
for i, r in enumerate(res[:25], 1):
    print("%2d. %-28s riesgo $%9s  urg %3d  pronto %3d" % (i, r["prov"][:28], f"{r['riesgo']:,}", r["urgentes"], r["pronto"]))
    for t in r["top"][:3]:
        u = "kg" if t["frac"] else "u"
        st = t["stock"] / 10 if t["frac"] else t["stock"]
        vm = t["venta_mes"] / 10 if t["frac"] else t["venta_mes"]
        print("       %-46s hay %6.1f %s  vende %6.1f %s/mes  (%.1f sem)" % (t["producto"][:46], st, u, vm, u, t["semanas"]))
