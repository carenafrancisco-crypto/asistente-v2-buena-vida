from app.core.db import get_platform_status, google_sheets_is_configured
from app.repositories.sheets_stock_control import LOCATIONS, build_stock_control


CANTIDADES = [5, 8, 12]


def build_stock_control_context(location: str, cantidad: int) -> dict:
    safe_location = location if location in LOCATIONS else "san-jorge"
    safe_cantidad = cantidad if cantidad in CANTIDADES else 8
    context = {
        "page_title": "Control rapido de stock",
        "platform": get_platform_status(),
        "location": safe_location,
        "cantidad": safe_cantidad,
        "cantidades": CANTIDADES,
        "locations": LOCATIONS,
        "items": [],
        "no_data": False,
    }
    if not google_sheets_is_configured():
        context["no_data"] = True
        return context
    data = build_stock_control(safe_location, safe_cantidad)
    context["location"] = data["location"]
    context["location_label"] = data["location_label"]
    context["items"] = data["items"]
    return context
