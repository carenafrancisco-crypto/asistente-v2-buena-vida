"""Nada se auto-acepta cuando el pack elegido trae mas de lo pedido.

Caso real medido (ROADMAP 17.2): COCO EN ESCAMAS pide 1kg y la heuristica cargaba
una bolsa de 10kg ($114.910) con score 100%, porque el "x 10kg" es ruido para el
comparador lexico y purchase_plan_for_candidate (que SI calcula el excedente) nunca
se consultaba desde batch_suggest_matches, solo desde audit_cart_locally (que corre
DESPUES de cargar el carrito).

El campo 'cantidad' del pedido real es casi siempre un numero pelado (verificado
contra datos/pedido_actual_asistente.json: {'texto': '4', 'unidad': ''}), no una
cantidad fisica: el tamano fisico esta en el nombre del producto BV. Por eso
resolved_requested_amount reconstruye la cantidad fisica antes de comparar.

Corre contra tmp_path, NUNCA contra datos/ real.
"""
import json
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app_local"))

import server as s  # noqa: E402


class TestResolvedRequestedAmount(unittest.TestCase):
    def test_cantidad_pelada_usa_el_tamano_del_nombre_bv(self):
        resultado = s.resolved_requested_amount("COCO EN ESCAMAS 1KG", "1")
        self.assertEqual(resultado["value"], 1.0)
        self.assertEqual(resultado["unit"], "kg")

    def test_cantidad_pelada_mayor_a_uno_multiplica(self):
        resultado = s.resolved_requested_amount("COCO EN ESCAMAS 1KG", "3")
        self.assertEqual(resultado["value"], 3.0)

    def test_cantidad_con_unidad_fisica_explicita_se_usa_directo(self):
        resultado = s.resolved_requested_amount("COCO EN ESCAMAS", "5kg")
        self.assertEqual(resultado["value"], 5.0)
        self.assertEqual(resultado["unit"], "kg")

    def test_sin_tamano_en_el_nombre_devuelve_lo_que_haya(self):
        resultado = s.resolved_requested_amount("BARRA DE CEREAL SUELTA", "14")
        self.assertEqual(resultado["value"], 14)
        self.assertEqual(resultado["unit"], "")


class TestExcedenteBloqueado(unittest.TestCase):
    def test_caso_real_coco_en_escamas(self):
        requested = {"value": 1.0, "unit": "kg"}
        candidato = {"nombre": "COCO EN ESCAMAS X 10KG", "precio": "114910"}
        info = s.excedente_bloqueado(requested, candidato)
        self.assertIsNotNone(info)
        self.assertEqual(info["pedido"], 1.0)
        self.assertEqual(info["pack"], 10.0)
        self.assertEqual(info["excedente"], 9.0)
        self.assertEqual(info["costo_total"], 114910.0)

    def test_funciona_sin_precio(self):
        """almacen-del-celiaco (0/2067) y zucchi (0/921) no tienen precio en el
        catalogo aprendido (ROADMAP 17.6): el bloqueo no puede depender de el."""
        requested = {"value": 1.0, "unit": "kg"}
        candidato = {"nombre": "COCO EN ESCAMAS X 10KG", "precio": ""}
        info = s.excedente_bloqueado(requested, candidato)
        self.assertIsNotNone(info)
        self.assertIsNone(info["costo_total"])

    def test_no_dispara_si_el_sobrante_es_menor_a_lo_pedido(self):
        """Presentacion apenas mas grande (1kg pedido, pack 1500g): no es la
        clase de excedente que preocupa (sobra menos de lo pedido).

        Nota: se usa 1500G y no 1.5KG a proposito. normalize_text (server.py:592)
        convierte el "." de un decimal en espacio antes de parsear el pack, asi
        que "1.5kg" se lee como dos tokens ("1" y "5kg") y package_size_from_title
        detecta 5kg en vez de 1.5kg. Es un bug preexistente ajeno a esta tarea
        (afecta a package_size_from_title en general, no solo al gate nuevo);
        se reporta aparte, no se toca aca.
        """
        requested = {"value": 1.0, "unit": "kg"}
        candidato = {"nombre": "PRODUCTO X 1500G", "precio": "1000"}
        self.assertIsNone(s.excedente_bloqueado(requested, candidato))

    def test_no_dispara_sin_pack_detectable(self):
        requested = {"value": 1.0, "unit": "kg"}
        candidato = {"nombre": "PRODUCTO SIN TAMANO EN EL NOMBRE", "precio": "1000"}
        self.assertIsNone(s.excedente_bloqueado(requested, candidato))

    def test_no_dispara_si_no_hay_cantidad_pedida(self):
        candidato = {"nombre": "COCO EN ESCAMAS X 10KG", "precio": "1000"}
        self.assertIsNone(s.excedente_bloqueado(None, candidato))


