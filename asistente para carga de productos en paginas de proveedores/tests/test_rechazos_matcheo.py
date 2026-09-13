"""El sistema tiene que recordar lo que Tati rechaza.

Antes de este fix, server.py:1978 decia en el docstring "IA aprende lo que NO" pero
nadie leia rechazos_matcheo_<provider>.jsonl (grep de "rechazo" en app_local/*.py daba
3 hits y ninguno leia el archivo). Medido contra los 63 rechazos reales: 54/63 (86%)
el candidato rechazado seguia siendo el top-1 de catalog_candidates.

Corre contra tmp_path, NUNCA contra datos/ real.
"""
import json
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app_local"))

import server as s  # noqa: E402


def _candidato(sku="", product_id="", nombre="", score_local=0.0):
    return {"sku": sku, "product_id": product_id, "nombre": nombre, "score_local": score_local}


class TestIdentityKeys(unittest.TestCase):
    def test_usa_sku_product_id_y_nombre(self):
        keys = s._candidate_identity_keys({"sku": "123", "product_id": "456", "nombre": "Coco Rallado"})
        self.assertEqual(keys, {"sku:123", "pid:456", "nombre:coco rallado"})

    def test_caso_real_sku_vacio_matchea_por_product_id(self):
        """Caso real de datos/rechazos_matcheo_conscienciav.jsonl: sku vacio, solo product_id."""
        rechazado = {"sku": "", "product_id": "4069", "nombre": "Mani S/SAL x100g - Entrenuts"}
        candidato = {"sku": "", "product_id": "4069", "nombre": "Mani S/SAL x100g - Entrenuts v2"}
        self.assertTrue(s._candidate_identity_keys(rechazado) & s._candidate_identity_keys(candidato))

    def test_campos_vacios_no_generan_claves_falsas(self):
        self.assertEqual(s._candidate_identity_keys({"sku": "", "product_id": "", "nombre": ""}), set())


class TestLoadRejectionRecords(unittest.TestCase):
    def test_lee_jsonl_real(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            path = root / "rechazos_matcheo_almacendelceliaco.jsonl"
            path.write_text(
                json.dumps({
                    "producto_buena_vida": "AGLU ANILLOS DE VAINILLA PAQUETE FAMILIAR 500G",
                    "candidato_rechazado": {"sku": "02331", "product_id": "02331", "nombre": "CAJA ANILLOS VAINILLA X 500G X 10 U AGLU"},
                }, ensure_ascii=False) + "\n",
                encoding="utf-8",
            )
            records = s.load_rejection_records("almacen_del_celiaco", root)
        self.assertEqual(len(records), 1)
        self.assertEqual(records[0]["producto_buena_vida"], "AGLU ANILLOS DE VAINILLA PAQUETE FAMILIAR 500G")

    def test_archivo_inexistente_no_rompe(self):
        with TemporaryDirectory() as tmp:
            records = s.load_rejection_records("pepino", Path(tmp))
        self.assertEqual(records, [])

    def test_linea_corrupta_se_saltea(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            path = root / "rechazos_matcheo_pepino.jsonl"
            path.write_text('{"producto_buena_vida": "A"}\nno es json\n', encoding="utf-8")
            records = s.load_rejection_records("pepino", root)
        self.assertEqual(len(records), 1)


class TestDeprioritize(unittest.TestCase):
    def test_manda_el_rechazado_al_fondo_sin_eliminarlo(self):
        candidatos = [
            _candidato(sku="99999", nombre="CAJA X 10 U AGLU", score_local=0.9),
            _candidato(sku="88888", nombre="ANILLOS VAINILLA X 500 G AGLU", score_local=0.6),
        ]
        rejected = {"sku:99999"}
        result = s.deprioritize_rejected_candidates(candidatos, rejected)
        self.assertEqual([c["sku"] for c in result], ["88888", "99999"])

    def test_si_es_el_unico_candidato_lo_conserva(self):
        """Caso real: 5 de los 63 rechazos son el UNICO candidato en el catalogo
        (BLANCAFLOR PREMEZCLA PARA CHIPA 250G, JESPER YERBA x2, JUAL STEVIA).
        Eliminarlo del todo dejaria el item sin ningun candidato."""
        candidatos = [_candidato(sku="11714", nombre="PREMEZCLA PAN Y PIZZA X 500 GR BLANCAFLOR", score_local=0.36)]
        result = s.deprioritize_rejected_candidates(candidatos, {"sku:11714"})
        self.assertEqual(len(result), 1)

    def test_sin_rechazos_no_reordena(self):
        candidatos = [_candidato(sku="1"), _candidato(sku="2")]
        self.assertEqual(s.deprioritize_rejected_candidates(candidatos, set()), candidatos)


class TestBatchSuggestMatchesIgnoraRechazados(unittest.TestCase):
    """Integracion: el candidato que Tati ya rechazo para este producto no debe
    volver como propuesta del batch cuando hay una alternativa disponible."""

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
                {"sku": "02331", "product_id": "02331", "nombre": "CAJA ANILLOS VAINILLA X 500G X 10 U AGLU", "precio": ""},
                {"sku": "02330", "product_id": "02330", "nombre": "ANILLOS VAINILLA X 500 G AGLU", "precio": ""},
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
                    "confianza": 0.9,
                    "motivo": "match textual fuerte",
                },
            }

        s.suggest_with_ai = fake_suggest_with_ai

    def tearDown(self):
        for key, value in self._orig.items():
            setattr(s, key, value)
        self.tmp.cleanup()

    def test_no_repropone_lo_rechazado_si_hay_alternativa(self):
        rechazos_path = self.root / "datos" / "rechazos_matcheo_almacendelceliaco.jsonl"
        rechazos_path.write_text(
            json.dumps({
                "producto_buena_vida": "AGLU ANILLOS DE VAINILLA PAQUETE FAMILIAR 500G",
                "candidato_rechazado": {"sku": "02331", "product_id": "02331", "nombre": "CAJA ANILLOS VAINILLA X 500G X 10 U AGLU"},
            }, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )

        result = s.batch_suggest_matches(
            "almacen_del_celiaco",
            [{"producto": "AGLU ANILLOS DE VAINILLA PAQUETE FAMILIAR 500G", "codigo": "31", "cantidad": "1"}],
        )
        self.assertTrue(result["ok"])
        self.assertEqual(result["stats"]["rechazo_evitado"], 1)

        sombra_path = self.root / "datos" / "sombra_matcheo_almacendelceliaco.jsonl"
        entry = json.loads(sombra_path.read_text(encoding="utf-8").strip().splitlines()[0])
        self.assertEqual(entry["propuesta"]["sku"], "02330")


if __name__ == "__main__":
    unittest.main()
