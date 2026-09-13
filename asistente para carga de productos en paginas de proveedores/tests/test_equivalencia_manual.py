"""La equivalencia que Tati asigna a mano tiene que quedar protegida.

Si queda con un estado que el resto del sistema no reconoce, el proximo batch la pisa
(matcher_store.py:657 y :1164 solo respetan estado == "confirmado").

Corre contra tmp_path, NUNCA contra datos/ real.
"""
import json
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app_local"))

from matcher_store import (  # noqa: E402
    save_suggested_equivalence,
    upsert_equivalence_record,
)


def _payload_manual(**extra):
    payload = {
        "proveedor": "ALMACEN DEL CELIACO",
        "producto_buena_vida": "DELICEL PREMEZCLA PARA PAN 500G",
        "codigo_buena_vida": "439",
        "producto_proveedor": "POLVO PAN X 500 G DELICEL MIX",
        "sku_proveedor": "11515",
        "product_id_proveedor": "11515",
        "url_proveedor": "/index.php?cod=11515",
        "estado": "confirmado",
        "confianza": 1.0,
        "origen": "manual_tati",
        "busqueda_usable": "11515",
    }
    payload.update(extra)
    return payload


class TestEquivalenciaManual(unittest.TestCase):
    def test_queda_confirmada_y_usable(self):
        with TemporaryDirectory() as tmp:
            record = upsert_equivalence_record(Path(tmp), _payload_manual())

        self.assertEqual(record["estado"], "confirmado")
        self.assertFalse(record["requiere_revision"])
        self.assertTrue(record["usable_directo"])
        self.assertEqual(record["confianza"], 1)

    def test_conserva_el_origen_manual(self):
        """Lo que asigna Tati tiene que quedar distinguible de lo automatico."""
        with TemporaryDirectory() as tmp:
            record = upsert_equivalence_record(Path(tmp), _payload_manual())
        self.assertEqual(record["origen"], "manual_tati")

    def test_el_batch_no_la_pisa(self):
        """Este es el test que importa: una sugerencia automatica posterior no debe tocarla."""
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            upsert_equivalence_record(root, _payload_manual())

            save_suggested_equivalence(
                root,
                "almacen_del_celiaco",
                {
                    "sku_interno": "439",
                    "producto_interno": "DELICEL PREMEZCLA PARA PAN 500G",
                    "cantidad": "1",
                },
                {
                    "sku": "99999",
                    "product_id": "99999",
                    "nombre": "PREMEZCLA PARA PAN INTEGRAL X 500g DELICEL",
                    "confianza": 0.87,
                    "estado": "sugerido_alto",
                },
            )

            db = json.loads((root / "datos" / "equivalencias_proveedores.json").read_text("utf-8"))

        vivos = [
            r for r in db["equivalencias"]
            if r.get("producto_buena_vida") == "DELICEL PREMEZCLA PARA PAN 500G"
        ]
        self.assertEqual(len(vivos), 1)
        self.assertEqual(vivos[0]["sku_proveedor"], "11515")
        self.assertEqual(vivos[0]["origen"], "manual_tati")

    def test_estado_invalido_no_protege(self):
        """Prueba de por que el bug era un bug: el estado viejo dejaba el record desprotegido."""
        with TemporaryDirectory() as tmp:
            record = upsert_equivalence_record(
                Path(tmp), _payload_manual(estado="equivalencia_confirmada")
            )
        self.assertNotEqual(record["estado"], "confirmado")
        self.assertTrue(record["requiere_revision"])
        self.assertFalse(record["usable_directo"])


if __name__ == "__main__":
    unittest.main()
