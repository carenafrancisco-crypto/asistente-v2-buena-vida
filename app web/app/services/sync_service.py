from app.core.config import get_settings
from app.core.db import get_platform_status
from app.services.sync_runtime import get_sync_runtime_status


def build_sync_context(notice: str | None = None) -> dict:
    platform = get_platform_status()
    runtime = get_sync_runtime_status()
    return {
        "page_title": "Sincronizacion Dux",
        "platform": platform,
        "summary": [
            "Trae todos los productos habilitados de Dux con su stock real por deposito.",
            "Actualiza 'Stock real y codigos de product' en la Sheet (incluye costo).",
            "Detecta productos nuevos y los agrega a 'Stock'. Avisa los eliminados.",
            "Hace backup fechado de las dos hojas antes de escribir.",
        ],
        "runtime": runtime,
        "sync_enabled": get_settings().sync_enabled,
        "notice": notice or "",
    }
