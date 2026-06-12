from app.repositories.product_repository import list_incomplete_products
from app.repositories.sync_repository import list_sync_runs


def get_dashboard_snapshot() -> dict:
    sync_runs = list_sync_runs()
    latest_sync = sync_runs[0] if sync_runs else None
    return {
        "latest_sync_label": latest_sync["started_at"] if latest_sync else "Sin corridas",
        "latest_sync_detail": latest_sync["detail"] if latest_sync else "Todavia no se ejecuto ninguna sync.",
        "incomplete_count": len(list_incomplete_products()),
    }
