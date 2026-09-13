"""Guardar el POR QUE, no solo la respuesta (ROADMAP 17.5).

Hoy se guarda el hecho (producto BV -> producto proveedor) pero no el razonamiento.
Criterio textual de Tati: "es comun que el proveedor de la nada cambie la
presentacion. Si el producto es de un kilo y el proveedor ya no vende de un kilo y
ahora vende de 3 kilos, compramos ese." compute_size_factor convierte ese criterio
en un numero (tamano_elegido / tamano_nombre_bv) que sirve de precedente few-shot en
suggest_with_ai, calculado al vuelo para que funcione desde el primer dia: ningun
record de datos/equivalencias_proveedores.json tiene 'criterio_decision' guardado
todavia (0 de 1231).

Corre contra tmp_path, NUNCA contra datos/ real.
"""
import json
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app_local"))

import server as s  # noqa: E402
from matcher_store import upsert_equivalence_record  # noqa: E402


class TestComputeSizeFactor(unittest.TestCase):
    def test_proveedor_vende_de_a_3kg(self):
        """El ejemplo textual de Tati: BV de 1kg, proveedor ahora vende de 3kg."""
        factor = s.compute_size_factor("PRODUCTO X 1KG", {"value": 3.0, "family": "peso"})
        self.assertEqual(factor, 3.0)

    def test_mismo_tamano_da_factor_1(self):
        factor = s.compute_size_factor("PRODUCTO X 1KG", {"value": 1.0, "family": "peso"})
        self.assertEqual(factor, 1.0)

    def test_familias_distintas_no_calcula(self):
        """No tiene sentido comparar kg pedidos contra unidades sueltas del proveedor."""
        factor = s.compute_size_factor("PRODUCTO X 1KG", {"value": 5.0, "family": "unidad"})
        self.assertIsNone(factor)

    def test_sin_tamano_en_el_nombre_bv_no_calcula(self):
        self.assertIsNone(s.compute_size_factor("PRODUCTO SIN TAMANO", {"value": 3.0, "family": "peso"}))


class TestBuildCriterioDecision(unittest.TestCase):
    def test_guarda_factor_y_presentacion(self):
        criterio = s.build_criterio_decision(
            "HONGOS SECOS DE PINO BOLETUS PERU X 1KG",
            {"nombre": "HONGOS SECOS BOLETUS X 15KG", "package_size": {"value": 15.0, "family": "peso"}},
        )
        self.assertEqual(criterio["factor_vs_nombre_bv"], 15.0)
        self.assertTrue(criterio["aceptado"])

    def test_sin_factor_calculable_devuelve_none(self):
        self.assertIsNone(s.build_criterio_decision("PRODUCTO SIN TAMANO", {"nombre": "OTRO SIN TAMANO"}))


class TestFindReasoningExamples(unittest.TestCase):
    def test_mezcla_aceptado_y_rechazado(self):
        equivalencias = [
            {
                "estado": "confirmado",
                "proveedor": "PEPINO",
                "producto_buena_vida": "NUECES CUARTOS EXTRA LIGHT X 1KG",
                "producto_proveedor": "NUECES CUARTILLOS X 10KG",
                "package_size": {"value": 10.0, "family": "peso"},
            },
        ]
        rechazos = [
            {
                "producto_buena_vida": "NUECES MARIPOSA X 1KG",
                "candidato_rechazado": {"nombre": "CAJA NUECES X 10 U"},
            },
        ]
        examples = s.find_reasoning_examples("NUECES PECAN X 1KG", "pepino", equivalencias, rechazos)
        decisiones = {ex["decision"] for ex in examples}
        self.assertIn("aceptado", decisiones)
        self.assertIn("rechazado", decisiones)

    def test_filtra_por_proveedor(self):
        equivalencias = [
            {
                "estado": "confirmado",
                "proveedor": "ZUCCHI",
                "producto_buena_vida": "NUECES CUARTOS EXTRA LIGHT X 1KG",
                "producto_proveedor": "NUECES CUARTILLOS X 10KG",
                "package_size": {"value": 10.0, "family": "peso"},
            },
        ]
        examples = s.find_reasoning_examples("NUECES PECAN X 1KG", "pepino", equivalencias, [])
        self.assertEqual(examples, [])

    def test_sin_overlap_de_tokens_no_trae_nada(self):
        equivalencias = [
            {
                "estado": "confirmado",
                "proveedor": "PEPINO",
                "producto_buena_vida": "ACEITE DE OLIVA X 1L",
                "producto_proveedor": "ACEITE DE OLIVA X 5L",
                "package_size": {"value": 5.0, "family": "volumen"},
            },
        ]
        examples = s.find_reasoning_examples("GALLETITAS DE ARROZ", "pepino", equivalencias, [])
        self.assertEqual(examples, [])

    def test_funciona_sin_criterio_decision_guardado(self):
        """El punto central: no depende de que exista 'criterio_decision' en el
        record (hoy ninguno lo tiene), lo calcula al vuelo con package_size."""
        equivalencias = [
            {
                "estado": "confirmado",
                "proveedor": "PEPINO",
                "producto_buena_vida": "HONGOS SECOS DE PINO BOLETUS PERU X 1KG",
                "producto_proveedor": "HONGOS SECOS BOLETUS X 15KG",
                "package_size": {"value": 15.0, "family": "peso"},
            },
        ]
        examples = s.find_reasoning_examples("HONGOS SECOS SHITAKE X 1KG", "pepino", equivalencias, [])
        self.assertEqual(len(examples), 1)
        self.assertEqual(examples[0]["factor_vs_nombre_bv"], 15.0)


