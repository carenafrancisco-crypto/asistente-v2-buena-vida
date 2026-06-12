import argparse
import json
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from app.core.db import get_platform_status, get_supabase_admin_client
from app.services.v413_import_service import (  # noqa: E402
    DEFAULT_CREDENTIALS_PATH,
    DEFAULT_SPREADSHEET_ID,
    build_import_payload,
)


def main() -> None:
    parser = argparse.ArgumentParser(description="Importa datos base desde V4.13 a V5.")
    parser.add_argument("--spreadsheet-id", default=DEFAULT_SPREADSHEET_ID)
    parser.add_argument("--credentials-path", default=str(DEFAULT_CREDENTIALS_PATH))
    parser.add_argument("--commit", action="store_true", help="Graba en Supabase. Sin esto solo hace preview.")
    parser.add_argument(
        "--output",
        default=str(ROOT_DIR / "scripts" / "v413_import_preview.json"),
        help="Ruta del archivo resumen JSON.",
    )
    args = parser.parse_args()

    payload = build_import_payload(
        spreadsheet_id=args.spreadsheet_id,
        credentials_path=args.credentials_path,
    )

    preview = {
        "summary": payload.summary,
        "sample_suppliers": payload.suppliers[:5],
        "sample_products": payload.products[:5],
        "sample_stock_snapshots": payload.stock_snapshots[:5],
    }

    output_path = Path(args.output)
    output_path.write_text(json.dumps(preview, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Preview guardado en: {output_path}")
    print(json.dumps(payload.summary, indent=2, ensure_ascii=False))

    if not args.commit:
        print("Modo preview: no se grabó nada en Supabase.")
        return

    status = get_platform_status()
    if not status["supabase_admin_ready"]:
        raise RuntimeError("Falta SUPABASE_SERVICE_ROLE_KEY o SUPABASE_URL para grabar en Supabase.")

    client = get_supabase_admin_client()
    if client is None:
        raise RuntimeError("No se pudo crear el cliente admin de Supabase.")

    _upsert(client, "locations", payload.locations, "code")
    _upsert(client, "suppliers", payload.suppliers, "normalized_name")
    _upsert(client, "products", payload.products, "sku")

    locations = _index_by(client, "locations", "code")
    suppliers = _index_by(client, "suppliers", "normalized_name")
    products = _index_by(client, "products", "sku")

    missing_suppliers = []
    for row in payload.product_suppliers:
        supplier_key = row["supplier_normalized_name"]
        if supplier_key not in suppliers:
            missing_suppliers.append(
                {
                    "name": supplier_key.title(),
                    "normalized_name": supplier_key,
                    "whatsapp": None,
                    "contact_channel": None,
                    "active_weeks": [],
                    "is_active": True,
                }
            )
    if missing_suppliers:
        deduped_missing_suppliers = _dedupe_dicts(missing_suppliers, "normalized_name")
        _upsert(client, "suppliers", deduped_missing_suppliers, "normalized_name")
        suppliers = _index_by(client, "suppliers", "normalized_name")

    missing_products = []
    for row in payload.product_suppliers:
        sku = row["product_sku"]
        if sku not in products:
            missing_products.append(
                {
                    "sku": sku,
                    "name": f"Producto {sku}",
                    "unit_type": "unit",
                    "dux_item_id": None,
                    "is_active": True,
                }
            )
    for row in payload.product_location_settings:
        sku = row["product_sku"]
        if sku not in products:
            missing_products.append(
                {
                    "sku": sku,
                    "name": f"Producto {sku}",
                    "unit_type": "unit",
                    "dux_item_id": None,
                    "is_active": True,
                }
            )
    for row in payload.stock_snapshots:
        sku = row["product_sku"]
        if sku not in products:
            missing_products.append(
                {
                    "sku": sku,
                    "name": f"Producto {sku}",
                    "unit_type": "unit",
                    "dux_item_id": None,
                    "is_active": True,
                }
            )
    if missing_products:
        deduped_missing_products = _dedupe_dicts(missing_products, "sku")
        _upsert(client, "products", deduped_missing_products, "sku")
        products = _index_by(client, "products", "sku")

    product_suppliers = []
    for row in payload.product_suppliers:
        product_id = products[row["product_sku"]]["id"]
        supplier_id = suppliers[row["supplier_normalized_name"]]["id"]
        product_suppliers.append(
            {
                "product_id": product_id,
                "supplier_id": supplier_id,
                "priority": row["priority"],
                "is_active": row["is_active"],
            }
        )

    location_settings = []
    for row in payload.product_location_settings:
        product_id = products[row["product_sku"]]["id"]
        location_id = locations[row["location_code"]]["id"]
        location_settings.append(
            {
                "product_id": product_id,
                "location_id": location_id,
                "ideal_stock": row["ideal_stock"],
                "is_enabled": row["is_enabled"],
            }
        )

    sync_run = client.table("sync_runs").insert(
        {
            "source": "bridge_v413",
            "status": "running",
            "stats": payload.summary,
        }
    ).execute()
    sync_run_id = sync_run.data[0]["id"]

    stock_snapshots = []
    for row in payload.stock_snapshots:
        product_id = products[row["product_sku"]]["id"]
        location_id = locations[row["location_code"]]["id"]
        stock_snapshots.append(
            {
                "product_id": product_id,
                "location_id": location_id,
                "sync_run_id": sync_run_id,
                "stock_real": row["stock_real"],
                "unit_cost": row["unit_cost"],
                "source": row["source"],
            }
        )

    _upsert(client, "product_suppliers", product_suppliers, "product_id,priority")
    _upsert(client, "product_location_settings", location_settings, "product_id,location_id")
    _insert_in_chunks(client, "stock_snapshots", stock_snapshots)
    client.table("sync_runs").update({"status": "success"}).eq("id", sync_run_id).execute()
    print("Importación completada en Supabase.")


def _upsert(client, table_name: str, rows: list[dict], on_conflict: str) -> None:
    if not rows:
        return
    for chunk in _chunks(rows, 200):
        client.table(table_name).upsert(chunk, on_conflict=on_conflict).execute()


def _insert_in_chunks(client, table_name: str, rows: list[dict]) -> None:
    if not rows:
        return
    for chunk in _chunks(rows, 500):
        client.table(table_name).insert(chunk).execute()


def _index_by(client, table_name: str, key: str) -> dict:
    rows = []
    page_size = 1000
    start = 0
    while True:
        response = (
            client.table(table_name)
            .select("id," + key)
            .range(start, start + page_size - 1)
            .execute()
        )
        batch = response.data or []
        if not batch:
            break
        rows.extend(batch)
        if len(batch) < page_size:
            break
        start += page_size
    return {row[key]: row for row in rows}


def _chunks(rows: list[dict], size: int) -> list[list[dict]]:
    return [rows[index:index + size] for index in range(0, len(rows), size)]


def _dedupe_dicts(rows: list[dict], key: str) -> list[dict]:
    seen = {}
    for row in rows:
        seen[row[key]] = row
    return list(seen.values())


if __name__ == "__main__":
    main()
