from app.core.db import get_platform_status
from app.repositories.sync_repository import list_sync_runs
from app.services.sync_runtime import get_sync_runtime_status


def build_sync_context(notice: str | None = None) -> dict:
    platform = get_platform_status()
    runtime = get_sync_runtime_status()
    return {
        "page_title": "Sincronizacion Dux",
        "platform": platform,
        "summary": [
            "Importa stock real por sucursal desde Dux.",
            "Actualiza costos conocidos para el resumen del pedido.",
            "Registra corridas y cambios para tener trazabilidad.",
        ],
        "runtime": runtime,
        "notice": notice or "",
        "last_runs": list_sync_runs(),
    }