class TestUpsertEquivalenceRecordPasaCriterio(unittest.TestCase):
    """matcher_store.upsert_equivalence_record es el escritor que usa
    assign_manual_equivalence (server.py). Tiene que transportar criterio_decision
    si el payload lo trae, sin romper el contrato para quien no lo manda."""

    def test_pasa_criterio_decision_cuando_viene_en_el_payload(self):
        payload = {
            "proveedor": "PEPINO",
            "producto_buena_vida": "HONGOS SECOS DE PINO BOLETUS PERU X 1KG",
            "codigo_buena_vida": "123",
            "producto_proveedor": "HONGOS SECOS BOLETUS X 15KG",
            "sku_proveedor": "999",
            "estado": "confirmado",
            "criterio_decision": {"factor_vs_nombre_bv": 15.0, "aceptado": True},
        }
        with TemporaryDirectory() as tmp:
            record = upsert_equivalence_record(Path(tmp), payload)
        self.assertEqual(record["criterio_decision"]["factor_vs_nombre_bv"], 15.0)

    def test_sin_criterio_decision_no_agrega_la_clave(self):
        payload = {
            "proveedor": "PEPINO",
            "producto_buena_vida": "PRODUCTO SIN CRITERIO",
            "codigo_buena_vida": "1",
            "producto_proveedor": "PRODUCTO PROVEEDOR",
            "sku_proveedor": "1",
            "estado": "confirmado",
        }
        with TemporaryDirectory() as tmp:
            record = upsert_equivalence_record(Path(tmp), payload)
        self.assertNotIn("criterio_decision", record)


class TestConfirmBatchDecisionsGuardaCriterio(unittest.TestCase):
    """Integracion: cuando Tati aprueba una propuesta del batch (escalon 2), la
    equivalencia confirmada tiene que quedar con criterio_decision si el pack
    elegido tiene un tamano distinto al que promete el nombre BV."""

    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / "datos").mkdir(parents=True, exist_ok=True)
        self._orig = {
            "ROOT": s.ROOT,
            "EQUIVALENCES_DB_PATH": s.EQUIVALENCES_DB_PATH,
            "REJECTED_MATCHES_DIR": s.REJECTED_MATCHES_DIR,
            "SOMBRA_MATCHEO_DIR": s.SOMBRA_MATCHEO_DIR,
        }
        s.ROOT = self.root
        s.EQUIVALENCES_DB_PATH = self.root / "datos" / "equivalencias_proveedores.json"
        s.REJECTED_MATCHES_DIR = self.root / "datos"
        s.SOMBRA_MATCHEO_DIR = self.root / "datos"

    def tearDown(self):
        for key, value in self._orig.items():
            setattr(s, key, value)
        self.tmp.cleanup()

    def test_ok_persiste_criterio_decision(self):
        entry = {
            "item": {"producto": "HONGOS SECOS DE PINO BOLETUS PERU X 1KG", "codigo": "123", "cantidad": "1"},
            "propuesta": {
                "sku": "999", "product_id": "999", "nombre": "HONGOS SECOS BOLETUS X 15KG", "confianza": 0.9,
            },
            "candidatos_locales_top5": [
                {"sku": "999", "product_id": "999", "nombre": "HONGOS SECOS BOLETUS X 15KG",
                 "package_size": {"value": 15.0, "family": "peso"}, "precio": "401490", "url": ""},
            ],
        }
        result = s.confirm_batch_decisions("pepino", [{"idx": 0, "accion": "ok", "sombra_entry": entry}])
        self.assertEqual(result["aprobadas"], 1)

        db = json.loads(s.EQUIVALENCES_DB_PATH.read_text(encoding="utf-8"))
        record = db["equivalencias"][0]
        self.assertEqual(record["criterio_decision"]["factor_vs_nombre_bv"], 15.0)


if __name__ == "__main__":
    unittest.main()
