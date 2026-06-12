import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path

import pandas as pd

from app.core.google_sheets import read_sheet_as_dataframe


DEFAULT_SPREADSHEET_ID = "1Isz4MZANJNHm_NUhZH2VTuyENli8LUXykWdSL_-oO0I"
DEFAULT_CREDENTIALS_PATH = (
    Path(r"C:\Users\Usuario\Desktop\sandbox de codex\VERSION APP proveedores codex")
    / "glass-setting-490410-q4-e3bf92bb93bb.json"
)

LOCATION_ROWS = [
    {"code": "san-jorge", "name": "San Jorge", "dux_deposit_id": 10752},
    {"code": "el-trebol", "name": "El Trebol", "dux_deposit_id": 10754},
]


@dataclass
class ImportPayload:
    locations: list[dict]
    suppliers: list[dict]
    products: list[dict]
    product_suppliers: list[dict]
    product_location_settings: list[dict]
    stock_snapshots: list[dict]
    summary: dict


def build_import_payload(
    spreadsheet_id: str = DEFAULT_SPREADSHEET_ID,
    credentials_path: str | Path = DEFAULT_CREDENTIALS_PATH,
) -> ImportPayload:
    stock_df = read_sheet_as_dataframe(spreadsheet_id, "Stock", credentials_path)
    suppliers_df = read_sheet_as_dataframe(spreadsheet_id, "proveedores datos", credentials_path)
    stock_real_df = read_sheet_as_dataframe(
        spreadsheet_id,
        "Stock real y codigos de product",
        credentials_path,
    )

    stock_df = _normalize_stock_sheet(stock_df)
    suppliers_df = _normalize_suppliers_sheet(suppliers_df)
    stock_real_df = _normalize_stock_real_sheet(stock_real_df)

    suppliers = _build_suppliers(suppliers_df)
    products = _build_products(stock_df, stock_real_df)
    product_suppliers = _build_product_suppliers(stock_df)
    product_location_settings = _build_location_settings(stock_df)
    stock_snapshots = _build_stock_snapshots(stock_real_df)

    return ImportPayload(
        locations=LOCATION_ROWS,
        suppliers=suppliers,
        products=products,
        product_suppliers=product_suppliers,
        product_location_settings=product_location_settings,
        stock_snapshots=stock_snapshots,
        summary={
            "suppliers": len(suppliers),
            "products": len(products),
            "product_suppliers": len(product_suppliers),
            "product_location_settings": len(product_location_settings),
            "stock_snapshots": len(stock_snapshots),
        },
    )


def _normalize_stock_sheet(df: pd.DataFrame) -> pd.DataFrame:
    data = df.copy()
    rename_map = {}
    for column in data.columns:
        canon = _canon(column)
        if canon == "CODIGO":
            rename_map[column] = "sku"
        elif canon == "PRODUCTO":
            rename_map[column] = "product_name"
        elif canon == "PROVEEDOR":
            rename_map[column] = "supplier_main"
        elif canon == "PROVEEDOR 2":
            rename_map[column] = "supplier_secondary"
        elif canon == "STOCK IDEAL SAN JORGE":
            rename_map[column] = "ideal_san_jorge"
        elif canon == "STOCK IDEAL EL TREBOL":
            rename_map[column] = "ideal_el_trebol"
    data = data.rename(columns=rename_map)

    for required in ["sku", "product_name", "supplier_main", "ideal_san_jorge", "ideal_el_trebol"]:
        if required not in data.columns:
            data[required] = ""
    if "supplier_secondary" not in data.columns:
        data["supplier_secondary"] = ""

    data["sku"] = data["sku"].apply(_normalize_code)
    data["product_name"] = data["product_name"].astype(str).str.strip()
    data["supplier_main"] = data["supplier_main"].astype(str).str.strip()
    data["supplier_secondary"] = data["supplier_secondary"].astype(str).str.strip()
    data["ideal_san_jorge"] = data["ideal_san_jorge"].apply(_to_number)
    data["ideal_el_trebol"] = data["ideal_el_trebol"].apply(_to_number)
    data = data[data["sku"] != ""].copy()
    return data


def _normalize_suppliers_sheet(df: pd.DataFrame) -> pd.DataFrame:
    data = df.copy()
    rename_map = {}
    for column in data.columns:
        canon = _canon(column)
        if canon == "PROVEEDOR":
            rename_map[column] = "name"
        elif canon == "WHATSAPP":
            rename_map[column] = "whatsapp"
        elif canon == "METODO DE PEDIDO":
            rename_map[column] = "contact_channel"
        elif canon == "SEMANA":
            rename_map[column] = "weeks"
    data = data.rename(columns=rename_map)

    for required in ["name", "whatsapp", "contact_channel", "weeks"]:
        if required not in data.columns:
            data[required] = ""

    data["name"] = data["name"].astype(str).str.strip()
    data["whatsapp"] = data["whatsapp"].astype(str).str.strip()
    data["contact_channel"] = data["contact_channel"].astype(str).str.strip()
    data["weeks"] = data["weeks"].apply(_parse_weeks)
    data = data[data["name"] != ""].copy()
    data = data.drop_duplicates(subset=["name"])
    return data


