from collections import defaultdict

from app.repositories.mock_data import load_catalog
from app.repositories.supabase_support import (
    fetch_all_rows,
    get_data_client,
    should_use_sheets,
    should_use_supabase,
    with_fallback,
)


LOCATIONS = {
    "san-jorge": "San Jorge",
    "el-trebol": "El Trebol",
}


def list_order_modes() -> list[dict]:
    return [
        {
            "code": "weekly",
            "label": "Pedido semanal",
            "description": "Reposicion normal segun stock ideal y umbral.",
        },
        {
            "code": "extraordinary",
            "label": "Pedido extraordinario",
            "description": "Urgencias fuera del flujo semanal.",
        },
        {
            "code": "supplier",
            "label": "Pedido a un proveedor",
            "description": "Todo lo bajo de stock de un proveedor, sin mirar la semana.",
        },
    ]


def list_suppliers() -> list[str]:
    from app.repositories import sheets_orders
    return sheets_orders.list_suppliers()


def build_order_review(mode: str, location: str, week: int, threshold: float, supplier: str = "") -> dict:
    if should_use_sheets():
        # Fuente real. NO caer a mock en silencio: un pedido con datos mock seria
        # un pedido equivocado. Si la lectura falla, que el error se vea.
        from app.repositories import sheets_orders
        return sheets_orders.build_order_review(
            mode=mode, location=location, week=week, threshold=threshold, supplier=supplier
        )
    if should_use_supabase():
        return with_fallback(
            lambda: _build_order_review_from_supabase(mode=mode, location=location, week=week, threshold=threshold),
            lambda: _build_order_review_from_mock(mode=mode, location=location, week=week, threshold=threshold),
        )
    return _build_order_review_from_mock(mode=mode, location=location, week=week, threshold=threshold)


def _build_order_review_from_mock(mode: str, location: str, week: int, threshold: float) -> dict:
    safe_mode = mode if mode in {"weekly", "extraordinary"} else "weekly"
    safe_location = location if location in LOCATIONS else "san-jorge"

    items = []
    for item in load_catalog():
        supplier = item["supplier_main"].strip()
        ideal = float(item["ideal_stock"][safe_location])
        stock_real = float(item["stock_real"][safe_location])

        if not supplier or ideal <= 0:
            continue

        suggested_qty = max(ideal - stock_real, 0)
        enters_weekly = stock_real <= ideal * threshold
        enters_extraordinary = item["urgent_extra"] and stock_real < ideal and not enters_weekly

        if safe_mode == "weekly" and not enters_weekly:
            continue
        if safe_mode == "extraordinary" and not enters_extraordinary:
            continue

        final_qty = suggested_qty if safe_mode == "weekly" else max(round(suggested_qty / 2), 1)
        items.append(
            {
                "supplier": supplier,
                "sku": item["sku"],
                "product": item["name"],
                "stock_real": stock_real,
                "stock_ideal": ideal,
                "suggested_qty": suggested_qty,
                "final_qty": final_qty,
                "estimated_cost": int(final_qty * item["unit_cost"]),
                "reason": (
                    "Bajo umbral de reposicion"
                    if safe_mode == "weekly"
                    else "Urgencia fuera del flujo semanal"
                ),
            }
        )

    total_estimated = sum(item["estimated_cost"] for item in items)
    return {
        "mode": safe_mode,
        "mode_label": "Pedido extraordinario" if safe_mode == "extraordinary" else "Pedido semanal",
        "location": safe_location,
        "location_label": LOCATIONS[safe_location],
        "week": week,
        "threshold": threshold,
        "items": items,
        "totals": {
            "product_count": len(items),
            "supplier_count": len({item["supplier"] for item in items}),
            "estimated_amount": total_estimated,
        },
    }


