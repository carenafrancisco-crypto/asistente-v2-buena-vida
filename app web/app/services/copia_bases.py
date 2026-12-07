"""Copia diaria de las bases (pedidos y pendientes) dentro de DATA_DIR/copias_bases/AAAA-MM-DD/.

Usa la copia de SQLite (sirve con la base abierta y con WAL). Quedan las ultimas 30.
La compu de Francisco las baja con scripts/bajar_copias.sh para que no vivan solo en el servidor.
"""
import shutil
import sqlite3
from contextlib import closing
from datetime import datetime
from pathlib import Path

from app.core.config import get_settings

BASES = ("pedidos.sqlite", "pendientes.sqlite")
COPIAS_A_GUARDAR = 30


def _base() -> Path:
    s = get_settings()
    return Path(s.data_dir) if s.data_dir else Path(__file__).resolve().parents[2]


def copiar(hoy: str | None = None) -> Path | None:
    """Una carpeta por dia; si la del dia ya existe no la pisa (queda la primera, la de la madrugada)."""
    base = _base()
    raiz = base / "copias_bases"
    carpeta = raiz / (hoy or datetime.now().strftime("%Y-%m-%d"))
    if carpeta.exists():
        return None
    tmp = raiz / f"_armando_{carpeta.name}"
    shutil.rmtree(tmp, ignore_errors=True)
    tmp.mkdir(parents=True)
    for nombre in BASES:
        if (base / nombre).exists():
            with closing(sqlite3.connect(base / nombre)) as origen, closing(sqlite3.connect(tmp / nombre)) as destino:
                origen.backup(destino)
    tmp.rename(carpeta)  # recien completa queda con su nombre: nunca una copia a medias con fecha
    for vieja in sorted(p for p in raiz.iterdir() if p.is_dir() and not p.name.startswith("_"))[:-COPIAS_A_GUARDAR]:
        shutil.rmtree(vieja)
    return carpeta
