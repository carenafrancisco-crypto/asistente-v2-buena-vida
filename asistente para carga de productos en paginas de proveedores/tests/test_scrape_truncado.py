"""Un scrape parcial no puede pisar un catalogo bueno.

Caso real que motiva esto: el catalogo de QTV quedo en 233 productos sin una sola entrada
"Alkimyk", pese a tener 18 equivalencias confirmadas apuntando a productos Alkimyk con URL
valida del proveedor. Nadie se entero hasta que se midio, meses despues.
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app_local"))

from catalog_store import (  # noqa: E402
    merge_catalog_with_freshness,
    scrape_looks_truncated,
)


def productos(n, prefijo="p"):
    return [{"product_id": f"{prefijo}{i}", "nombre": f"Producto {i}"} for i in range(n)]


class TestScrapeTruncado(unittest.TestCase):
    def test_el_caso_qtv_se_frena(self):
        """500 productos guardados, el scrape trae 233. Antes pasaba; ahora no."""
        aviso = scrape_looks_truncated(productos(500), productos(233))
        self.assertIsNotNone(aviso)
        self.assertEqual(aviso["actuales"], 500)
        self.assertEqual(aviso["entrantes"], 233)
        self.assertIn("233", aviso["motivo"])

    def test_scrape_completo_pasa(self):
        self.assertIsNone(scrape_looks_truncated(productos(500), productos(498)))

    def test_catalogo_que_crece_pasa(self):
        self.assertIsNone(scrape_looks_truncated(productos(500), productos(640)))

    def test_primer_scrape_pasa(self):
        """Sin catalogo previo no hay con que comparar: no se frena nada."""
        self.assertIsNone(scrape_looks_truncated([], productos(12)))

    def test_baja_chica_pasa(self):
        """El proveedor puede discontinuar productos de verdad. 500 -> 420 es plausible."""
        self.assertIsNone(scrape_looks_truncated(productos(500), productos(420)))

    def test_scrape_vacio_se_frena(self):
        aviso = scrape_looks_truncated(productos(500), [])
        self.assertIsNotNone(aviso)
        self.assertEqual(aviso["entrantes"], 0)

    def test_sin_la_guarda_el_merge_marca_todo_de_baja(self):
        """Por que la guarda tiene que estar ANTES del merge, no despues."""
        resultado = merge_catalog_with_freshness(productos(500), productos(233))
        fuera = sum(1 for p in resultado if p.get("probable_fuera_de_catalogo"))
        self.assertEqual(fuera, 267)


if __name__ == "__main__":
    unittest.main()
