from app.repositories.mock_data import load_sync_runs
from app.repositories.supabase_support import fetch_all_rows, get_data_client, should_use_supabase, with_fallback


def list_sync_runs() -> list[dict]:
    if should_use_supabase():
        return with_fallback(_list_sync_runs_from_supabase, load_sync_runs)
    return load_sync_runs()


def _list_sync_runs_from_supabase() -> list[dict]:
    client = get_data_client()
    if client is None:
        return load_sync_runs()
    rows = fetch_all_rows(client, "sync_runs", "started_at,status,source,stats,error_text")
    rows = sorted(rows, key=lambda row: row["started_at"], reverse=True)
    formatted = []
    for row in rows[:10]:
        detail_parts = [f"Origen: {row['source']}"]
        stats = row.get("stats") or {}
        if isinstance(stats, dict) and stats:
            if "products" in stats:
                detail_parts.append(f"Productos: {stats['products']}")
            elif "products_imported" in stats:
                detail_parts.append(f"Productos: {stats['products_imported']}")
        if row.get("error_text"):
            detail_parts.append(f"Error: {row['error_text']}")
        formatted.append(
            {
                "started_at": str(row["started_at"]).replace("T", " ")[:16],
                "status": row["status"],
                "detail": " | ".join(detail_parts),
            }
        )
    return formatted
