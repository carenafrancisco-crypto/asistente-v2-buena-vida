#!/usr/bin/env python3
"""
Sugiere equivalencias entre un pedido Buena Vida y el catalogo extraido de Pepino.

Uso:
  python scripts/matchear_pedido_pepino.py datos/pedido_pepino_generado.json datos/catalogo_pepino.json --output datos/matches_pepino.json
"""

from __future__ import annotations

import argparse
import json
import re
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
}

SYNONYMS = {
    "abeja": ["abeja", "miel"],
    "miel": ["miel", "abeja"],
    "arandanos": ["arandanos", "arándanos"],
    "lentejas": ["lentejas", "lenteja"],
}


def normalize(value: str) -> str:
    replacements = str.maketrans("áéíóúüñÁÉÍÓÚÜÑ", "aeiouunAEIOUUN")
    value = str(value or "").translate(replacements).lower()
    value = re.sub(r"[^a-z0-9\s]", " ", value)
    return re.sub(r"\s+", " ", value).strip()


def tokens(value: str) -> list[str]:
    result = []
    for token in normalize(value).split():
      if token and token not in STOP_WORDS and not token.isdigit():
          result.append(token)
    return result


def expand_tokens(items: list[str]) -> set[str]:
    expanded = set(items)
    for item in items:
        expanded.update(SYNONYMS.get(item, []))
    return expanded


def score(query: str, candidate: str) -> float:
    query_tokens = expand_tokens(tokens(query))
    candidate_tokens = expand_tokens(tokens(candidate))
    if not query_tokens or not candidate_tokens:
        return 0

    overlap = len(query_tokens & candidate_tokens) / len(query_tokens)
    coverage = len(query_tokens & candidate_tokens) / len(candidate_tokens)
    ratio = SequenceMatcher(None, normalize(query), normalize(candidate)).ratio()
    return round((overlap * 0.62) + (coverage * 0.18) + (ratio * 0.20), 4)


def search_hint(product_name: str, best_name: str = "") -> str:
    product_tokens = tokens(product_name)
    if best_name:
        candidate_tokens = tokens(best_name)
        common = [token for token in product_tokens if token in candidate_tokens]
        if common:
            return " ".join(common[:4])
    return " ".join(product_tokens[:4]) or product_name


def main() -> int:
    parser = argparse.ArgumentParser(description="Matchea pedido contra catalogo Pepino.")
    parser.add_argument("pedido", type=Path)
    parser.add_argument("catalogo", type=Path)
    parser.add_argument("--output", "-o", type=Path, required=True)
    args = parser.parse_args()

    order = json.loads(args.pedido.read_text(encoding="utf-8"))
    catalog = json.loads(args.catalogo.read_text(encoding="utf-8"))
    catalog_products = catalog.get("productos", [])

    matches = []
    for item in order.get("productos", []):
        product = item.get("producto", "")
        scored = [
            {
                "score": score(product, candidate.get("nombre", "")),
                "sku": candidate.get("sku", ""),
                "nombre": candidate.get("nombre", ""),
                "url": candidate.get("url", ""),
                "precio": candidate.get("precio", ""),
                "product_id": candidate.get("product_id", ""),
            }
            for candidate in catalog_products
        ]
        scored.sort(key=lambda row: row["score"], reverse=True)
        top = scored[:5]
        best = top[0] if top else {}
        matches.append(
            {
                "producto_pedido": product,
                "cantidad": item.get("cantidad_a_pedir", {}),
                "stock_real": item.get("stock_real", ""),
                "busqueda_sugerida": search_hint(product, str(best.get("nombre", ""))),
                "mejor_match": best,
                "candidatos": top,
                "estado": "sugerido" if best.get("score", 0) >= 0.45 else "sin_match_confiable",
            }
        )

    payload = {
        "proveedor": "PEPINO",
        "pedido": args.pedido.name,
        "catalogo": args.catalogo.name,
        "matches": matches,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Matches generados: {len(matches)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

