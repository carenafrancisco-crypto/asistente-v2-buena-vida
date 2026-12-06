"""Baja UNA vez el catalogo de Dux (/items, solo GET) y lo congela para el comparador del sync.

Usa el mismo pedido que la web (httpx: Dux le da 403 a urllib). No escribe nada en
Dux ni en la planilla. Guarda las paginas crudas, tal cual las devuelve Dux, en
_datos/dux_AAAA-MM-DD_HHMM.json (tiene costos: la carpeta no va a git).
"""
import json
import sys
import time
from datetime import datetime
from pathlib import Path

RAIZ_WEB = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ_WEB))

from app.core.config import get_settings  # noqa: E402
from app.services.dux_sync_service import _dux_get  # noqa: E402


def main() -> None:
    s = get_settings()
    if not s.dux_token:
        sys.exit("Falta DUX_TOKEN en el .env")
    paginas, offset, limit, total = {}, 0, 50, None
    while total is None or offset < total:
        data = _dux_get(s, "items", {"offset": offset, "limit": limit}, None)
        if total is None:
            total = int((data.get("paging") or {})["total"])
        paginas[str(offset)] = data
        print(f"  offset {offset}: {len(data.get('results', []))} items (total {total})", flush=True)
        offset += limit
        time.sleep(6)
    destino = Path(__file__).parent / "_datos"
    destino.mkdir(exist_ok=True)
    ruta = destino / f"dux_{datetime.now():%Y-%m-%d_%H%M}.json"
    ruta.write_text(json.dumps({"limit": limit, "paginas": paginas}, ensure_ascii=False), encoding="utf-8")
    print(ruta)


if __name__ == "__main__":
    main()
