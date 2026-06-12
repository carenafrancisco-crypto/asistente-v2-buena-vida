from app.core.db import get_platform_status


def build_setup_summary() -> list[dict]:
    status = get_platform_status()
    return [
        {
            "label": "Fuente de datos",
            "value": status["data_backend"],
            "detail": "Puede ser mock o supabase segun lo que encuentre en el .env.",
        },
        {
            "label": "Supabase URL",
            "value": "OK" if status["supabase_public_ready"] else "Pendiente",
            "detail": "Requiere SUPABASE_URL y SUPABASE_ANON_KEY.",
        },
        {
            "label": "Acceso admin Supabase",
            "value": "OK" if status["supabase_admin_ready"] else "Pendiente",
            "detail": "Requiere SUPABASE_SERVICE_ROLE_KEY para tareas de backend.",
        },
        {
            "label": "Conexion Postgres",
            "value": "OK" if status["database_url_ready"] else "Pendiente",
            "detail": "Requiere SUPABASE_DB_URL para migraciones y scripts de carga.",
        },
        {
            "label": "Dux token",
            "value": "OK" if status["dux_ready"] else "Pendiente",
            "detail": "Necesario para la sync real con Dux.",
        },
        {
            "label": "Storage bucket",
            "value": status["storage_bucket"],
            "detail": "El bucket exports ya queda como destino de archivos generados.",
        },
    ]
