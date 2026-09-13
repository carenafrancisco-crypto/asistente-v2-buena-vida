"""El tamaño con decimal se tiene que leer como es.

Bug real: normalize_text borraba el separador decimal antes de parsear, asi que
"x 0.5 kg" se leia como 5 kg (10 veces mas) y "x 1.25kg" como 25 kg (20 veces mas).
Afectaba a 52 productos reales de los catalogos, 37 solo en Pepino.

Importa porque de este parser depende todo el control de sobre-compra: una bolsa de
medio kilo leida como una de 5 kilos rompe el calculo de cuanto hay que cargar.
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app_local"))

from server import package_size_from_title  # noqa: E402


class TestTamanoDecimal(unittest.TestCase):
    def test_punto_decimal(self):
        for titulo, esperado in [
            ("Aceite de oliva x 1.5kg", 1.5),
            ("Yogur griego x 0.5 kg", 0.5),
            ("Arroz integral x 1.25kg", 1.25),
            ("Jugo de naranja x 1.5 lt", 1.5),
        ]:
            with self.subTest(titulo=titulo):
                self.assertEqual(package_size_from_title(titulo)["value"], esperado)

    def test_coma_decimal(self):
        """Los catalogos argentinos usan coma: 'NotChicken NUGGETS x2,5kg'."""
        for titulo, esperado in [
            ("NotChicken NUGGETS x2,5kg", 2.5),
            ("Aceitunas Verdes Enteras x 1,9kg", 1.9),
            ("Miel pura x 0,5 kg", 0.5),
        ]:
            with self.subTest(titulo=titulo):
                self.assertEqual(package_size_from_title(titulo)["value"], esperado)

    def test_enteros_siguen_igual(self):
        """El fix no puede romper lo que ya andaba."""
        for titulo, esperado in [
            ("Coco en Escamas Filipinas x 10kg", 10.0),
            ("Harina de arroz x 1kg", 1.0),
            ("Premezcla para pan x 500g", 0.5),
            ("Semillas de Chia x 1kg", 1.0),
        ]:
            with self.subTest(titulo=titulo):
                self.assertEqual(package_size_from_title(titulo)["value"], esperado)

    def test_el_caso_que_costaba_plata(self):
        """Medio kilo NO puede leerse como cinco kilos."""
        medio = package_size_from_title("Hongos secos x 0.5 kg")["value"]
        cinco = package_size_from_title("Hongos secos x 5 kg")["value"]
        self.assertEqual(medio, 0.5)
        self.assertEqual(cinco, 5.0)
        self.assertNotEqual(medio, cinco)


if __name__ == "__main__":
    unittest.main()
