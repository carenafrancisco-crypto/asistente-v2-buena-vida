"""Sube a la app las uniones que propuso la IA (ASISTENTE V2/planillas/<proveedor>-*.txt). No confirma nada.

Uso: python -I scripts/proponer_planilla.py TAHONA [https://erp.buenavidaonline.com]
Usa el token del piloto (BV_APPWEB_TOKEN del .env de app web). Formato de cada linea: sku|codigo|factor|duda
"""
import sys
from pathlib import Path

import httpx

AQUI = Path(__file__).resolve().parent


def leer_lineas(proveedor: str) -> list[dict]:
    carpeta = AQUI.parents[1] / "ASISTENTE V2" / "planillas"
    out = []
    for f in sorted(carpeta.glob(f"{proveedor.lower()}-*.txt")):
        for linea in f.read_text(encoding="utf-8").splitlines():
            if not linea.strip() or linea.startswith("#"):
                continue
            sku, codigo, factor, duda = (linea.split("|") + ["", "", "1", ""])[:4]
            out.append({"sku": sku.strip(), "codigo": codigo.strip(), "factor": float(factor or 1), "duda": duda.strip()})
    return out


def token() -> str:
    for linea in (AQUI.parent / ".env").read_text(encoding="utf-8").splitlines():
        if linea.startswith("BV_APPWEB_TOKEN="):
            return linea.split("=", 1)[1].strip().strip('"')
    raise SystemExit("Falta BV_APPWEB_TOKEN en el .env de app web")


def main() -> None:
    proveedor = sys.argv[1].upper()
    base = (sys.argv[2] if len(sys.argv) > 2 else "http://127.0.0.1:8000").rstrip("/")
    propuestas = leer_lineas(proveedor)
    h = {"X-BV-Token": token()}
    with httpx.Client(base_url=base, headers=h, timeout=60) as cli:
        estado = cli.get(f"/api/planillas/{proveedor}")
        estado.raise_for_status()
        desc = {p["codigo"]: f'{p["descripcion"]} {p["presentacion"]}'.strip() for p in estado.json()["productos"]}
        for p in propuestas:
            p["descripcion"] = desc.get(p["codigo"], "")
        r = cli.post(f"/api/planillas/{proveedor}/propuestas", json={"quien": "IA (Claude)", "propuestas": propuestas})
        print(r.status_code, r.text[:300])


if __name__ == "__main__":
    main()
