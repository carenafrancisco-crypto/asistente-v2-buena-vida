"""Los tres criterios que Tati contesto el 2026-09-14 y que cambian el codigo.

Cada uno sale de una respuesta suya en PREGUNTAS PARA TATI.txt, guardada con la cita
textual en piloto-pedido/memoria/criterios.json.

C-004 redondeo      "redondea siempre hacia el peso que este mas cercano"
C-011 tope de gasto "si un pedido sale arriba de 1 millon es un exceso"
C-005 sufijo R      la R suelta de "CACAO AMARGO ALCALINO R" es basura del sistema
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app_local"))

from matcher_store import normalize_product_key  # noqa: E402
from server import (  # noqa: E402
    _compute_units_from_pack,
    gasto_excesivo,
    purchase_plan_for_candidate,
)


def pedido(valor, unidad):
    return {"value": valor, "unit": unidad}


def pack(valor, familia="peso"):
    return {"value": valor, "family": familia}


class TestRedondeoAlMasCercano(unittest.TestCase):
    """C-004. Antes se redondeaba SIEMPRE para arriba y se compraba de mas."""

    def test_los_dos_casos_reales_del_14_09(self):
        # 35 kg de avena en bolsas de 30: ceil daba 2 bolsas = 60 kg. Va 1.
        self.assertEqual(_compute_units_from_pack(pedido(35, "kg"), pack(30), None)["units"], 1)
        # 6,5 kg de quinoa pop en packs de 3: ceil daba 3 packs = 9 kg. Van 2.
        self.assertEqual(_compute_units_from_pack(pedido(6.5, "kg"), pack(3), None)["units"], 2)

    def test_redondea_para_arriba_cuando_es_lo_mas_cercano(self):
        # 2,5 kg en bolsas de 1 kg: 3 esta a 0,5 y 2 tambien. Se compra de mas, no de menos.
        self.assertEqual(_compute_units_from_pack(pedido(2.5, "kg"), pack(1), None)["units"], 3)
        # 5,5 kg en bolsas de 1 kg -> 6
        self.assertEqual(_compute_units_from_pack(pedido(5.5, "kg"), pack(1), None)["units"], 6)

    def test_redondea_para_abajo_cuando_es_lo_mas_cercano(self):
        # 5,2 kg en bolsas de 1 kg -> 5, no 6
        self.assertEqual(_compute_units_from_pack(pedido(5.2, "kg"), pack(1), None)["units"], 5)

    def test_exacto_no_se_mueve(self):
        self.assertEqual(_compute_units_from_pack(pedido(10, "kg"), pack(1), None)["units"], 10)
        self.assertEqual(_compute_units_from_pack(pedido(3, "kg"), pack(3), None)["units"], 1)

    def test_nunca_cero(self):
        """Pedir 1 kg cuando la bolsa es de 25 kg tiene que dar 1 bolsa, no ninguna."""
        self.assertEqual(_compute_units_from_pack(pedido(1, "kg"), pack(25), None)["units"], 1)
        self.assertEqual(_compute_units_from_pack(pedido(0.2, "kg"), pack(1), None)["units"], 1)

    def test_el_plan_de_compra_usa_el_mismo_redondeo(self):
        """Las dos cuentas tienen que dar lo mismo o el informe miente."""
        plan = purchase_plan_for_candidate(
            {"value": 35, "unit": "kg"},
            {"nombre": "Avena instantanea x 30kg - Cundis", "precio": "1000"},
        )
        self.assertEqual(plan["unidades_a_comprar"], 1)


class TestTopeDeGasto(unittest.TestCase):
    """C-011. Tati: arriba de 1 millon hay que revisar. Francisco lo subio a 2 millones el 2026-11-09."""

    def test_avisa_arriba_de_dos_millones(self):
        aviso = gasto_excesivo(2_200_000)
        self.assertIsNotNone(aviso)
        self.assertEqual(aviso["total"], 2_200_000)

    def test_no_avisa_abajo_de_dos_millones(self):
        self.assertIsNone(gasto_excesivo(1_999_999))
        self.assertIsNone(gasto_excesivo(0))

    def test_el_caso_que_conto_tati(self):
        """Faltaban 7 cubanitos y se cargaron 7 cajas de 10. Eso tiene que saltar."""
        self.assertIsNotNone(gasto_excesivo(2_000_001))

    def test_sin_total_no_inventa(self):
        self.assertIsNone(gasto_excesivo(None))


class TestSufijoR(unittest.TestCase):
    """C-005. La R suelta queda cuando el sistema le borra el X100G al nombre."""

    def test_la_r_suelta_se_ignora(self):
        self.assertEqual(
            normalize_product_key("CACAO AMARGO ALCALINO R"),
            normalize_product_key("CACAO AMARGO ALCALINO"),
        )
        self.assertEqual(
            normalize_product_key("PETALOS DE ROSA R"),
            normalize_product_key("PETALOS DE ROSA"),
        )

    def test_no_toca_la_r_que_es_parte_de_una_palabra(self):
        self.assertIn("arroz", normalize_product_key("HARINA DE ARROZ"))
        self.assertIn("reposteria", normalize_product_key("CHOCOLATE REPOSTERIA"))

    def test_no_se_come_una_marca_de_una_letra_en_el_medio(self):
        """Solo la R FINAL es basura. En el medio puede ser parte del nombre."""
        self.assertIn("r", normalize_product_key("VITAMINA R COMPLEX").split())


if __name__ == "__main__":
    unittest.main()
