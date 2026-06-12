import time
from collections import defaultdict

import httpx

from app.core.config import get_settings
from app.core.db import get_supabase_admin_client
from app.repositories.supabase_support import fetch_all_rows


DUX_DEPOSITO_SAN_JORGE = 10752
DUX_DEPOSITO_EL_TREBOL = 10754


def run_dux_sync() -> dict:
    settings = get_settings()
    if not settings.dux_token:
        raise RuntimeError("Falta DUX_TOKEN en el .env.")

    client = get_supabase_admin_client()
    if client is None:
        raise RuntimeError("No hay cliente admin de Supabase configurado.")

    sync_run_response = client.table("sync_runs").insert(
        {
            "source": "dux",
            "status": "running",
            "stats": {},
        }
    ).execute()
    sync_run_id = sync_run_response.data[0]["id"]

    try:
        items = _download_dux_items(settings.dux_base_url, settings.dux_token)
        summary = _apply_dux_items(client, items, sync_run_id)
        client.table("sync_runs").update(
            {
                "status": "success",
                "stats": summary,
            }
        ).eq("id", sync_run_id).execute()
        return summary
    except Exception as exc:
        client.table("sync_runs").update(
            {
                "status": "failed",
                "error_text": str(exc),
            }
        ).eq("id", sync_run_id).execute()
        raise


def _download_dux_items(base_url: str, token: str) -> list[dict]:
    items: list[dict] = []
    offset = 0
    limit = 50
    while True:
        data = _dux_get(
            base_url=base_url,
            token=token,
            endpoint="items",
            params={"offset": offset, "limit": limit},
        )
        results = data.get("results", [])
        items.extend(results)
        if len(results) < limit:
            break
        offset += limit
        time.sleep(1.5)
    return items


def _dux_get(base_url: str, token: str, endpoint: str, params: dict | None = None) -> dict:
    url = f"{base_url}/{endpoint}"
    headers = {"Authorization": token, "Content-Type": "application/json"}
    response = httpx.get(url, headers=headers, params=params or {}, timeout=30.0)
    if response.status_code == 429:
        time.sleep(6)
        response = httpx.get(url, headers=headers, params=params or {}, timeout=30.0)
    response.raise_for_status()
    return response.json()


def _apply_dux_items(client, items: list[dict], sync_run_id: str) -> dict:
    normalized_items = [_normalize_dux_item(item) for item in items]
    normalized_items = [item for item in normalized_items if item["enabled"]]

    products = fetch_all_rows(client, "products", "id,sku,name")
    suppliers = fetch_all_rows(client, "suppliers", "id,name,normalized_name")
    locations = fetch_all_rows(client, "locations", "id,code,dux_deposit_id")

    product_by_sku = {row["sku"]: row for row in products}
    supplier_by_normalized_name = {row["normalized_name"]: row for row in suppliers}
    location_by_code = {row["code"]: row for row in locations}

    new_products = []
    new_suppliers = []
    for item in normalized_items:
        if item["sku"] not in product_by_sku:
            new_products.append(
                {
                    "sku": item["sku"],
                    "name": item["name"],
                    "unit_type": "unit",
                    "dux_item_id": item["sku"],
                    "is_active": True,
                }
            )
        supplier_key = item["supplier_normalized_name"]
        if supplier_key and supplier_key not in supplier_by_normalized_name:
            new_suppliers.append(
                {
                    "name": item["supplier_name"],
                    "normalized_name": supplier_key,
                    "whatsapp": None,
                    "contact_channel": None,
                    "active_weeks": [],
                    "is_active": True,
                }
            )

    if new_suppliers:
        client.table("suppliers").upsert(
            _dedupe_dicts(new_suppliers, "normalized_name"),
            on_conflict="normalized_name",
        ).execute()
        suppliers = fetch_all_rows(client, "suppliers", "id,name,normalized_name")
        supplier_by_normalized_name = {row["normalized_name"]: row for row in suppliers}

    if new_products:
        client.table("products").upsert(
            _dedupe_dicts(new_products, "sku"),
            on_conflict="sku",
        ).execute()
        products = fetch_all_rows(client, "products", "id,sku,name")
        product_by_sku = {row["sku"]: row for row in products}

    product_suppliers = fetch_all_rows(client, "product_suppliers", "product_id,supplier_id,priority,is_active")
    known_product_supplier_pairs = {
        (row["product_id"], row["supplier_id"], row["priority"]) for row in product_suppliers
    }
    known_product_supplier_any_priority = {
        (row["product_id"], row["supplier_id"]) for row in product_suppliers
    }
    supplier_links = []
    for item in normalized_items:
        supplier_key = item["supplier_normalized_name"]
        if not supplier_key:
            continue
        product_id = product_by_sku[item["sku"]]["id"]
        supplier_id = supplier_by_normalized_name[supplier_key]["id"]
        pair = (product_id, supplier_id, 1)
        if pair in known_product_supplier_pairs or (product_id, supplier_id) in known_product_supplier_any_priority:
            continue
        known_product_supplier_pairs.add(pair)
        known_product_supplier_any_priority.add((product_id, supplier_id))
        supplier_links.append(
            {
                "product_id": product_id,
                "supplier_id": supplier_id,
                "priority": 1,
                "is_active": True,
            }
        )
    if supplier_links:
        _upsert_in_chunks(client, "product_suppliers", supplier_links, "product_id,priority")

    snapshots = []
    snapshots_by_location = defaultdict(int)
    for item in normalized_items:
        product_id = product_by_sku[item["sku"]]["id"]
        for location_code, stock_value in item["stock_by_location"].items():
            location = location_by_code.get(location_code)
            if not location:
                continue
            snapshots.append(
                {
                    "product_id": product_id,
                    "location_id": location["id"],
                    "sync_run_id": sync_run_id,
                    "stock_real": stock_value,
                    "unit_cost": item["unit_cost"],
                    "source": "dux",
                }
            )
            snapshots_by_location[location_code] += 1

    _insert_in_chunks(client, "stock_snapshots", snapshots)

    return {
        "products_seen": len(normalized_items),
        "products_created": len(_dedupe_dicts(new_products, "sku")),
        "suppliers_created": len(_dedupe_dicts(new_suppliers, "normalized_name")),
        "stock_snapshots_created": len(snapshots),
        "san_jorge_snapshots": snapshots_by_location["san-jorge"],
        "el_trebol_snapshots": snapshots_by_location["el-trebol"],
    }


