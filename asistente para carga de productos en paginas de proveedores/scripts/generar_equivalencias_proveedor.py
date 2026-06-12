#!/usr/bin/env python3
"""
Genera equivalencias sugeridas entre catalogo Buena Vida y catalogo de un proveedor.

Ejemplo:
  python scripts/generar_equivalencias_proveedor.py ^
    --proveedor PEPINO ^
    --catalogo-bv datos/catalogo_buena_vida.json ^
    --catalogo-proveedor datos/catalogo_pepino_aprendido.json ^
    --output datos/equivalencias_pepino_sugeridas.json
"""

from __future__ import annotations

import argparse
import json
import re
import unicodedata
from difflib import SequenceMatcher
from pathlib import Path


STOP_WORDS = {
    "x",
    "por",
    "de",
    "del",
    "la",
    "el",
    "los",
    "las",
    "puro",
    "pura",
    "organico",
    "organica",
    "extra",
    "virgen",
    "premium",
    "natural",
    "sin",
    "con",
    "1k",
    "1kg",
    "kg",
    "gr",
    "g",
    "cc",
    "ml",
    "lt",
    "lts",
    "litro",
    "litros",
    "unidad",
    "unidades",
    "u",
}


def normalize(value: str) -> str:
    value = str(value or "")
    try:
        value = value.encode("latin1").decode("utf-8")
    except UnicodeError:
        pass
    value = unicodedata.normalize("NFKD", value)
    value = "".join(char for char in value if not unicodedata.combining(char)).lower()
    value = re.sub(r"[^a-z0-9\s]", " ", value)
    return re.sub(r"\s+", " ", value).strip()


def norm_supplier(value: str) -> str:
    return normalize(value).replace(" ", "")


def tokens(value: str) -> list[str]:
    result = []
    for token in normalize(value).split():
        if token and token not in STOP_WORDS and not token.isdigit():
            result.append(token)
    return result


def brand_hint(value: str) -> str:
    parts = tokens(value)
    if not parts:
        return ""
    # Muchos productos internos empiezan por marca.
    return parts[0]


def score_product(internal_name: str, provider_name: str) -> float:
    internal_tokens = set(tokens(internal_name))
    provider_tokens = set(tokens(provider_name))
    if not internal_tokens or not provider_tokens:
        return 0.0

    common = internal_tokens & provider_tokens
    recall = len(common) / len(internal_tokens)
    precision = len(common) / len(provider_tokens)
    ratio = SequenceMatcher(None, normalize(internal_name), normalize(provider_name)).ratio()

    brand_bonus = 0.0
    hint = brand_hint(internal_name)
    if hint and hint in provider_tokens:
        brand_bonus = 0.08

    return round(min(1.0, recall * 0.58 + precision * 0.18 + ratio * 0.20 + brand_bonus), 4)


def search_hint(internal_name: str, provider_name: str = "") -> str:
    internal_tokens = tokens(internal_name)
    provider_tokens = set(tokens(provider_name))
    common = [token for token in internal_tokens if token in provider_tokens]
    if common:
        return " ".join(common[:4])
    return " ".join(internal_tokens[:4]) or internal_name


def is_product_for_supplier(product: dict, proveedor_norm: str) -> bool:
    p1 = norm_supplier(product.get("proveedor", ""))
    p2 = norm_supplier(product.get("proveedor_2", ""))
    return p1 == proveedor_norm or p2 == proveedor_norm


def confidence_state(score: float) -> str:
    if score >= 0.78:
        return "sugerido_alto"
    if score >= 0.58:
        return "sugerido_medio"
    return "pendiente"


def main() -> int:
    parser = argparse.ArgumentParser(description="Genera equivalencias proveedor.")
    parser.add_argument("--proveedor", required=True)
    parser.add_argument("--catalogo-bv", type=Path, required=True)
    parser.add_argument("--catalogo-proveedor", type=Path, required=True)
    parser.add_argument("--output", "-o", type=Path, required=True)
    args = parser.parse_args()

    bv_catalog = json.loads(args.catalogo_bv.read_text(encoding="utf-8"))
    provider_catalog = json.loads(args.catalogo_proveedor.read_text(encoding="utf-8"))

    proveedor_norm = norm_supplier(args.proveedor)
    internal_products = [
        product
        for product in bv_catalog.get("productos", [])
        if is_product_for_supplier(product, proveedor_norm)
    ]
    provider_products = provider_catalog.get("productos", [])

    equivalences = []
    for product in internal_products:
        internal_name = product.get("producto", "")
        candidates = [
            {
                "score": score_product(internal_name, candidate.get("nombre", "")),
                "product_id": candidate.get("product_id", ""),
                "sku": candidate.get("sku", ""),
                "nombre": candidate.get("nombre", ""),
                "url": candidate.get("url", ""),
                "precio": candidate.get("precio", ""),
            }
            for candidate in provider_products
        ]
        candidates.sort(key=lambda item: item["score"], reverse=True)
        top = candidates[:5]
        best = top[0] if top else {}
        score = float(best.get("score", 0) or 0)
        equivalences.append(
            {
                "proveedor": args.proveedor,
                "codigo_buena_vida": product.get("codigo", ""),
                "producto_buena_vida": internal_name,
                "proveedor_operativo": product.get("proveedor", ""),
                "proveedor_operativo_2": product.get("proveedor_2", ""),
                "busqueda_usable": search_hint(internal_name, str(best.get("nombre", ""))),
                "estado": confidence_state(score),
                "confianza": score,
                "match": best,
                "candidatos": top,
            }
        )

    payload = {
        "proveedor": args.proveedor,
        "catalogo_buena_vida": str(args.catalogo_bv),
        "catalogo_proveedor": str(args.catalogo_proveedor),
        "productos_buena_vida": len(internal_products),
        "productos_proveedor": len(provider_products),
        "equivalencias": equivalences,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Equivalencias generadas: {len(equivalences)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
