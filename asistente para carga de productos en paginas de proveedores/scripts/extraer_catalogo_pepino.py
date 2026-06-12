#!/usr/bin/env python3
"""
Extrae productos desde un Ctrl+S de la tienda de Pepino.

Uso:
  python scripts/extraer_catalogo_pepino.py "Tienda _ Distribuidora Pepino.html" --output datos/catalogo_pepino.json
"""

from __future__ import annotations

import argparse
import html
import json
import re
from pathlib import Path


PRODUCT_RE = re.compile(
    r'<div class="o_wsale_product_btn"\s+'
    r'(?P<attrs>[^>]*?data-product_id="(?P<id>[^"]+)"[^>]*?)></div>',
    re.IGNORECASE | re.DOTALL,
)

ATTR_RE = re.compile(r'(?P<name>data-[\w-]+)="(?P<value>[^"]*)"')
HREF_RE = re.compile(r'<a[^>]+itemprop="name"[^>]+href="(?P<href>[^"]+)"', re.IGNORECASE)
IMG_RE = re.compile(r'<img[^>]+src="(?P<src>[^"]+)"[^>]+alt="(?P<alt>[^"]*)"', re.IGNORECASE)


def clean(value: str) -> str:
    return html.unescape(value or "").strip()


def extract_window(text: str, start: int, radius: int = 1600) -> str:
    return text[max(0, start - radius) : min(len(text), start + radius)]


def extract_products(path: Path) -> list[dict[str, object]]:
    text = path.read_text(encoding="utf-8", errors="ignore")
    products_by_id: dict[str, dict[str, object]] = {}

    for match in PRODUCT_RE.finditer(text):
        attrs = {m.group("name"): clean(m.group("value")) for m in ATTR_RE.finditer(match.group("attrs"))}
        product_id = attrs.get("data-product_id", match.group("id"))
        sku = attrs.get("data-product_sku", "")
        name = attrs.get("data-product_name", "")
        price = attrs.get("data-product_price", "")

        window = extract_window(text, match.start())
        href_match = HREF_RE.search(window)
        img_match = IMG_RE.search(window)

        product = {
            "product_id": product_id,
            "sku": sku,
            "nombre": name,
            "precio": float(price) if str(price).replace(".", "", 1).isdigit() else price,
            "url": clean(href_match.group("href")) if href_match else "",
            "imagen": clean(img_match.group("src")) if img_match else "",
            "imagen_alt": clean(img_match.group("alt")) if img_match else "",
        }
        products_by_id[str(product_id)] = product

    return sorted(products_by_id.values(), key=lambda item: str(item.get("nombre", "")).lower())


def main() -> int:
    parser = argparse.ArgumentParser(description="Extrae catalogo desde HTML guardado de Pepino.")
    parser.add_argument("html", type=Path)
    parser.add_argument("--output", "-o", type=Path, required=True)
    args = parser.parse_args()

    products = extract_products(args.html)
    payload = {
        "proveedor": "PEPINO",
        "origen": str(args.html),
        "cantidad": len(products),
        "productos": products,
    }

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Productos extraidos: {len(products)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