def _normalize_stock_real_sheet(df: pd.DataFrame) -> pd.DataFrame:
    data = df.copy()
    rename_map = {}
    for column in data.columns:
        canon = _canon(column)
        if canon in {"CODIGO PRODUCTO", "CODIGO", "CÓDIGO PRODUCTO"}:
            rename_map[column] = "sku"
        elif canon == "PRODUCTO":
            rename_map[column] = "product_name"
        elif canon == "STOCK REAL SAN JORGE":
            rename_map[column] = "stock_real_san_jorge"
        elif canon == "STOCK REAL EL TREBOL":
            rename_map[column] = "stock_real_el_trebol"
        elif canon == "STOCK REAL":
            rename_map[column] = "stock_real"
        elif canon == "COSTO DUX":
            rename_map[column] = "unit_cost"
    data = data.rename(columns=rename_map)

    if "stock_real_san_jorge" not in data.columns:
        data["stock_real_san_jorge"] = data["stock_real"] if "stock_real" in data.columns else 0
    if "stock_real_el_trebol" not in data.columns:
        data["stock_real_el_trebol"] = 0
    if "unit_cost" not in data.columns:
        data["unit_cost"] = 0

    data["sku"] = data["sku"].apply(_normalize_code) if "sku" in data.columns else ""
    data["stock_real_san_jorge"] = data["stock_real_san_jorge"].apply(_to_number)
    data["stock_real_el_trebol"] = data["stock_real_el_trebol"].apply(_to_number)
    data["unit_cost"] = data["unit_cost"].apply(_to_number)
    data = data[data["sku"] != ""].copy()
    return data


def _build_suppliers(df: pd.DataFrame) -> list[dict]:
    rows = []
    for _, row in df.iterrows():
        rows.append(
            {
                "name": row["name"],
                "normalized_name": _normalize_supplier_name(row["name"]),
                "whatsapp": row["whatsapp"] or None,
                "contact_channel": row["contact_channel"] or None,
                "active_weeks": row["weeks"],
                "is_active": True,
            }
        )
    return rows


def _build_products(stock_df: pd.DataFrame, stock_real_df: pd.DataFrame) -> list[dict]:
    rows = []
    seen = set()
    for _, row in stock_df.iterrows():
        sku = row["sku"]
        if sku in seen:
            continue
        seen.add(sku)
        rows.append(
            {
                "sku": sku,
                "name": row["product_name"],
                "unit_type": "fraction" if _is_fraction(row["product_name"]) else "unit",
                "dux_item_id": None,
                "is_active": True,
            }
        )

    if "product_name" in stock_real_df.columns:
        for _, row in stock_real_df.iterrows():
            sku = row["sku"]
            if sku in seen:
                continue
            seen.add(sku)
            name = str(row.get("product_name", "")).strip() or f"Producto {sku}"
            rows.append(
                {
                    "sku": sku,
                    "name": name,
                    "unit_type": "fraction" if _is_fraction(name) else "unit",
                    "dux_item_id": None,
                    "is_active": True,
                }
            )
    return rows


def _build_product_suppliers(df: pd.DataFrame) -> list[dict]:
    rows = []
    seen = set()
    for _, row in df.iterrows():
        for priority, column in ((1, "supplier_main"), (2, "supplier_secondary")):
            supplier_name = str(row.get(column, "")).strip()
            if not supplier_name:
                continue
            key = (row["sku"], _normalize_supplier_name(supplier_name), priority)
            if key in seen:
                continue
            seen.add(key)
            rows.append(
                {
                    "product_sku": row["sku"],
                    "supplier_normalized_name": _normalize_supplier_name(supplier_name),
                    "priority": priority,
                    "is_active": True,
                }
            )
    return rows


def _build_location_settings(df: pd.DataFrame) -> list[dict]:
    rows = []
    for _, row in df.iterrows():
        for location_code, field in (
            ("san-jorge", "ideal_san_jorge"),
            ("el-trebol", "ideal_el_trebol"),
        ):
            ideal_stock = _to_number(row.get(field, 0))
            rows.append(
                {
                    "product_sku": row["sku"],
                    "location_code": location_code,
                    "ideal_stock": ideal_stock,
                    "is_enabled": ideal_stock > 0,
                }
            )
    return rows


def _build_stock_snapshots(df: pd.DataFrame) -> list[dict]:
    rows = []
    for _, row in df.iterrows():
        for location_code, field in (
            ("san-jorge", "stock_real_san_jorge"),
            ("el-trebol", "stock_real_el_trebol"),
        ):
            rows.append(
                {
                    "product_sku": row["sku"],
                    "location_code": location_code,
                    "stock_real": _to_number(row.get(field, 0)),
                    "unit_cost": _to_number(row.get("unit_cost", 0)),
                    "source": "manual_import",
                }
            )
    return rows


def _canon(value: str) -> str:
    text = str(value or "").strip().upper()
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii")
    text = re.sub(r"[^A-Z0-9]+", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def _normalize_code(value: object) -> str:
    text = str(value or "").strip()
    if text.endswith(".0"):
        text = text[:-2]
    return text


def _to_number(value: object) -> float:
    text = str(value or "").strip().replace(",", ".")
    if text in {"", "nan", "None"}:
        return 0.0
    try:
        return float(text)
    except ValueError:
        return 0.0


def _parse_weeks(value: object) -> list[int]:
    text = str(value or "").strip()
    if text in {"", "0", "0.0", "nan", "None"}:
        return []
    parts = re.split(r"[;,/ ]+", text)
    return [int(part) for part in parts if part.isdigit()]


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


def _is_fraction(product_name: str) -> bool:
    return bool(re.search(r"x\s*100\s*g", str(product_name), re.IGNORECASE))
