#!/usr/bin/env python3
"""
Convierte equivalencias sugeridas en una base estable por proveedor.

La base estable no modifica Dux ni el generador de pedidos. Solo guarda el
mapa entre productos Buena Vida y productos/SKU de cada proveedor.

Ejemplo:
  python scripts/consolidar_equivalencias_proveedor.py ^
    --proveedor PEPINO ^
    --sugeridas datos/equivalencias_pepino_sugeridas.json ^
    --output datos/equivalencias_consolidadas_para_revisar.json
"""

from __future__ import annotations

import argparse
import json
import re
from datetime import datetime, timezone
from pathlib import Path


def normalize(value: str) -> str:
    replacements = str.maketrans("áéíóúüñÁÉÍÓÚÜÑ", "aeiouunAEIOUUN")
    value = str(value or "").translate(replacements).lower()
    value = re.sub(r"[^a-z0-9\s]", " ", value)
    return re.sub(r"\s+", " ", value).strip()


def provider_key(value: str) -> str:
    return normalize(value).replace(" ", "")


def equivalence_key(provider: str, codigo: str, producto: str) -> str:
    if codigo:
        return f"{provider_key(provider)}:codigo:{codigo}"
    return f"{provider_key(provider)}:producto:{normalize(producto)}"


def is_confirmed(record: dict) -> bool:
    return str(record.get("estado", "")).lower() in {"confirmado", "manual"}


def load_existing(path: Path) -> dict:
    if not path.exists():
        return {
            "schema_version": "equivalencias_proveedor.v1",
            "descripcion": "Mapa paralelo entre productos Buena Vida/Dux y productos de proveedores.",
            "equivalencias": [],
        }
    return json.loads(path.read_text(encoding="utf-8"))


def record_from_suggestion(provider: str, item: dict, now: str) -> dict:
    match = item.get("match", {}) or {}
    estado = str(item.get("estado", "") or "pendiente")
    has_provider_product = bool(match.get("sku") or match.get("product_id") or match.get("url"))

    return {
        "proveedor": provider.upper(),
        "proveedor_key": provider_key(provider),
        "codigo_buena_vida": str(item.get("codigo_buena_vida", "") or ""),
        "producto_buena_vida": item.get("producto_buena_vida", ""),
        "proveedor_operativo": item.get("proveedor_operativo", ""),
        "proveedor_operativo_2": item.get("proveedor_operativo_2", ""),
        "sku_proveedor": match.get("sku", ""),
        "product_id_proveedor": match.get("product_id", ""),
        "producto_proveedor": match.get("nombre", ""),
        "url_proveedor": match.get("url", ""),
        "precio_referencia": match.get("precio", ""),
        "busqueda_usable": item.get("busqueda_usable", ""),
        "estado": estado,
        "confianza": item.get("confianza", 0),
        "requiere_revision": estado != "sugerido_alto",
        "usable_directo": estado != "pendiente" and has_provider_product,
        "origen": "matching_automatico",
        "actualizado_en": now,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Consolida equivalencias por proveedor.")
    parser.add_argument("--proveedor", required=True)
    parser.add_argument("--sugeridas", type=Path, required=True)
    parser.add_argument("--output", "-o", type=Path, required=True)
    args = parser.parse_args()

    # El archivo vivo solo se escribe por matcher_store (candado, backup, journal). Este script
    # usa otra clave de registro y escribia sin backup: contra el vivo, se niega.
    vivo = (Path(__file__).resolve().parents[1] / "datos" / "equivalencias_proveedores.json").resolve()
    if args.output.resolve() == vivo:
        print("No se escribe el archivo vivo de equivalencias desde este script. Usar otro --output.")
        return 2

    provider = args.proveedor.upper()
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    suggested = json.loads(args.sugeridas.read_text(encoding="utf-8"))
    output = load_existing(args.output)

    existing_by_key = {
        equivalence_key(record.get("proveedor", ""), record.get("codigo_buena_vida", ""), record.get("producto_buena_vida", "")): record
        for record in output.get("equivalencias", [])
    }

    for item in suggested.get("equivalencias", []):
        record = record_from_suggestion(provider, item, now)
        key = equivalence_key(provider, record["codigo_buena_vida"], record["producto_buena_vida"])
        existing = existing_by_key.get(key)
        if existing and is_confirmed(existing):
            continue
        existing_by_key[key] = record

    records = sorted(
        existing_by_key.values(),
        key=lambda record: (
            provider_key(record.get("proveedor", "")),
            normalize(record.get("producto_buena_vida", "")),
        ),
    )

    output["schema_version"] = "equivalencias_proveedor.v1"
    output["actualizado_en"] = now
    output["equivalencias"] = records
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(output, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    provider_records = [record for record in records if provider_key(record.get("proveedor", "")) == provider_key(provider)]
    usable = [record for record in provider_records if record.get("usable_directo")]
    confirmed = [record for record in provider_records if is_confirmed(record)]
    pending = [record for record in provider_records if record.get("estado") == "pendiente"]

    print(f"Proveedor: {provider}")
    print(f"Equivalencias totales proveedor: {len(provider_records)}")
    print(f"Usables directo: {len(usable)}")
    print(f"Confirmadas/manuales preservadas: {len(confirmed)}")
    print(f"Pendientes para aprender: {len(pending)}")
    print(f"Salida: {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
