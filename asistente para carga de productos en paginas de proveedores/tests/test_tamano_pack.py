"""Una caja de 200 GRAMOS no es una caja de 200 unidades.

Bug real: el parser trataba cualquier numero pegado a "caja/pote/pack" como cantidad de
unidades. "PEPAS BATATA CAJA X 200 G" se leia como 40 kg (200 cajas x 200g) y
"Hummus Kyros pote x 230 gr" como 52,9 kg. Medido el 2026-09-13: 154 productos de
catalogo y 50 equivalencias con el tamaño inflado asi.

Tambien cuida que la funcion siga viviendo en un solo lugar. Habia una copia en
server.py y otra en matcher_store.py; se arreglo solo una y 70 registros quedaron mal.
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app_local"))

import matcher_store  # noqa: E402
import server  # noqa: E402
from matcher_store import package_size_from_title  # noqa: E402


class TestPackVsPeso(unittest.TestCase):
    def test_numero_con_unidad_de_peso_es_peso(self):
        """Si despues del numero viene g/kg/ml/lt, es el contenido, no un multiplicador."""
        for titulo, esperado in [
            ("PEPAS BATATA CAJA X 200 G DIMAX", 0.2),
            ("Hummus Kyros pote x 230 gr", 0.23),
            ("Dulce de leche pote x 400g", 0.4),
            ("Aceite frasco x 500 ml", 0.5),
            ("Mermelada frasco x 1 kg", 1.0),
        ]:
            with self.subTest(titulo=titulo):
                self.assertEqual(package_size_from_title(titulo)["value"], esperado)

    def test_numero_sin_unidad_sigue_siendo_pack(self):
        """El fix no puede romper las cajas de verdad."""
        for titulo, esperado in [
            ("CAJA CHOCOLATINAS X 50 U COLONIAL", 50.0),
            ("Caja x12 alfajores", 12.0),
            ("caja de 6 unidades", 6.0),
        ]:
            with self.subTest(titulo=titulo):
                self.assertEqual(package_size_from_title(titulo)["value"], esperado)

    def test_pack_de_paquetes_multiplica(self):
        """Cuando hay peso Y cantidad, se multiplica: 12 paquetes de 500g = 6 kg."""
        self.assertEqual(package_size_from_title("CAJA POLVO PAN X 500G X 12 U DELICEL")["value"], 6.0)
        self.assertEqual(package_size_from_title("CARAM MASTICABLES X500g X165U")["value"], 82.5)

    def test_el_caso_que_costaba_plata(self):
        """Un pote de 230 gramos no puede pesar 52 kilos."""
        self.assertLess(package_size_from_title("Hummus Kyros pote x 230 gr")["value"], 1)


class TestUnaSolaCopia(unittest.TestCase):
    def test_server_importa_la_de_matcher_store(self):
        """Dos copias = se arregla una sola y la otra sigue corrompiendo datos."""
        self.assertIs(server.package_size_from_title, matcher_store.package_size_from_title)

    def test_no_hay_segunda_definicion(self):
        fuente = (Path(__file__).resolve().parents[1] / "app_local" / "server.py").read_text(encoding="utf-8")
        self.assertNotIn("def package_size_from_title", fuente)


if __name__ == "__main__":
    unittest.main()
