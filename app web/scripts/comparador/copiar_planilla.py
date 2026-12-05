"""Baja UNA copia de la planilla (solo lectura) para el comparador.

Usa el cliente de solo lectura de la web (scope spreadsheets.readonly): no
puede escribir la planilla. Guarda las grillas crudas (strings, tal cual
get_all_values) en _datos/planilla_AAAA-MM-DD_HHMM.json.
"""
import json
import sys
from datetime import datetime
from pathlib import Path

RAIZ_WEB = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ_WEB))

from app.core.config import get_settings  # noqa: E402
from app.core.google_sheets import _get_read_client  # noqa: E402

HOJAS = ["Stock real y codigos de product", "Stock", "proveedores datos"]


def main() -> None:
    s = get_settings()
    libro = _get_read_client(s.google_credentials_path).open_by_key(s.google_spreadsheet_id)
    copia = {h: libro.worksheet(h).get_all_values() for h in HOJAS}
    destino = Path(__file__).parent / "_datos"
    destino.mkdir(exist_ok=True)
    ruta = destino / f"planilla_{datetime.now():%Y-%m-%d_%H%M}.json"
    ruta.write_text(json.dumps(copia, ensure_ascii=False), encoding="utf-8")
    for h, g in copia.items():
        print(f"{h}: {len(g) - 1} filas, {len(g[0]) if g else 0} columnas")
    print(ruta)


if __name__ == "__main__":
    main()
