from app.core.db import get_platform_status
from app.repositories.dashboard_repository import get_dashboard_snapshot


def build_dashboard_context() -> dict:
    platform = get_platform_status()
    snapshot = get_dashboard_snapshot()
    return {
        "page_title": "Dashboard",
        "platform": platform,
        "cards": [
            {
                "title": "Ultima sync con Dux",
                "value": snapshot["latest_sync_label"],
                "hint": snapshot["latest_sync_detail"],
            },
            {
                "title": "Productos incompletos",
                "value": f'{snapshot["incomplete_count"]} pendientes',
                "hint": "Esta vista despues se alimenta desde productos + configuracion por sucursal.",
            },
            {
                "title": "Pedido semanal",
                "value": "Listo para modelar",
                "hint": "Usa la misma base operativa que la desktop v4.13.",
            },
            {
                "title": "Pedido extraordinario",
                "value": "Prioridad alta",
                "hint": "Nace junto al semanal para no patear urgencias.",
            },
        ],
        "quick_links": [
            {"label": "Ver productos", "href": "/products"},
            {"label": "Completar datos faltantes", "href": "/products/incomplete"},
            {"label": "Sincronizar Dux", "href": "/sync"},
            {"label": "Generar pedidos", "href": "/orders"},
        ],
    }
