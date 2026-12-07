"""Plantillas de los distribuidores guardadas en DATA_DIR/planillas.

Tahona y Vitalia publican su planilla en Google: se baja sola en cada pedido (precios del dia), nunca a diario.
"""
from datetime import datetime
from pathlib import Path

import httpx

from app.core.config import get_settings
from app.services.planillas.llenar import TAHONA_URL, leer_productos

PROVEEDORES = {"TAHONA": "Tahona", "VITALIA": "Vitalia"}
URLS = {"TAHONA": TAHONA_URL,
        "VITALIA": "https://docs.google.com/spreadsheets/d/1-onobWPHfZDs8jZGHz6SlyaLo0k3fB9W/export?format=xlsx"}
MINIMO_RENGLONES = 50  # menos que esto no es la planilla del distribuidor


def ruta(proveedor: str) -> Path:
    s = get_settings()
    base = Path(s.data_dir) if s.data_dir else Path(__file__).resolve().parents[3]
    return base / "planillas" / f"{proveedor.lower()}.xlsx"


def leer(proveedor: str) -> bytes | None:
    r = ruta(proveedor)
    return r.read_bytes() if r.exists() else None


def info(proveedor: str) -> dict:
    r = ruta(proveedor)
    if not r.exists():
        return {"hay": False, "fecha": ""}
    return {"hay": True, "fecha": datetime.fromtimestamp(r.stat().st_mtime).strftime("%d/%m %H:%M")}


def guardar(proveedor: str, data: bytes) -> int:
    """Revisa que sea la planilla de ese distribuidor antes de reemplazar la anterior."""
    try:
        n = len(leer_productos(data, proveedor))
    except Exception as e:  # noqa: BLE001 - archivo que no es un Excel
        raise ValueError("Ese archivo no es una planilla de Excel.") from e
    if n < MINIMO_RENGLONES:
        raise ValueError(f"No parece la planilla de {PROVEEDORES[proveedor]}: tiene {n} productos.")
    r = ruta(proveedor)
    r.parent.mkdir(parents=True, exist_ok=True)
    tmp = r.with_suffix(".tmp")
    tmp.write_bytes(data)
    tmp.replace(r)
    return n


def actualizar(proveedor: str) -> int:
    # Google contesta con una redireccion a otro servidor: hay que seguirla.
    r = httpx.get(URLS[proveedor], timeout=30, follow_redirects=True)
    r.raise_for_status()
    return guardar(proveedor, r.content)
