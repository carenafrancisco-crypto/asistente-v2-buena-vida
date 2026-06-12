from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path


APP_LOCAL_DIR = Path(__file__).resolve().parents[1] / "app_local"
if str(APP_LOCAL_DIR) not in sys.path:
    sys.path.insert(0, str(APP_LOCAL_DIR))

from matcher_store import (  # noqa: E402
    build_matcher_state,
    load_equivalences_db,
    mass_match_supported_providers,
    matcher_summary_for_order,
    save_confirmed_equivalence,
)


class MatcherStoreTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.root = Path(self.temp_dir.name)
        (self.root / "datos").mkdir(parents=True, exist_ok=True)
        self.providers_config = {
            "proveedores": [
                {
                    "id": "pepino",
                    "nombre": "PEPINO",
                    "channel": "web",
                    "modalidad": "web",
                    "engine": "odoo",
                    "estado": "activo",
                },
                {
                    "id": "zucchi",
                    "nombre": "ZUCCHI",
                    "channel": "web",
                    "modalidad": "web",
                    "engine": "woocommerce",
                    "estado": "activo",
                },
            ]
        }

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def write_json(self, relative_path: str, payload: dict) -> None:
        path = self.root / relative_path
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    def test_confirmed_equivalence_updates_comparison_memory(self) -> None:
        self.write_json(
            "datos/catalogo_pepino_aprendido.json",
            {"productos": [{"nombre": "Harina de Centeno x 2 kilos"}]},
        )
        self.write_json(
            "datos/catalogo_zucchi_aprendido.json",
            {"productos": [{"nombre": "Harina de Centeno x 2 kilos"}]},
        )

        save_confirmed_equivalence(
            self.root,
            {
                "proveedor": "PEPINO",
                "codigo_buena_vida": "100",
                "producto_buena_vida": "HARINA DE CENTENO",
                "producto_proveedor": "Harina de Centeno x 2 kilos",
                "url_proveedor": "https://pepino.test/centeno",
                "precio_referencia": 12000,
            },
        )
        save_confirmed_equivalence(
            self.root,
            {
                "proveedor": "ZUCCHI",
                "codigo_buena_vida": "100",
                "producto_buena_vida": "HARINA DE CENTENO",
                "producto_proveedor": "Harina de Centeno x 2 kilos",
                "url_proveedor": "https://zucchi.test/centeno",
                "precio_referencia": 10000,
            },
        )

        state = build_matcher_state(self.root, self.providers_config)
        self.assertEqual(state["productos_comparables"], 1)
        comparison = state["comparaciones"][0]
        self.assertEqual(comparison["mejor_opcion"]["proveedor"], "ZUCCHI")
        self.assertEqual(comparison["cantidad_opciones"], 2)

    def test_mass_matching_generates_suggestions_for_supported_provider(self) -> None:
        self.write_json(
            "datos/catalogo_buena_vida.json",
            {
                "productos": [
                    {
                        "codigo": "100",
                        "producto": "HARINA DE CENTENO",
                    }
                ]
            },
        )
        self.write_json(
            "datos/catalogo_pepino_aprendido.json",
            {
                "productos": [
                    {
                        "sku": "HC001",
                        "product_id": "10",
                        "nombre": "Harina de Centeno x 2 kilos",
                        "precio": 12000,
                        "url": "https://pepino.test/centeno",
                    }
                ]
            },
        )
        self.write_json("datos/catalogo_zucchi_aprendido.json", {"productos": []})

        report = mass_match_supported_providers(self.root, self.providers_config)
        self.assertEqual(report["productos_buena_vida"], 1)
        db = load_equivalences_db(self.root)
        self.assertEqual(len(db["equivalencias"]), 1)
        self.assertIn(db["equivalencias"][0]["estado"], {"sugerido_alto", "sugerido_medio"})

    def test_matcher_summary_for_order_filters_active_items(self) -> None:
        self.write_json(
            "datos/catalogo_pepino_aprendido.json",
            {"productos": [{"nombre": "Harina de Centeno x 2 kilos"}]},
        )
        self.write_json(
            "datos/catalogo_zucchi_aprendido.json",
            {"productos": [{"nombre": "Harina de Centeno x 2 kilos"}]},
        )
        save_confirmed_equivalence(
            self.root,
            {
                "proveedor": "PEPINO",
                "codigo_buena_vida": "100",
                "producto_buena_vida": "HARINA DE CENTENO",
                "producto_proveedor": "Harina de Centeno x 2 kilos",
                "url_proveedor": "https://pepino.test/centeno",
                "precio_referencia": 12000,
            },
        )
        save_confirmed_equivalence(
            self.root,
            {
                "proveedor": "ZUCCHI",
                "codigo_buena_vida": "100",
                "producto_buena_vida": "HARINA DE CENTENO",
                "producto_proveedor": "Harina de Centeno x 2 kilos",
                "url_proveedor": "https://zucchi.test/centeno",
                "precio_referencia": 10000,
            },
        )

        state = build_matcher_state(self.root, self.providers_config)
        summary = matcher_summary_for_order(
            state,
            [
                {
                    "sku_interno": "100",
                    "producto_interno": "HARINA DE CENTENO",
                }
            ],
        )
        self.assertEqual(summary["productos_comparables"], 1)
        self.assertEqual(summary["comparaciones"][0]["codigo_buena_vida"], "100")


if __name__ == "__main__":
    unittest.main()
