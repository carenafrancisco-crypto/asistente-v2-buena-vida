from __future__ import annotations

import json
from datetime import datetime, timezone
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


MIN_INCOMING_RATIO = 0.6


def scrape_looks_truncated(
    current_products: list,
    incoming_products: list,
    min_ratio: float = MIN_INCOMING_RATIO,
) -> dict | None:
    """Detecta un scrape que trajo mucho menos de lo que el catalogo ya tenia.

    Caso real: el catalogo de QTV quedo en 233 productos sin una sola entrada "Alkimyk",
    pese a tener 18 equivalencias confirmadas apuntando ahi. Un scrape parcial piso el
    catalogo bueno y nadie se entero.

    Sin esta guarda, `merge_catalog_with_freshness` marca todo lo que falta como
    `probable_fuera_de_catalogo`, o sea amplifica el scrape roto en vez de frenarlo.

    Devuelve None si el incoming es aceptable, o un dict con el motivo si es sospechoso.
    """
    current_count = sum(1 for p in current_products if isinstance(p, dict))
    incoming_count = sum(1 for p in incoming_products if isinstance(p, dict))
    if current_count == 0:
        return None
    if incoming_count >= current_count * min_ratio:
        return None
    return {
        "actuales": current_count,
        "entrantes": incoming_count,
        "ratio": round(incoming_count / current_count, 3),
        "minimo_esperado": int(current_count * min_ratio),
        "motivo": (
            f"El scrape trajo {incoming_count} productos y el catalogo guardado tiene "
            f"{current_count}. Es menos del {int(min_ratio * 100)}% de lo que habia. "
            "No se piso el catalogo. Si el proveedor realmente achico el catalogo, "
            "volve a guardar con forzar=true."
        ),
    }


def merge_catalog_with_freshness(current_products: list, incoming_products: list, now_iso: str | None = None) -> list:
    """Merge catalog products tracking freshness.

    - Products in incoming: marked visto=now_iso, probable_fuera=False.
    - Products in current but not in incoming: keep but mark probable_fuera=True.
    - Products that were probable_fuera=True and reappear in incoming:
      clear flag + set reaparecido_pendiente_revision=True so IA re-evaluates equivalence.
    """
    if now_iso is None:
        now_iso = datetime.now(timezone.utc).isoformat(timespec="seconds")

    products_by_key: dict[str, dict] = {}
    for product in current_products:
        if isinstance(product, dict):
            key = catalog_product_key(product)
            if key:
                products_by_key[key] = dict(product)

    incoming_keys: set[str] = set()
    for product in incoming_products:
        if not isinstance(product, dict):
            continue
        key = catalog_product_key(product)
        if not key:
            continue
        incoming_keys.add(key)
        previous = products_by_key.get(key, {})
        was_fuera = bool(previous.get("probable_fuera_de_catalogo"))
        merged = {**previous, **product}
        merged["ultima_vez_visto"] = now_iso
        merged["probable_fuera_de_catalogo"] = False
        if was_fuera:
            merged["reaparecido_pendiente_revision"] = True
            merged["reaparecido_en"] = now_iso
        products_by_key[key] = merged

    for key, product in list(products_by_key.items()):
        if key not in incoming_keys:
            product["probable_fuera_de_catalogo"] = True
            product.setdefault("ultima_vez_visto", "")

    return sorted(products_by_key.values(), key=lambda item: str(item.get("nombre", "")).lower())