def _build_order_review_from_supabase(mode: str, location: str, week: int, threshold: float) -> dict:
    safe_mode = mode if mode in {"weekly", "extraordinary"} else "weekly"
    safe_location = location if location in LOCATIONS else "san-jorge"
    client = get_data_client()
    if client is None:
        return _build_order_review_from_mock(mode=mode, location=location, week=week, threshold=threshold)

    locations = fetch_all_rows(client, "locations", "id,code,name")
    location_row = next((row for row in locations if row["code"] == safe_location), None)
    if location_row is None:
        return _build_order_review_from_mock(mode=mode, location=location, week=week, threshold=threshold)

    products = fetch_all_rows(client, "products", "id,sku,name")
    suppliers = fetch_all_rows(client, "suppliers", "id,name,active_weeks")
    product_suppliers = fetch_all_rows(client, "product_suppliers", "product_id,supplier_id,priority,is_active")
    location_settings = fetch_all_rows(
        client,
        "product_location_settings",
        "product_id,location_id,ideal_stock,is_enabled",
    )
    stock_rows = fetch_all_rows(
        client,
        "stock_snapshots",
        "product_id,location_id,stock_real,unit_cost,captured_at,id",
    )

    supplier_by_id = {row["id"]: row for row in suppliers}
    product_by_id = {row["id"]: row for row in products}
    supplier_map: dict[str, dict[int, dict]] = defaultdict(dict)
    for row in product_suppliers:
        if not row["is_active"]:
            continue
        supplier = supplier_by_id.get(row["supplier_id"])
        if supplier:
            supplier_map[row["product_id"]][row["priority"]] = supplier

    setting_map: dict[str, dict] = {}
    for row in location_settings:
        if row["location_id"] == location_row["id"]:
            setting_map[row["product_id"]] = row

    latest_stock_by_product: dict[str, dict] = {}
    for row in sorted(stock_rows, key=lambda item: (item["captured_at"], item["id"]), reverse=True):
        if row["location_id"] != location_row["id"]:
            continue
        latest_stock_by_product.setdefault(row["product_id"], row)

    items = []
    for product_id, product in product_by_id.items():
        setting = setting_map.get(product_id)
        if not setting or not setting["is_enabled"]:
            continue

        ideal = float(setting["ideal_stock"] or 0)
        if ideal <= 0:
            continue

        stock_row = latest_stock_by_product.get(product_id, {})
        stock_real = float(stock_row.get("stock_real") or 0)
        unit_cost = float(stock_row.get("unit_cost") or 0)
        p1 = supplier_map.get(product_id, {}).get(1)
        p2 = supplier_map.get(product_id, {}).get(2)
        if not p1 and not p2:
            continue

        p1_weeks = {int(value) for value in (p1.get("active_weeks") or []) if str(value).isdigit()}
        p2_weeks = {int(value) for value in (p2.get("active_weeks") or []) if str(value).isdigit()} if p2 else set()
        main_for_week = p1 if week in p1_weeks else (p2 if week in p2_weeks else p1)

        suggested_qty = max(ideal - stock_real, 0)
        enters_weekly = stock_real <= ideal * threshold and suggested_qty > 0 and (week in p1_weeks or week in p2_weeks)
        enters_extraordinary = stock_real < ideal and suggested_qty > 0 and not (week in p1_weeks or week in p2_weeks)

        if safe_mode == "weekly" and not enters_weekly:
            continue
        if safe_mode == "extraordinary" and not enters_extraordinary:
            continue

        final_qty = suggested_qty if safe_mode == "weekly" else max(round(suggested_qty / 2), 1)
        supplier_name = (main_for_week or p1 or p2 or {}).get("name", "Sin proveedor")
        items.append(
            {
                "supplier": supplier_name,
                "sku": product["sku"],
                "product": product["name"],
                "stock_real": stock_real,
                "stock_ideal": ideal,
                "suggested_qty": suggested_qty,
                "final_qty": final_qty,
                "estimated_cost": int(final_qty * unit_cost),
                "reason": (
                    "Bajo umbral de reposicion"
                    if safe_mode == "weekly"
                    else "Urgencia fuera del flujo semanal"
                ),
            }
        )

    total_estimated = sum(item["estimated_cost"] for item in items)
    return {
        "mode": safe_mode,
        "mode_label": "Pedido extraordinario" if safe_mode == "extraordinary" else "Pedido semanal",
        "location": safe_location,
        "location_label": location_row["name"],
        "week": week,
        "threshold": threshold,
        "items": sorted(items, key=lambda item: (item["supplier"], item["product"])),
        "totals": {
            "product_count": len(items),
            "supplier_count": len({item["supplier"] for item in items}),
            "estimated_amount": total_estimated,
        },
    }
