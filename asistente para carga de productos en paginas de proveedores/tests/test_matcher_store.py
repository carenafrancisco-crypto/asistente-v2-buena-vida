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
    equivalence_record_fingerprint,
    find_equivalence_record,
    load_equivalences_db,
    mass_match_supported_providers,
    matcher_summary_for_order,
    save_confirmed_equivalence,
    undo_confirmed_equivalence,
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

    def test_undo_new_equivalence_removes_only_saved_record(self) -> None:
        payload = {
            "proveedor": "ALMACEN DEL CELIACO",
            "producto_buena_vida": "MARINERITAS",
            "sku_proveedor": "03327",
            "product_id_proveedor": "03327",
            "producto_proveedor": "MARINERITAS PRAAT",
            "url_proveedor": "https://tienda.almacendelceliaco.com.ar/articulo.php?codigo=03327",
            "busqueda_usable": "03327",
            "metodo_busqueda": "codigo",
        }
        previous = find_equivalence_record(self.root, payload)
        saved = save_confirmed_equivalence(self.root, payload)
        result = undo_confirmed_equivalence(
            self.root,
            {
                "proveedor": saved["proveedor"],
                "codigo_buena_vida": saved["codigo_buena_vida"],
                "producto_buena_vida": saved["producto_buena_vida"],
                "saved_actualizado_en": saved["actualizado_en"],
                "saved_fingerprint": equivalence_record_fingerprint(saved),
                "saved_product_id": saved["product_id_proveedor"],
                "saved_url": saved["url_proveedor"],
                "previous_record": previous,
            },
        )
        self.assertTrue(result["eliminada"])
        self.assertIsNone(find_equivalence_record(self.root, payload))
        backup_dir = self.root / "datos" / "backups" / "equivalencias_proveedores"
        self.assertTrue(list(backup_dir.glob("equivalencias_*.json")))

    def test_undo_replacement_restores_previous_and_rejects_stale_token(self) -> None:
        base = {
            "proveedor": "ALMACEN DEL CELIACO",
            "producto_buena_vida": "MARINERITAS",
            "sku_proveedor": "100",
            "product_id_proveedor": "100",
            "producto_proveedor": "MARINERITAS ANTERIORES",
            "url_proveedor": "https://tienda.almacendelceliaco.com.ar/articulo.php?codigo=100",
        }
        original = save_confirmed_equivalence(self.root, base)
        replacement_payload = {
            **base,
            "sku_proveedor": "200",
            "product_id_proveedor": "200",
            "producto_proveedor": "MARINERITAS CORRECTAS",
            "url_proveedor": "https://tienda.almacendelceliaco.com.ar/articulo.php?codigo=200",
        }
        previous = find_equivalence_record(self.root, replacement_payload)
        saved = save_confirmed_equivalence(self.root, replacement_payload)
        token = {
            "proveedor": saved["proveedor"],
            "codigo_buena_vida": saved["codigo_buena_vida"],
            "producto_buena_vida": saved["producto_buena_vida"],
            "saved_actualizado_en": saved["actualizado_en"],
            "saved_fingerprint": equivalence_record_fingerprint(saved),
            "saved_product_id": saved["product_id_proveedor"],
            "saved_url": saved["url_proveedor"],
            "previous_record": previous,
        }
        changed = {**replacement_payload, "producto_proveedor": "CAMBIO POSTERIOR"}
        save_confirmed_equivalence(self.root, changed)
        with self.assertRaisesRegex(ValueError, "cambio despues"):
            undo_confirmed_equivalence(self.root, token)

        current = find_equivalence_record(self.root, changed)
        current_token = {
            **token,
            "saved_actualizado_en": current["actualizado_en"],
            "saved_fingerprint": equivalence_record_fingerprint(current),
            "saved_product_id": current["product_id_proveedor"],
            "saved_url": current["url_proveedor"],
            "previous_record": original,
        }
        undo_confirmed_equivalence(self.root, current_token)
        restored = find_equivalence_record(self.root, base)
        self.assertEqual(restored["producto_proveedor"], "MARINERITAS ANTERIORES")


if __name__ == "__main__":
    unittest.main()
