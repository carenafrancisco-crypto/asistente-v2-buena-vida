"""El piloto deja el pedido preparado en la app (borrador). Tati lo ve en /orders, cambia lo que quiera y genera.

Uso: python -I scripts/subir_borrador.py borrador.json [https://erp.buenavidaonline.com]
Usa el token del piloto (BV_APPWEB_TOKEN del .env de app web). No pisa lo que Tati ya genero o mando: lo avisa.
borrador.json:
{"location": "san-jorge", "week": 2, "stock_fecha": "2026-12-14 05:04", "notas": {"TAHONA": "..."},
 "items": [{"supplier": "TAHONA", "product": "...", "sku": "...", "qty": 4, "motivo": "por que", "duda": ""}]}
qty 0 = "no lo pediria" (con el motivo). Un producto que no esta en la lista de la app le llega a Tati como duda.
"resumen" (opcional, sale en la pagina /asistente): {"texto": "que repase y que prepare",
 "salteados": [{"proveedor": "PEPINO", "porque": "pedido el 01/12"}], "preguntas": ["..."]}.
Se puede mandar solo el resumen ("items": []). Lo que el server saltea (Tati ya genero) se suma solo.

Leer lo que Tati le escribio al asistente (antes de armar el lunes):
python -I scripts/subir_borrador.py notas [https://erp.buenavidaonline.com]
"""
import json
import sys
from pathlib import Path

import httpx

AQUI = Path(__file__).resolve().parent


def token() -> str:
    for linea in (AQUI.parent / ".env").read_text(encoding="utf-8").splitlines():
        if linea.startswith("BV_APPWEB_TOKEN="):
            return linea.split("=", 1)[1].strip().strip('"')
    raise SystemExit("Falta BV_APPWEB_TOKEN en el .env de app web")


def main() -> None:
    if sys.argv[1] == "notas":
        base = (sys.argv[2] if len(sys.argv) > 2 else "http://127.0.0.1:8000").rstrip("/")
        r = httpx.get(f"{base}/api/pedidos/notas", headers={"X-BV-Token": token()}, timeout=60)
        r.raise_for_status()
        for n in r.json()["notas"]:
            print(f"{n['sucursal']} | {n['proveedor'] or '(general)'} | {n['actualizado']} {n['por']}: {n['texto']}")
        return
    borrador = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    base = (sys.argv[2] if len(sys.argv) > 2 else "http://127.0.0.1:8000").rstrip("/")
    r = httpx.post(f"{base}/api/pedidos/borradores", json=borrador, headers={"X-BV-Token": token()}, timeout=60)
    if r.status_code != 201:
        raise SystemExit(f"No se subio: {r.status_code} {r.text[:300]}")
    res = r.json()
    for p in res["pedidos"]:
        print(f"OK {p['proveedor']}: {len(p['items'])} productos (borrador {p['id']})")
    for s in res["salteados"]:
        print(f"SALTEADO {s['proveedor']}: Tati ya lo tiene {s['estado']}")


if __name__ == "__main__":
    main()
