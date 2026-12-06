from collections import defaultdict
import re
import unicodedata

from app.repositories.mock_data import load_catalog
from app.repositories.supabase_support import (
    fetch_all_rows,
    get_data_client,
    should_use_sheets,
    should_use_supabase,
    with_fallback,
)


KNOWN_SUPPLIERS = {
    "Proveedor Norte",
    "Proveedor Centro",
}


def list_products() -> list[dict]:
    if should_use_supabase():
        return with_fallback(_list_products_from_supabase, _list_products_from_mock)
    return _list_products_from_mock()


def list_incomplete_products(location: str = "san-jorge") -> list[dict]:
    if should_use_sheets():
        from app.repositories import sheets_orders
        return sheets_orders.list_incomplete(sheets_orders.LOCATIONS.get(location, "San Jorge"))
    if should_use_supabase():
        return with_fallback(_list_incomplete_products_from_supabase, _list_incomplete_products_from_mock)
    return _list_incomplete_products_from_mock()


def list_supplier_options() -> list[str]:
    if should_use_supabase():
        return with_fallback(_list_supplier_options_from_supabase, lambda: sorted(KNOWN_SUPPLIERS))
    return sorted(KNOWN_SUPPLIERS)


def get_product_editor(sku: str) -> dict | None:
    if should_use_supabase():
        return with_fallback(lambda: _get_product_editor_from_supabase(sku), lambda: None)
    return None


def save_product_editor(
    sku: str,
    supplier_main: str,
    supplier_secondary: str,
    ideal_san_jorge: float,
    ideal_el_trebol: float,
) -> None:
    if not should_use_supabase():
        raise RuntimeError("La edicion web requiere Supabase real.")
    _save_product_editor_to_supabase(
        sku=sku,
        supplier_main=supplier_main,
        supplier_secondary=supplier_secondary,
        ideal_san_jorge=ideal_san_jorge,
        ideal_el_trebol=ideal_el_trebol,
    )


def _list_products_from_mock() -> list[dict]:
    rows = []
    for item in load_catalog():
        rows.append(
            {
                "sku": item["sku"],
                "name": item["name"],
                "supplier_main": item["supplier_main"],
                "supplier_secondary": item["supplier_secondary"],
                "ideal_san_jorge": item["ideal_stock"]["san-jorge"],
                "ideal_el_trebol": item["ideal_stock"]["el-trebol"],
                "status": item["status"],
            }
        )
    return rows


def _list_incomplete_products_from_mock() -> list[dict]:
    rows = []
    for item in load_catalog():
        issues = []
        if not item["supplier_main"]:
            issues.append("Sin proveedor")
        elif item["supplier_main"] not in KNOWN_SUPPLIERS:
            issues.append("Proveedor no registrado")

        if item["ideal_stock"]["san-jorge"] <= 0 and item["ideal_stock"]["el-trebol"] <= 0:
            issues.append("Sin stock ideal")
        elif item["ideal_stock"]["san-jorge"] <= 0:
            issues.append("Stock ideal faltante en San Jorge")
        elif item["ideal_stock"]["el-trebol"] <= 0:
            issues.append("Stock ideal faltante en El Trebol")

        if not issues:
            continue

        location = "Ambas"
        if item["ideal_stock"]["san-jorge"] > 0 and item["ideal_stock"]["el-trebol"] <= 0:
            location = "El Trebol"
        elif item["ideal_stock"]["el-trebol"] > 0 and item["ideal_stock"]["san-jorge"] <= 0:
            location = "San Jorge"

        rows.append(
            {
                "sku": item["sku"],
                "name": item["name"],
                "issue": ", ".join(issues),
                "location": location,
            }
        )
    return rows


