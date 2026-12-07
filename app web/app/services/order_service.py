import re
from datetime import datetime

from app.core.db import get_platform_status
from app.repositories.order_repository import (
    build_order_review as repo_build_order_review,
)
from app.repositories.order_repository import list_order_modes as repo_list_order_modes
from app.repositories.order_repository import list_suppliers as repo_list_suppliers
from app.services.order_export import build_orders_zip


def list_order_modes() -> list[dict]:
    return repo_list_order_modes()


def list_suppliers() -> list[str]:
    return repo_list_suppliers()


def build_order_review(mode: str, location: str, week: int, threshold: float, supplier: str = "") -> dict:
    context = repo_build_order_review(mode=mode, location=location, week=week, threshold=threshold, supplier=supplier)
    context["page_title"] = context["mode_label"]
    context["platform"] = get_platform_status()
    return context


def build_order_export(mode: str, location: str, week: int, threshold: float) -> tuple[bytes, str]:
    review = repo_build_order_review(mode=mode, location=location, week=week, threshold=threshold)
    zip_bytes = build_orders_zip(review, datetime.now().strftime("%d/%m/%Y"))
    filename = (
        f"pedidos_{review['location']}_sem{review['week']}_{review['mode']}_"
        f"{datetime.now().strftime('%Y-%m-%d')}.zip"
    )
    return zip_bytes, filename


_LOCATION_LABELS = {"san-jorge": "San Jorge", "el-trebol": "El Trebol"}


def build_orders_zip_from_selection(payload: dict) -> tuple[bytes, str]:
    """Arma el zip desde la seleccion editada en la UI (tildes, cantidades,
    proveedor por producto). El Excel usa item['diferencia'] como cantidad, asi
    que la cantidad final va ahi. Mismo formato que el export por defecto."""
    location = str(payload.get("location", "san-jorge"))
    localidad = _LOCATION_LABELS.get(location, "San Jorge")

    items = []
    for it in payload.get("items", []):
        qty = float(it.get("qty", 0) or 0)
        if qty <= 0:
            continue
        items.append({
            "supplier": str(it.get("supplier", "")).strip(),
            "product": str(it.get("product", "")),
            "stock_real": float(it.get("stock_real", 0) or 0),
            "es_frac": bool(it.get("es_frac", False)),
            "diferencia": qty,
        })

    mode = str(payload.get("mode", "weekly"))
    week = payload.get("week", "")
    review = {"items": items, "location_label": localidad, "mode": mode, "week": week}
    if mode == "weekly":
        # Las alertas no dependen del umbral: se recalculan aca, no se confia en el navegador.
        review["alertas"] = repo_build_order_review(
            mode="weekly", location=location, week=int(week), threshold=0.3
        )["alertas"]
    zip_bytes = build_orders_zip(review, datetime.now().strftime("%d/%m/%Y"),
                                 con_stock=bool(payload.get("include_stock_real", False)))
    if mode == "supplier":
        proveedor = re.sub(r"[^A-Za-z0-9]+", "-", str(payload.get("supplier", ""))).strip("-")
        filename = f"pedido_{location}_{proveedor}_{datetime.now().strftime('%Y-%m-%d')}.zip"
    else:
        filename = f"pedidos_{location}_sem{week}_{mode}_{datetime.now().strftime('%Y-%m-%d')}.zip"
    return zip_bytes, filename
