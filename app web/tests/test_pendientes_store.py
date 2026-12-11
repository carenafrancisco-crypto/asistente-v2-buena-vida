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