def _list_products_from_supabase() -> list[dict]:
    client = get_data_client()
    if client is None:
        return _list_products_from_mock()

    products = fetch_all_rows(client, "products", "id,sku,name,is_active")
    product_suppliers = fetch_all_rows(client, "product_suppliers", "product_id,supplier_id,priority,is_active")
    suppliers = fetch_all_rows(client, "suppliers", "id,name,normalized_name")
    settings = fetch_all_rows(
        client,
        "product_location_settings",
        "product_id,location_id,ideal_stock,is_enabled",
    )
    locations = fetch_all_rows(client, "locations", "id,code")

    supplier_by_id = {row["id"]: row for row in suppliers}
    location_by_id = {row["id"]: row["code"] for row in locations}
    supplier_map: dict[str, dict[int, str]] = defaultdict(dict)
    for row in product_suppliers:
        if not row["is_active"]:
            continue
        supplier = supplier_by_id.get(row["supplier_id"])
        if supplier:
            supplier_map[row["product_id"]][row["priority"]] = supplier["name"]

    settings_map: dict[str, dict[str, float]] = defaultdict(dict)
    for row in settings:
        location_code = location_by_id.get(row["location_id"])
        if location_code:
            settings_map[row["product_id"]][location_code] = float(row["ideal_stock"] or 0)

    rows = []
    for product in products:
        ideal_sj = settings_map[product["id"]].get("san-jorge", 0)
        ideal_et = settings_map[product["id"]].get("el-trebol", 0)
        supplier_main = supplier_map[product["id"]].get(1, "")
        supplier_secondary = supplier_map[product["id"]].get(2, "")
        status = "activo"
        has_any_setting = product["id"] in settings_map
        if not supplier_main or not has_any_setting:
            status = "incompleto"
        if not product["is_active"]:
            status = "inactivo"
        rows.append(
            {
                "sku": product["sku"],
                "name": product["name"],
                "supplier_main": supplier_main,
                "supplier_secondary": supplier_secondary,
                "ideal_san_jorge": ideal_sj,
                "ideal_el_trebol": ideal_et,
                "status": status,
            }
        )
    return sorted(rows, key=lambda item: (item["status"], item["name"]))


def _list_incomplete_products_from_supabase() -> list[dict]:
    rows = []
    client = get_data_client()
    if client is None:
        return _list_incomplete_products_from_mock()

    settings = fetch_all_rows(
        client,
        "product_location_settings",
        "product_id,location_id,ideal_stock,is_enabled",
    )
    locations = fetch_all_rows(client, "locations", "id,code")
    location_by_id = {row["id"]: row["code"] for row in locations}
    settings_map: dict[str, set[str]] = defaultdict(set)
    for row in settings:
        location_code = location_by_id.get(row["location_id"])
        if location_code:
            settings_map[row["product_id"]].add(location_code)

    products = _list_products_from_supabase()
    product_id_by_sku = {}
    raw_products = fetch_all_rows(client, "products", "id,sku")
    for row in raw_products:
        product_id_by_sku[row["sku"]] = row["id"]

    for item in products:
        issues = []
        if not item["supplier_main"]:
            issues.append("Sin proveedor principal")
        product_id = product_id_by_sku.get(item["sku"])
        configured_locations = settings_map.get(product_id, set())
        missing_locations = []
        if "san-jorge" not in configured_locations:
            missing_locations.append("San Jorge")
        if "el-trebol" not in configured_locations:
            missing_locations.append("El Trebol")
        if len(missing_locations) == 2:
            issues.append("Sin configuracion de stock ideal")
            location = "Ambas"
        elif len(missing_locations) == 1:
            issues.append(f"Configuracion faltante en {missing_locations[0]}")
            location = missing_locations[0]
        else:
            location = "-"
        if not issues:
            continue
        rows.append(
            {
                "sku": item["sku"],
                "name": item["name"],
                "issue": ", ".join(issues),
                "location": location,
            }
        )
    return rows


def _list_supplier_options_from_supabase() -> list[str]:
    client = get_data_client()
    if client is None:
        return sorted(KNOWN_SUPPLIERS)
    suppliers = fetch_all_rows(client, "suppliers", "name")
    names = sorted({str(row["name"]).strip() for row in suppliers if str(row["name"]).strip()})
    return names


def _get_product_editor_from_supabase(sku: str) -> dict | None:
    client = get_data_client()
    if client is None:
        return None

    product_response = client.table("products").select("id,sku,name").eq("sku", sku).limit(1).execute()
    if not product_response.data:
        return None
    product = product_response.data[0]

    suppliers = fetch_all_rows(client, "suppliers", "id,name,normalized_name")
    supplier_by_id = {row["id"]: row for row in suppliers}

    links = (
        client.table("product_suppliers")
        .select("id,product_id,supplier_id,priority,is_active")
        .eq("product_id", product["id"])
        .execute()
    ).data or []

    locations = fetch_all_rows(client, "locations", "id,code,name")
    settings = (
        client.table("product_location_settings")
        .select("id,product_id,location_id,ideal_stock,is_enabled")
        .eq("product_id", product["id"])
        .execute()
    ).data or []
    setting_by_location_id = {row["location_id"]: row for row in settings}

    supplier_main = ""
    supplier_secondary = ""
    for link in links:
        supplier = supplier_by_id.get(link["supplier_id"])
        if not supplier:
            continue
        if link["priority"] == 1:
            supplier_main = supplier["name"]
        elif link["priority"] == 2:
            supplier_secondary = supplier["name"]

    ideal_san_jorge = 0.0
    ideal_el_trebol = 0.0
    for location in locations:
        setting = setting_by_location_id.get(location["id"])
        value = float(setting["ideal_stock"]) if setting else 0.0
        if location["code"] == "san-jorge":
            ideal_san_jorge = value
        elif location["code"] == "el-trebol":
            ideal_el_trebol = value

    return {
        "sku": product["sku"],
        "name": product["name"],
        "supplier_main": supplier_main,
        "supplier_secondary": supplier_secondary,
        "ideal_san_jorge": ideal_san_jorge,
        "ideal_el_trebol": ideal_el_trebol,
        "supplier_options": _list_supplier_options_from_supabase(),
    }


