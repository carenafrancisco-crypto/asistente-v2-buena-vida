from collections.abc import Callable
from typing import Any

from app.core.db import get_platform_status, get_supabase_admin_client


def should_use_supabase() -> bool:
    return get_platform_status()["data_backend"] == "supabase"


def should_use_sheets() -> bool:
    return get_platform_status()["data_backend"] == "sheets"


def get_data_client() -> Any | None:
    return get_supabase_admin_client()


def fetch_all_rows(client: Any, table_name: str, columns: str = "*", page_size: int = 1000) -> list[dict]:
    rows: list[dict] = []
    start = 0
    while True:
        response = client.table(table_name).select(columns).range(start, start + page_size - 1).execute()
        batch = response.data or []
        if not batch:
            break
        rows.extend(batch)
        if len(batch) < page_size:
            break
        start += page_size
    return rows


def with_fallback(primary: Callable[[], Any], fallback: Callable[[], Any]) -> Any:
    try:
        return primary()
    except Exception:
        return fallback()
