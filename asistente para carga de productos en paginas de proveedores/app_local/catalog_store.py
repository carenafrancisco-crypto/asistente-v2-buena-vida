from __future__ import annotations

import json
from pathlib import Path

from provider_registry import provider_slug


def catalog_path_for_provider(root: Path, provider_id: str) -> Path:
    provider_key_slug = provider_slug(provider_id) or "proveedor"
    return root / "datos" / f"catalogo_{provider_key_slug}_aprendido.json"


def load_catalog_payload(root: Path, provider_id: str = "pepino") -> dict:
    provider_name = str(provider_id or "pepino").strip().upper()
    catalog_path = catalog_path_for_provider(root, provider_id)
    if catalog_path.exists():
        try:
            payload = json.loads(catalog_path.read_text(encoding="utf-8"))
            if isinstance(payload, dict):
                payload.setdefault("ok", True)
                payload.setdefault("proveedor", provider_name)
                payload.setdefault("productos", [])
                payload["cantidad"] = len(payload.get("productos", []))
                return payload
        except json.JSONDecodeError:
            pass
    return {"ok": True, "proveedor": provider_name, "cantidad": 0, "productos": []}


def catalog_product_key(product: dict) -> str:
    for field in ("product_id", "sku", "url", "nombre"):
        value = str(product.get(field, "")).strip()
        if value:
            return f"{field}:{value}"
    return ""
