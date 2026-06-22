from __future__ import annotations

import sys
import unittest
from pathlib import Path


APP_LOCAL_DIR = Path(__file__).resolve().parents[1] / "app_local"
if str(APP_LOCAL_DIR) not in sys.path:
    sys.path.insert(0, str(APP_LOCAL_DIR))

from catalog_store import merge_catalog_with_freshness  # noqa: E402


class CatalogLifecycleTests(unittest.TestCase):
    def test_incoming_products_get_visto_and_not_fuera(self) -> None:
        incoming = [{"product_id": "11571", "nombre": "PAN 385G"}]
        merged = merge_catalog_with_freshness([], incoming, now_iso="2026-06-21T15:00:00+00:00")
        self.assertEqual(len(merged), 1)
        product = merged[0]
        self.assertFalse(product["probable_fuera_de_catalogo"])
        self.assertEqual(product["ultima_vez_visto"], "2026-06-21T15:00:00+00:00")
        self.assertNotIn("reaparecido_pendiente_revision", product)

    def test_missing_product_marked_fuera_de_catalogo(self) -> None:
        current = [
            {"product_id": "11571", "nombre": "PAN 385G", "ultima_vez_visto": "2026-05-01T10:00:00+00:00"},
            {"product_id": "01015", "nombre": "PIZZA 500G", "ultima_vez_visto": "2026-05-01T10:00:00+00:00"},
        ]
        incoming = [{"product_id": "01015", "nombre": "PIZZA 500G"}]
        merged = merge_catalog_with_freshness(current, incoming, now_iso="2026-06-21T15:00:00+00:00")
        by_id = {p["product_id"]: p for p in merged}
        self.assertTrue(by_id["11571"]["probable_fuera_de_catalogo"])
        self.assertEqual(by_id["11571"]["ultima_vez_visto"], "2026-05-01T10:00:00+00:00")
        self.assertFalse(by_id["01015"]["probable_fuera_de_catalogo"])
        self.assertEqual(by_id["01015"]["ultima_vez_visto"], "2026-06-21T15:00:00+00:00")

    def test_reappearing_product_flags_for_ia_review(self) -> None:
        current = [
            {
                "product_id": "11571",
                "nombre": "PAN 385G",
                "probable_fuera_de_catalogo": True,
                "ultima_vez_visto": "2026-05-01T10:00:00+00:00",
            }
        ]
        incoming = [{"product_id": "11571", "nombre": "PAN 385G"}]
        merged = merge_catalog_with_freshness(current, incoming, now_iso="2026-06-21T15:00:00+00:00")
        self.assertEqual(len(merged), 1)
        product = merged[0]
        self.assertFalse(product["probable_fuera_de_catalogo"])
        self.assertEqual(product["ultima_vez_visto"], "2026-06-21T15:00:00+00:00")
        self.assertTrue(product["reaparecido_pendiente_revision"])
        self.assertEqual(product["reaparecido_en"], "2026-06-21T15:00:00+00:00")


if __name__ == "__main__":
    unittest.main()