class TestMotivoExcedente(unittest.TestCase):
    def test_motivo_en_criollo_con_los_numeros(self):
        info = {"family": "peso", "pedido": 1.0, "pack": 10.0, "excedente": 9.0, "costo_total": 114910.0}
        motivo = s._motivo_excedente(info)
        self.assertIn("1kg", motivo)
        self.assertIn("10kg", motivo)
        self.assertIn("9kg", motivo)
        self.assertIn("114910", motivo)
        self.assertLess(len(motivo), 140, "el panel de revision corta el motivo a 140 caracteres (web-unified-content.js)")

    def test_motivo_sin_costo_cuando_no_hay_precio(self):
        info = {"family": "peso", "pedido": 1.0, "pack": 10.0, "excedente": 9.0, "costo_total": None}
        motivo = s._motivo_excedente(info)
        self.assertNotIn("$", motivo)


class TestBatchSuggestMatchesExcedente(unittest.TestCase):
    """Integracion: batch_suggest_matches no puede dejar pasar un excedente como
    propuesta de alta confianza (server.py:1978 es la escalera real que arma la
    tabla que Tati revisa; batchTier en bv-shared.js clasifica 'alta' con
    confianza>=0.95 y hay un boton 'Aprobar TODAS visibles' por filtro)."""

    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / "datos").mkdir(parents=True, exist_ok=True)
        self._orig = {
            "ROOT": s.ROOT,
            "EQUIVALENCES_DB_PATH": s.EQUIVALENCES_DB_PATH,
            "REJECTED_MATCHES_DIR": s.REJECTED_MATCHES_DIR,
            "SOMBRA_MATCHEO_DIR": s.SOMBRA_MATCHEO_DIR,
            "load_catalog_payload": s.load_catalog_payload,
            "suggest_with_ai": s.suggest_with_ai,
        }
        s.ROOT = self.root
        s.EQUIVALENCES_DB_PATH = self.root / "datos" / "equivalencias_proveedores.json"
        s.REJECTED_MATCHES_DIR = self.root / "datos"
        s.SOMBRA_MATCHEO_DIR = self.root / "datos"
        s.load_catalog_payload = lambda provider_id="pepino": {
            "productos": [
                {"sku": "1", "product_id": "1", "nombre": "COCO EN ESCAMAS X 10KG", "precio": "114910"},
            ]
        }

        def fake_suggest_with_ai(item, candidates, examples=None):
            top = candidates[0]
            return {
                "ok": True,
                "model": "fake",
                "suggestion": {
                    "sku": top.get("sku"),
                    "product_id": top.get("product_id"),
                    "nombre": top.get("nombre"),
                    "confianza": 1.0,
                    "motivo": "coincide el nombre entero",
                },
            }

        s.suggest_with_ai = fake_suggest_with_ai

    def tearDown(self):
        for key, value in self._orig.items():
            setattr(s, key, value)
        self.tmp.cleanup()

    def test_excedente_baja_la_confianza_y_avisa_en_criollo(self):
        result = s.batch_suggest_matches(
            "conscienciav",
            [{"producto": "COCO EN ESCAMAS 1KG", "codigo": "77", "cantidad": "1"}],
        )
        self.assertEqual(result["stats"]["excedente_bloqueado"], 1)

        sombra_path = self.root / "datos" / "sombra_matcheo_conscienciav.jsonl"
        entry = json.loads(sombra_path.read_text(encoding="utf-8").strip().splitlines()[0])
        propuesta = entry["propuesta"]
        # confianza tenia que bajar de 1.0 para salir del tier "alta" (>=0.95) del
        # panel de revision, donde existe un boton de aprobacion masiva por filtro.
        self.assertLess(propuesta["confianza"], 0.80)
        self.assertIn("OJO", propuesta["motivo"])
        self.assertIn("10kg", propuesta["motivo"])
        self.assertIsNotNone(entry["alerta_excedente"])
        self.assertEqual(entry["alerta_excedente"]["excedente"], 9.0)


if __name__ == "__main__":
    unittest.main()
