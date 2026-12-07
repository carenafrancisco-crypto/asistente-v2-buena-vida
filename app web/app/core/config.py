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
    sync_enabled: bool = True
    # Carpeta para lo que tiene que sobrevivir un reinicio (ultima actualizacion, backups).
    # Vacio = la carpeta de la app web.
    data_dir: str = ""

    # Ingreso (solo en el servidor; en la compu queda apagado). Entran los administradores de
    # buenavidaonline.com (se valida la clave contra la tienda) y un usuario compartido.
    auth_enabled: bool = False
    auth_session_secret: str = ""
    auth_shared_user: str = ""
    auth_shared_password: str = ""
    auth_admin_emails: str = ""
    auth_store_url: str = "http://medusa:9000"
    # Llave para el piloto / pantalla del asistente (header X-BV-Token).
    auth_pilot_token: str = ""
    # Llave de la habilidad de Alexa y del bot (header X-Alexa-Token): solo abre /api/pendientes.
    alexa_token: str = ""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )


@lru_cache
def get_settings() -> Settings:
    return Settings()
