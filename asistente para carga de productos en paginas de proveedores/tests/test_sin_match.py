"""Una equivalencia confirmada no puede apuntar a "sin_match".

Cuando la IA contesta nombre="sin_match" quiere decir que NO encontro el producto. Ese valor
se estaba guardando como si fuera un producto real: quedaban equivalencias con
estado="confirmado" y sku_proveedor="sin_match", que decian estar resueltas y apuntaban a la
nada.

Se detecto el 2026-09-13 al cargar el carrito de Almacen del Celiaco: el POST salia con
cod=sin_match. Habia 10 registros asi.
"""
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app_local"))

from matcher_store import upsert_equivalence_record  # noqa: E402


def _payload(**extra):
    p = {
        "proveedor": "ALMACEN DEL CELIACO",
        "producto_buena_vida": "DIMAX GALLETITAS QUESITAS",
        "codigo_buena_vida": "",
        "producto_proveedor": "GALLETITAS QUESITAS X 100g DIMAX",
        "sku_proveedor": "02533",
        "estado": "confirmado",
        "confianza": 1.0,
    }
    p.update(extra)
    return p


class TestSinMatch(unittest.TestCase):
    def test_rechaza_producto_sin_match(self):
        with TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):
                upsert_equivalence_record(Path(tmp), _payload(producto_proveedor="sin_match"))

    def test_rechaza_sku_sin_match(self):
        """Este es el caso real: el nombre estaba bien pero el sku era sin_match."""
        with TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):
                upsert_equivalence_record(Path(tmp), _payload(sku_proveedor="sin_match"))

    def test_rechaza_variantes(self):
        for valor in ["SIN_MATCH", "sin match", "ninguno", "none", "null", "-"]:
            with self.subTest(valor=valor):
                with TemporaryDirectory() as tmp:
                    with self.assertRaises(ValueError):
                        upsert_equivalence_record(Path(tmp), _payload(sku_proveedor=valor))

    def test_acepta_una_equivalencia_normal(self):
        """El fix no puede romper lo que andaba."""
        with TemporaryDirectory() as tmp:
            r = upsert_equivalence_record(Path(tmp), _payload())
        self.assertEqual(r["estado"], "confirmado")
        self.assertEqual(r["sku_proveedor"], "02533")

    def test_acepta_sku_vacio_si_hay_producto(self):
        """Muchos proveedores Odoo no tienen SKU: eso es valido, no es sin_match."""
        with TemporaryDirectory() as tmp:
            r = upsert_equivalence_record(Path(tmp), _payload(sku_proveedor="", product_id_proveedor=""))
        self.assertEqual(r["estado"], "confirmado")
        self.assertEqual(r["producto_proveedor"], "GALLETITAS QUESITAS X 100g DIMAX")

    def test_pendiente_no_se_valida(self):
        """Solo se valida al confirmar. Una sugerencia sin resolver puede quedar como este."""
        with TemporaryDirectory() as tmp:
            r = upsert_equivalence_record(
                Path(tmp), _payload(estado="pendiente", producto_proveedor="", sku_proveedor="")
            )
        self.assertEqual(r["estado"], "pendiente")


if __name__ == "__main__":
    unittest.main()
