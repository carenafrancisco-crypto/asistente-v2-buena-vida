from app.core.config import get_settings
from app.core.db import get_platform_status
from app.services.sync_runtime import get_last_sync, get_sync_runtime_status, stock_freshness


def build_sync_context(notice: str | None = None) -> dict:
    platform = get_platform_status()
    runtime = get_sync_runtime_status()
    return {
        "page_title": "Actualizar stock",
        "platform": platform,
        "runtime": runtime,
        "last": get_last_sync(),
        "stock": stock_freshness(),
        "sync_enabled": get_settings().sync_enabled,
        "notice": notice or "",
    }
