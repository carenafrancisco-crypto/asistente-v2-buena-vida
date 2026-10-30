#!/usr/bin/env python3
"""
Importa productos habilitados desde la API de Dux usando el .env de la app local.

No imprime ni guarda el token.

Uso:
  python scripts/importar_catalogo_dux.py --env "..\\app local\\.env" --output datos/catalogo_dux.json
"""

from __future__ import annotations

import argparse
import json
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path


DUX_BASE_URL = "https://erp.duxsoftware.com.ar/WSERP/rest/services"
DUX_DEPOSITO_SAN_JORGE = 10752
DUX_DEPOSITO_EL_TREBOL = 10754
DUX_DEPOSITO_DISTRIB = 12755


def read_token(env_path: Path) -> str:
    for line in env_path.read_text(encoding="utf-8").splitlines():
        if line.strip().startswith("DUX_TOKEN="):
            token = line.split("=", 1)[1].strip()
            if token:
                return token
    raise RuntimeError("No encontre DUX_TOKEN en el .env indicado.")


def dux_get(token: str, endpoint: str, params: dict[str, object] | None = None) -> dict:
    query = urllib.parse.urlencode(params or {})
    url = f"{DUX_BASE_URL}/{endpoint}"
    if query:
        url += f"?{query}"

    request = urllib.request.Request(
        url,
        headers={
            "Authorization": token,
            "Content-Type": "application/json",
            # Dux responde 403 al User-Agent por defecto de urllib (medido 2026-10-30; con curl anda).
            "User-Agent": "curl/8.0",
        },
        method="GET",
    )
    try:
        with urllib.request.urlopen(request, timeout=25) as response:
            return json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        if exc.code == 429:
            time.sleep(6)
            return dux_get(token, endpoint, params)
        raise


def import_items(token: str) -> list[dict[str, object]]:
    all_items = []
    offset = 0
    limit = 50

    while True:
        data = dux_get(token, "items", {"offset": offset, "limit": limit})
        results = data.get("results", [])
        all_items.extend(results)
        total = data.get("paging", {}).get("total", "?")
        print(f"Importados {len(all_items)} / {total}")

        if len(results) < limit:
            break
        offset += limit
        time.sleep(6)

    return all_items


def stock_by_deposit(item: dict, deposit_id: int) -> float:
    for deposit in item.get("stock", []) or []:
        if deposit.get("id") != deposit_id:
            continue
        try:
            return max(float(deposit.get("stock_real") or 0), 0.0)
        except (TypeError, ValueError):
            return 0.0
    return 0.0


def first_text(item: dict, keys: tuple[str, ...]) -> str:
    for key in keys:
        value = str(item.get(key, "")).strip()
        if value:
            return value
    return ""


def parse_float(value) -> float | None:
    try:
        if value in ("", None):
            return None
        return float(str(value).replace(",", "."))
    except (TypeError, ValueError):
        return None


def normalize_item(item: dict) -> dict[str, object] | None:
    if str(item.get("habilitado", "S")).strip().upper() != "S":
        return None

    provider = ""
    provider_obj = item.get("proveedor")
    if isinstance(provider_obj, dict):
        provider = str(provider_obj.get("proveedor") or "").strip()

    try:
        cost = float(item.get("costo") or 0)
    except (TypeError, ValueError):
        cost = 0.0

    return {
        "codigo": str(item.get("cod_item", "")).strip(),
        "sku_proveedor": first_text(item, ("sku", "sku_proveedor", "codigo_proveedor", "cod_proveedor")),
        "producto": str(item.get("item", "")).strip(),
        "descripcion": first_text(item, ("descripcion", "descripcion_corta", "detalle", "desc", "observacion")),
        "proveedor_dux": provider,
        "codigo_barras": first_text(item, ("codigo_barras", "cod_barra", "barcode", "ean")),
        "precio_venta_dux": parse_float(item.get("precio_venta") or item.get("precio")),
        "stock_real_san_jorge": stock_by_deposit(item, DUX_DEPOSITO_SAN_JORGE),
        "stock_real_el_trebol": stock_by_deposit(item, DUX_DEPOSITO_EL_TREBOL),
        "stock_real_distribuidora": stock_by_deposit(item, DUX_DEPOSITO_DISTRIB),
        "costo_dux": cost,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Importa catalogo vivo desde Dux.")
    parser.add_argument("--env", type=Path, required=True, help="Ruta al .env con DUX_TOKEN")
    parser.add_argument("--output", "-o", type=Path, required=True)
    args = parser.parse_args()

    token = read_token(args.env)
    raw_items = import_items(token)
    products = [item for item in (normalize_item(raw) for raw in raw_items) if item]

    payload = {
        "origen": "dux_api",
        "cantidad": len(products),
        "productos": products,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Productos Dux guardados: {len(products)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
