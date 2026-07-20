from functools import lru_cache
from typing import Any

from supabase import create_client

from app.core.config import get_settings


def supabase_public_is_configured() -> bool:
    settings = get_settings()
    return bool(settings.supabase_url and settings.supabase_anon_key)


def supabase_admin_is_configured() -> bool:
    settings = get_settings()
    return bool(settings.supabase_url and settings.supabase_service_role_key)


def database_url_is_configured() -> bool:
    settings = get_settings()
    return bool(settings.supabase_db_url)


def google_sheets_is_configured() -> bool:
    settings = get_settings()
    return bool(settings.google_credentials_path and settings.google_spreadsheet_id)


def resolve_data_backend() -> str:
    settings = get_settings()
    if settings.data_backend in {"mock", "supabase", "sheets"}:
        return settings.data_backend
    if google_sheets_is_configured():
        return "sheets"
    return "supabase" if supabase_public_is_configured() else "mock"


@lru_cache
def get_supabase_client() -> Any | None:
    settings = get_settings()
    if not supabase_public_is_configured():
        return None
    return create_client(settings.supabase_url, settings.supabase_anon_key)


@lru_cache
def get_supabase_admin_client() -> Any | None:
    settings = get_settings()
    if not supabase_admin_is_configured():
        return None
    return create_client(settings.supabase_url, settings.supabase_service_role_key)


def get_platform_status() -> dict:
    settings = get_settings()
    return {
        "data_backend": resolve_data_backend(),
        "sheets_ready": google_sheets_is_configured(),
        "supabase_ready": supabase_public_is_configured(),
        "supabase_public_ready": supabase_public_is_configured(),
        "supabase_admin_ready": supabase_admin_is_configured(),
        "database_url_ready": database_url_is_configured(),
        "dux_ready": bool(settings.dux_token),
        "storage_bucket": settings.supabase_storage_bucket,
    }