def _save_product_editor_to_supabase(
    sku: str,
    supplier_main: str,
    supplier_secondary: str,
    ideal_san_jorge: float,
    ideal_el_trebol: float,
) -> None:
    client = get_data_client()
    if client is None:
        raise RuntimeError("No hay cliente de datos.")

    product_response = client.table("products").select("id").eq("sku", sku).limit(1).execute()
    if not product_response.data:
        raise RuntimeError("No encontré el producto a editar.")
    product_id = product_response.data[0]["id"]

    supplier_main = str(supplier_main or "").strip()
    supplier_secondary = str(supplier_secondary or "").strip()
    if supplier_secondary and supplier_secondary == supplier_main:
        supplier_secondary = ""

    suppliers = fetch_all_rows(client, "suppliers", "id,name,normalized_name")
    supplier_by_normalized = {row["normalized_name"]: row for row in suppliers}

    def ensure_supplier(name: str) -> str | None:
        if not name:
            return None
        normalized = _normalize_supplier_name(name)
        supplier = supplier_by_normalized.get(normalized)
        if supplier:
            return supplier["id"]
        response = client.table("suppliers").upsert(
            {
                "name": name,
                "normalized_name": normalized,
                "whatsapp": None,
                "contact_channel": None,
                "active_weeks": [],
                "is_active": True,
            },
            on_conflict="normalized_name",
        ).execute()
        supplier_row = response.data[0]
        supplier_by_normalized[normalized] = supplier_row
        return supplier_row["id"]

    main_supplier_id = ensure_supplier(supplier_main)
    secondary_supplier_id = ensure_supplier(supplier_secondary)

    existing_links = (
        client.table("product_suppliers")
        .select("id,priority")
        .eq("product_id", product_id)
        .execute()
    ).data or []
    link_by_priority = {row["priority"]: row for row in existing_links}

    _save_supplier_link(client, product_id, link_by_priority.get(1), main_supplier_id, 1)
    _save_supplier_link(client, product_id, link_by_priority.get(2), secondary_supplier_id, 2)

    locations = fetch_all_rows(client, "locations", "id,code")
    location_by_code = {row["code"]: row["id"] for row in locations}
    settings = (
        client.table("product_location_settings")
        .select("id,location_id")
        .eq("product_id", product_id)
        .execute()
    ).data or []
    existing_setting_ids = {row["location_id"]: row["id"] for row in settings}

    for location_code, ideal_stock in (
        ("san-jorge", ideal_san_jorge),
        ("el-trebol", ideal_el_trebol),
    ):
        location_id = location_by_code[location_code]
        payload = {
            "product_id": product_id,
            "location_id": location_id,
            "ideal_stock": ideal_stock,
            "is_enabled": ideal_stock > 0,
        }
        if location_id in existing_setting_ids:
            client.table("product_location_settings").update(payload).eq("id", existing_setting_ids[location_id]).execute()
        else:
            client.table("product_location_settings").insert(payload).execute()


def _save_supplier_link(client, product_id: str, existing_row: dict | None, supplier_id: str | None, priority: int) -> None:
    if supplier_id:
        payload = {
            "product_id": product_id,
            "supplier_id": supplier_id,
            "priority": priority,
            "is_active": True,
        }
        if existing_row:
            client.table("product_suppliers").update(payload).eq("id", existing_row["id"]).execute()
        else:
            client.table("product_suppliers").upsert(payload, on_conflict="product_id,priority").execute()
    elif existing_row:
        client.table("product_suppliers").delete().eq("id", existing_row["id"]).execute()


def _normalize_supplier_name(value: str) -> str:
    text = str(value or "").strip().upper()
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii")
    text = re.sub(r"\([^)]*\)", " ", text)
    text = re.sub(r"[.,;:_/-]+", " ", text)
    text = re.sub(r"\bS\s*A\s*S\b", " ", text)
    text = re.sub(r"\bS\s*R\s*L\b", " ", text)
    text = re.sub(r"\bS\s*A\b", " ", text)
    text = re.sub(r"\bSOCIEDAD ANONIMA\b", " ", text)
    return re.sub(r"\s+", " ", text).strip()
