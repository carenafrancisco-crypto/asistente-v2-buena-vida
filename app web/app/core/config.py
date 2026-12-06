from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "Buena Vida V5 Web"
    app_env: str = "local"
    app_debug: bool = True
    app_host: str = "127.0.0.1"
    app_port: int = 8000
    data_backend: str = "auto"

    supabase_url: str = ""
    supabase_anon_key: str = ""
    supabase_service_role_key: str = ""
    supabase_db_url: str = ""
    supabase_storage_bucket: str = "exports"

    # Google Sheet (misma que usa la desktop). Solo lectura.
    google_credentials_path: str = ""
    google_spreadsheet_id: str = "1Isz4MZANJNHm_NUhZH2VTuyENli8LUXykWdSL_-oO0I"

    dux_base_url: str = "https://erp.duxsoftware.com.ar/WSERP/rest/services"
    dux_token: str = ""
    # En el servidor arranca en false: el stock se sigue actualizando desde la app de la
    # compu (decision 2026-07-22). Lo prende Francisco cuando quiera.
    sync_enabled: bool = True

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )


@lru_cache
def get_settings() -> Settings:
    return Settings()
