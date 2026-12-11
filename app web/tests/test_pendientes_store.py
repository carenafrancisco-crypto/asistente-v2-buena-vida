import sqlite3
from pathlib import Path

import pytest

from app.core.config import get_settings
from app.services import pendientes_store as store


@pytest.fixture(autouse=True)
def base_temporal(monkeypatch, tmp_path):
    monkeypatch.setattr(get_settings(), "data_dir", str(tmp_path))


def test_crear_y_listar():
    store.crear("avena", "faltantes", "san-jorge", "alexa")
    store.crear("la luz", "pagos", "san-jorge", "alexa")
    items, total = store.listar()
    assert total == 2
    assert [i["texto"] for i in items] == ["la luz", "avena"]
    assert items[0]["estado"] == "abierto" and items[0]["origen"] == "alexa"


def test_repetido_no_duplica():
    a, nuevo_a = store.crear("avena", "faltantes", "san-jorge", "alexa")
    b, nuevo_b = store.crear("avena", "faltantes", "san-jorge", "alexa")
    assert nuevo_a is True and nuevo_b is False
    assert a["id"] == b["id"]
    assert store.listar()[1] == 1


def test_repetido_viejo_si_crea():
    a, _ = store.crear("avena", "faltantes", "san-jorge", "alexa")
    with sqlite3.connect(store.db_path()) as c:
        c.execute("UPDATE pendientes SET creado = datetime('now', 'localtime', '-200 seconds') WHERE id = ?", (a["id"],))
    b, nuevo = store.crear("avena", "faltantes", "san-jorge", "alexa")
    assert nuevo is True and b["id"] != a["id"]


def test_filtros():
    store.crear("avena", "faltantes", "san-jorge", "alexa")
    store.crear("la luz", "pagos", "san-jorge", "alexa")
    store.crear("miel", "faltantes", "el-trebol", "alexa")
    assert [i["texto"] for i in store.listar(lista="pagos")[0]] == ["la luz"]
    assert [i["texto"] for i in store.listar(sucursal="el-trebol")[0]] == ["miel"]
    items, total = store.listar(limite=1)
    assert len(items) == 1 and total == 3


def test_cerrar():
    a, _ = store.crear("avena", "faltantes", "san-jorge", "alexa")
    hecho = store.cerrar(a["id"], "telegram:Tati")
    assert hecho["estado"] == "hecho" and hecho["cerrado_por"] == "telegram:Tati" and hecho["cerrado"]
    assert store.listar()[1] == 0
    assert store.listar(estado="hecho")[1] == 1
    assert store.cerrar(999, "x") is None


def test_sin_data_dir(monkeypatch):
    monkeypatch.setattr(get_settings(), "data_dir", "")
    assert store.db_path().parent == Path(store.__file__).resolve().parents[2]


def test_dos_a_la_vez_no_duplican():
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(8) as ex:
        nuevos = list(ex.map(lambda _: store.crear("comprar yerba", "compras", "san-jorge", "alexa")[1], range(8)))
    assert nuevos.count(True) == 1
    assert store.listar("compras", "san-jorge")[1] == 1


def test_retiros_no_se_mezclan_con_pendientes():
    store.crear("avena", "faltantes", "san-jorge", "alexa")
    store.crear("2 yogures", "retiros", "san-jorge", "telegram")
    items, total = store.listar()
    assert total == 1 and items[0]["texto"] == "avena"
    retiros, total_r = store.listar("retiros")
    assert total_r == 1 and retiros[0]["texto"] == "2 yogures"


def test_base_vieja_sin_columnas_nuevas():
    with sqlite3.connect(store.db_path()) as c:  # esquema como esta hoy en el servidor
        c.execute("""CREATE TABLE pendientes (id INTEGER PRIMARY KEY AUTOINCREMENT, texto TEXT NOT NULL,
            frase TEXT NOT NULL DEFAULT '', lista TEXT NOT NULL, sucursal TEXT NOT NULL, origen TEXT NOT NULL,
            creado TEXT NOT NULL, estado TEXT NOT NULL DEFAULT 'abierto', cerrado_por TEXT, cerrado TEXT)""")
        c.execute("INSERT INTO pendientes (texto, lista, sucursal, origen, creado) VALUES ('miel', 'faltantes', 'san-jorge', 'alexa', '2026-12-01 10:00:00')")
    item, _ = store.crear("2 budines", "vencidos", "san-jorge", "telegram", quien="Tati", fecha="2026-12-10")
    assert (item["quien"], item["fecha"]) == ("Tati", "2026-12-10")
    items, total = store.listar()
    assert total == 1 and items[0]["texto"] == "miel" and items[0]["quien"] == ""


def test_internas_fuera_de_la_lista_general():
    store.crear("avena", "faltantes", "san-jorge", "alexa")
    store.crear("2 yogures", "retiros", "san-jorge", "telegram")
    store.crear("1 budin", "vencidos", "san-jorge", "telegram")
    assert store.listar()[1] == 1
    assert store.listar("vencidos")[1] == 1 and store.listar("retiros")[1] == 1


def test_dos_personas_mismo_texto_quedan_las_dos():
    a, _ = store.crear("2 yogures", "retiros", "san-jorge", "telegram", quien="Tati")
    b, nuevo = store.crear("2 yogures", "retiros", "san-jorge", "telegram", quien="Fran")
    c, otra = store.crear("2 yogures", "retiros", "san-jorge", "telegram", quien="Fran")
    assert nuevo is True and a["id"] != b["id"]
    assert otra is False and c["id"] == b["id"]


def test_editar_en_el_lugar():
    a, _ = store.crear("2 yogures", "retiros", "san-jorge", "telegram")
    b = store.editar(a["id"], texto="3 yogures", sucursal="el-trebol", lista=None)
    assert (b["id"], b["texto"], b["sucursal"], b["lista"]) == (a["id"], "3 yogures", "el-trebol", "retiros")
    assert store.editar(999, texto="x") is None