def _normalize_dux_item(item: dict) -> dict:
    supplier_name = ""
    supplier = item.get("proveedor")
    if supplier and supplier.get("proveedor"):
        supplier_name = str(supplier["proveedor"]).strip()

    stock_by_location = {
        "san-jorge": 0.0,
        "el-trebol": 0.0,
    }
    for row in item.get("stock", []):
        deposit_id = row.get("id")
        try:
            stock_value = max(float(row.get("stock_real") or 0), 0.0)
        except Exception:
            stock_value = 0.0
        if deposit_id == DUX_DEPOSITO_SAN_JORGE:
            stock_by_location["san-jorge"] = stock_value
        elif deposit_id == DUX_DEPOSITO_EL_TREBOL:
            stock_by_location["el-trebol"] = stock_value

    try:
        unit_cost = float(item.get("costo") or 0)
    except Exception:
        unit_cost = 0.0

    return {
        "sku": str(item.get("cod_item", "")).strip(),
        "name": str(item.get("item", "")).strip(),
        "supplier_name": supplier_name,
        "supplier_normalized_name": _normalize_supplier_name(supplier_name),
        "unit_cost": unit_cost,
        "enabled": str(item.get("habilitado", "S")).strip().upper() == "S",
        "stock_by_location": stock_by_location,
    }


def _normalize_supplier_name(value: str) -> str:
    import re
    import unicodedata

    text = str(value or "").strip().upper()
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii")
    text = re.sub(r"\([^)]*\)", " ", text)
    text = re.sub(r"[.,;:_/-]+", " ", text)
    text = re.sub(r"\bS\s*A\s*S\b", " ", text)
    text = re.sub(r"\bS\s*R\s*L\b", " ", text)
    text = re.sub(r"\bS\s*A\b", " ", text)
    text = re.sub(r"\bSOCIEDAD ANONIMA\b", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def _dedupe_dicts(rows: list[dict], key: str) -> list[dict]:
    seen = {}
    for row in rows:
        seen[row[key]] = row
    return list(seen.values())


def _upsert_in_chunks(client, table_name: str, rows: list[dict], on_conflict: str) -> None:
    if not rows:
        return
    for chunk in _chunks(rows, 200):
        client.table(table_name).upsert(chunk, on_conflict=on_conflict).execute()


def _insert_in_chunks(client, table_name: str, rows: list[dict]) -> None:
    if not rows:
        return
    for chunk in _chunks(rows, 500):
        client.table(table_name).insert(chunk).execute()


def _chunks(rows: list[dict], size: int) -> list[list[dict]]:
    return [rows[index:index + size] for index in range(0, len(rows), size)]
