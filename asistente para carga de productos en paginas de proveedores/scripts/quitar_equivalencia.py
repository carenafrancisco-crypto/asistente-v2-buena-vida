#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path


def normalize(value: str) -> str:
    replacements = str.maketrans("áéíóúüñÁÉÍÓÚÜÑ", "aeiouunAEIOUUN")
    value = str(value or "").translate(replacements).lower()
    value = re.sub(r"[^a-z0-9\s]", " ", value)
    return re.sub(r"\s+", " ", value).strip()


def main() -> int:
    parser = argparse.ArgumentParser(description="Quita una equivalencia por producto Buena Vida.")
    parser.add_argument("--db", type=Path, required=True)
    parser.add_argument("--proveedor", required=True)
    parser.add_argument("--producto", required=True)
    args = parser.parse_args()

    payload = json.loads(args.db.read_text(encoding="utf-8"))
    provider = normalize(args.proveedor).replace(" ", "")
    product = normalize(args.producto)
    original = payload.get("equivalencias", [])
    kept = [
        item
        for item in original
        if not (
            normalize(item.get("proveedor", "")).replace(" ", "") == provider
            and normalize(item.get("producto_buena_vida", "")) == product
        )
    ]
    payload["equivalencias"] = kept
    args.db.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Quitadas: {len(original) - len(kept)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
