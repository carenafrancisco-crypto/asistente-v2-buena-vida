import sqlite3

import pytest

from app.core.config import get_settings
from app.services import pedidos_store as store
from app.services import pendientes_store


@pytest.fixture(autouse=True)
def base_temporal(monkeypatch, tmp_path):
    monkeypatch.setattr(get_settings(), "data_dir", str(tmp_path))


ITEMS = [
    {"supplier": "TAHONA", "product": "Pan integral", "sku": "101", "qty": 4, "original_qty": 5, "alt_supplier": "PEPINO"},
    {"supplier": "TAHONA", "product": "Grisines", "sku": "102", "qty": 2, "original_qty": 2},
    {"supplier": "VITALIA", "product": "Tahini", "sku": "201", "qty": 1, "original_qty": 1, "es_frac": False},
    {"supplier": "VITALIA", "product": "Nada", "sku": "202", "qty": 0},
]


def test_un_pedido_por_proveedor():
    pedidos = store.guardar_generado("san-jorge", "weekly", "2", ITEMS, quien="tati", stock_fecha="2026-12-07 05:04")
    assert sorted(p["proveedor"] for p in pedidos) == ["TAHONA", "VITALIA"]
    tahona = next(p for p in pedidos if p["proveedor"] == "TAHONA")
    assert tahona["estado"] == "generado" and tahona["stock_fecha"] == "2026-12-07 05:04"
    assert {i["sku"]: (i["cantidad"], i["sugerida"]) for i in tahona["items"]} == {"101": (4, 5), "102": (2, 2)}
    vitalia = next(p for p in pedidos if p["proveedor"] == "VITALIA")
    assert len(vitalia["items"]) == 1  # cantidad 0 no se guarda


def test_generar_de_nuevo_reemplaza_el_no_mandado():
    a = store.guardar_generado("san-jorge", "weekly", "2", ITEMS[:2])[0]
    b = store.guardar_generado("san-jorge", "weekly", "2", ITEMS[:1])[0]
    assert store.uno(a["id"])["estado"] == "reemplazado"
    lista = store.listar()
    assert [p["id"] for p in lista["generados"]] == [b["id"]]


def test_otra_sucursal_no_reemplaza():
    store.guardar_generado("san-jorge", "weekly", "2", ITEMS[:1])
    store.guardar_generado("el-trebol", "weekly", "2", ITEMS[:1])
    assert len(store.listar()["generados"]) == 2


def test_mandado_no_se_reemplaza():
    a = store.guardar_generado("san-jorge", "weekly", "2", ITEMS[:1])[0]
    store.marcar_mandado(a["id"], "tati")
    store.guardar_generado("san-jorge", "weekly", "3", ITEMS[:1])
    lista = store.listar()
    assert [p["id"] for p in lista["mandados"]] == [a["id"]]
    assert len(lista["generados"]) == 1


def test_llego_con_faltantes_va_a_pendientes_solo_si_hay_segundo_proveedor():
    p = store.guardar_generado("san-jorge", "weekly", "2", ITEMS[:2])[0]
    store.marcar_mandado(p["id"], "tati")
    ids = [i["id"] for i in p["items"]]  # Grisines (sin 2do) y Pan integral (con 2do)
    pedido, nuevos = store.marcar_llego(p["id"], "tati", ids)
    assert pedido["estado"] == "llego"
    assert all(i["falto"] == 1 for i in pedido["items"])
    assert len(nuevos) == 1 and "PEPINO" in nuevos[0]["texto"] and nuevos[0]["origen"] == "pedidos"
    abiertos, total = pendientes_store.listar()
    assert total == 1 and abiertos[0]["lista"] == "faltantes" and abiertos[0]["sucursal"] == "san-jorge"
    falt = store.faltaron_hace_poco("san-jorge")
    assert sorted(f["producto"] for f in falt) == ["Grisines", "Pan integral"]
    assert store.faltaron_hace_poco("el-trebol") == []


def test_llego_sin_mandar_no_hace_nada():
    p = store.guardar_generado("san-jorge", "weekly", "2", ITEMS[:1])[0]
    with pytest.raises(store.YaCambio):
        store.marcar_llego(p["id"], "tati", [p["items"][0]["id"]])
    pedido = store.uno(p["id"])
    assert pedido["estado"] == "generado" and not any(i["falto"] for i in pedido["items"])


def test_segundo_llego_no_pisa_lo_que_eligio_el_primero():
    p = store.guardar_generado("san-jorge", "weekly", "2", ITEMS[:2])[0]
    store.marcar_mandado(p["id"], "tati")
    store.marcar_llego(p["id"], "tati", [p["items"][0]["id"]])
    with pytest.raises(store.YaCambio):
        store.marcar_llego(p["id"], "otra", [p["items"][1]["id"]])
    assert [i["falto"] for i in store.uno(p["id"])["items"]] == [1, 0]


def test_mandar_o_descartar_algo_ya_cerrado_avisa():
    p = store.guardar_generado("san-jorge", "weekly", "2", ITEMS[:1])[0]
    store.descartar(p["id"], "tati")
    with pytest.raises(store.YaCambio):
        store.marcar_mandado(p["id"], "otra")
    with pytest.raises(store.YaCambio):
        store.descartar(p["id"], "otra")
    assert store.marcar_mandado(999, "tati") is None


def test_faltante_de_otro_pedido_no_se_marca():
    a = store.guardar_generado("san-jorge", "weekly", "2", ITEMS[:1])[0]
    b = store.guardar_generado("san-jorge", "weekly", "2", ITEMS[2:3])[0]
    store.marcar_mandado(a["id"], "tati")
    pedido, _ = store.marcar_llego(a["id"], "tati", [b["items"][0]["id"]])
    assert all(i["falto"] == 0 for i in pedido["items"])
    assert store.uno(b["id"])["items"][0]["falto"] == 0


def test_descartar():
    p = store.guardar_generado("san-jorge", "weekly", "2", ITEMS[:1])[0]
    assert store.descartar(p["id"], "tati")["estado"] == "descartado"
    assert store.listar()["generados"] == []


def test_llegados_viejos_no_se_listan():
    p = store.guardar_generado("san-jorge", "weekly", "2", ITEMS[:1])[0]
    store.marcar_mandado(p["id"], "tati")
    store.marcar_llego(p["id"], "tati", [])
    with sqlite3.connect(store.db_path()) as c:
        c.execute("UPDATE pedidos SET llego = '2020-01-01 10:00:00' WHERE id = ?", (p["id"],))
    assert store.listar()["llegados"] == []


def test_stock_diario_una_foto_por_dia():
    store.guardar_stock_diario([("san-jorge", "101", 0), ("el-trebol", "101", 3)], fecha="2026-12-07")
    store.guardar_stock_diario([("san-jorge", "101", 2)], fecha="2026-12-07")
    with sqlite3.connect(store.db_path()) as c:
        filas = c.execute("SELECT sucursal, stock FROM stock_diario WHERE fecha = '2026-12-07' ORDER BY sucursal").fetchall()
    assert filas == [("el-trebol", 3.0), ("san-jorge", 2.0)]


def test_generado_recuerda_cual_reemplazo():
    a = store.guardar_generado("san-jorge", "weekly", "2", ITEMS[:1])[0]
    b = store.guardar_generado("san-jorge", "weekly", "2", ITEMS[:1])[0]
    assert a["reemplaza"] is None and b["reemplaza"] == a["id"]


def test_base_vieja_sin_columna_nueva_se_completa():
    with sqlite3.connect(store.db_path()) as c:
        c.execute("CREATE TABLE pedidos (id INTEGER PRIMARY KEY AUTOINCREMENT, sucursal TEXT NOT NULL,"
                  " proveedor TEXT NOT NULL, modo TEXT NOT NULL DEFAULT '', semana TEXT NOT NULL DEFAULT '',"
                  " estado TEXT NOT NULL, origen TEXT NOT NULL DEFAULT 'web', stock_fecha TEXT NOT NULL DEFAULT '',"
                  " creado TEXT NOT NULL, creado_por TEXT NOT NULL DEFAULT '', mandado TEXT, mandado_por TEXT,"
                  " llego TEXT, llego_por TEXT, cerrado TEXT, nota TEXT NOT NULL DEFAULT '')")
    p = store.guardar_generado("san-jorge", "weekly", "2", ITEMS[:1])[0]
    assert "reemplaza" in p


def test_copia_diaria_y_restaurar(tmp_path):
    from app.services import copia_bases
    p = store.guardar_generado("san-jorge", "weekly", "2", ITEMS[:2])[0]
    store.marcar_mandado(p["id"], "tati")
    pendientes_store.crear("Comprar bolsas", "faltantes", "san-jorge", "alexa")
    carpeta = copia_bases.copiar("2026-12-07")
    assert sorted(f.name for f in carpeta.iterdir()) == ["pedidos.sqlite", "pendientes.sqlite"]
    assert copia_bases.copiar("2026-12-07") is None  # la del dia no se pisa
    # se rompe la base y se vuelve a la copia
    store.descartar(p["id"], "alguien")
    store.db_path().unlink()
    for extra in store.db_path().parent.glob("pedidos.sqlite-*"):
        extra.unlink()
    (carpeta / "pedidos.sqlite").replace(store.db_path())
    assert store.uno(p["id"])["estado"] == "mandado"
    assert len(store.uno(p["id"])["items"]) == 2


def test_copias_quedan_las_ultimas_30():
    from app.services import copia_bases
    store.guardar_generado("san-jorge", "weekly", "2", ITEMS[:1])
    for dia in range(1, 33):
        copia_bases.copiar(f"2026-01-{dia:02d}")
    dias = sorted(p.name for p in (store.db_path().parent / "copias_bases").iterdir())
    assert len(dias) == 30 and dias[0] == "2026-01-03"


def test_codigos_de_planilla():
    store.unir_planilla("TAHONA", "101", "0044", "Murke - Coco 250 g", "tati")
    store.unir_planilla("TAHONA", "102", "", "", "tati")  # no lo tiene
    store.unir_planilla("VITALIA", "101", "CH1139", "Chucrut", "tati")
    assert {k: v["codigo"] for k, v in store.codigos_planilla("TAHONA").items()} == {"101": "0044", "102": ""}
    store.unir_planilla("TAHONA", "101", "0043", "Murke - Coco 1000 g", "francisco")  # cambiar
    store.olvidar_planilla("TAHONA", "102")
    assert {k: v["codigo"] for k, v in store.codigos_planilla("TAHONA").items()} == {"101": "0043"}


def test_ia_propone_y_persona_confirma():
    store.unir_planilla("TAHONA", "1", "0001", "ya confirmado", "tati")
    n = store.proponer_planilla("TAHONA", [
        {"sku": "1", "codigo": "0099", "descripcion": "la IA no pisa lo confirmado"},
        {"sku": "2", "codigo": "0002", "descripcion": "seguro"},
        {"sku": "3", "codigo": "0003", "descripcion": "dudoso", "duda": "puede ser el de 1 kg"}], "claude")
    assert n == 2
    c = store.codigos_planilla("TAHONA")
    assert c["1"]["codigo"] == "0001" and c["2"]["estado"] == "propuesto"
    assert set(store.codigos_planilla("TAHONA", solo_confirmados=True)) == {"1"}
    assert store.confirmar_seguros_planilla("TAHONA", "tati") == 1
    c = store.codigos_planilla("TAHONA")
    assert c["2"]["estado"] == "confirmado" and c["2"]["confirmado_por"] == "tati" and c["3"]["estado"] == "propuesto"
    store.proponer_planilla("TAHONA", [{"sku": "3", "codigo": "0004", "duda": "otra"}], "claude")  # re-propone lo dudoso
    assert store.codigos_planilla("TAHONA")["3"]["codigo"] == "0004"


def test_llego_cortado_a_mitad_se_termina_despues(monkeypatch):
    p = store.guardar_generado("san-jorge", "weekly", "2", ITEMS[:2])[0]
    store.marcar_mandado(p["id"], "tati")
    original = pendientes_store.crear
    monkeypatch.setattr(pendientes_store, "crear", lambda *a, **k: (_ for _ in ()).throw(sqlite3.OperationalError("locked")))
    with pytest.raises(sqlite3.OperationalError):
        store.marcar_llego(p["id"], "tati", [i["id"] for i in p["items"]])
    assert store.uno(p["id"])["estado"] == "llego" and pendientes_store.listar()[1] == 0
    monkeypatch.setattr(pendientes_store, "crear", original)
    assert len(store.mandar_faltantes()) == 1  # la proxima carga lo termina
    assert store.mandar_faltantes() == [] and pendientes_store.listar()[1] == 1  # sin duplicar


def test_columna_nueva_no_reenvia_lo_viejo(tmp_path):
    p = store.guardar_generado("san-jorge", "weekly", "2", ITEMS[:1])[0]
    store.marcar_mandado(p["id"], "tati")
    store.marcar_llego(p["id"], "tati", [p["items"][0]["id"]])
    with sqlite3.connect(tmp_path / "pedidos.sqlite") as c:  # base de antes del arreglo
        c.execute("ALTER TABLE pedido_items DROP COLUMN pendiente_id")
    assert store.mandar_faltantes() == [] and pendientes_store.listar()[1] == 1


BORRADOR = [
    {"supplier": "TAHONA", "product": "Pan integral", "sku": "101", "qty": 6, "motivo": "se vendieron 9 en 3 semanas"},
    {"supplier": "TAHONA", "product": "Grisines", "sku": "102", "qty": 0, "motivo": "no se vende desde octubre"},
    {"supplier": "VITALIA", "product": "Tahini", "sku": "201", "qty": 1, "duda": "viene en 250 g o 500 g?"},
]


def test_borrador_del_piloto():
    r = store.guardar_borrador("san-jorge", "2", BORRADOR, stock_fecha="2026-12-14 05:04", notas={"tahona": "pedir martes"})
    assert r["salteados"] == []
    tahona = next(p for p in r["pedidos"] if p["proveedor"] == "TAHONA")
    assert (tahona["estado"], tahona["origen"], tahona["nota"]) == ("borrador", "piloto", "pedir martes")
    assert {i["sku"]: (i["cantidad"], i["motivo"]) for i in tahona["items"]}["102"] == (0, "no se vende desde octubre")
    vitalia = next(p for p in r["pedidos"] if p["proveedor"] == "VITALIA")
    assert vitalia["items"][0]["duda"] == "viene en 250 g o 500 g?"
    assert [p["proveedor"] for p in store.borradores("san-jorge")] == ["TAHONA", "VITALIA"]
    assert store.borradores("el-trebol") == []
    assert store.listar()["generados"] == []  # el borrador no aparece en Pedidos en camino


def test_borrador_nuevo_reemplaza_solo_al_borrador():
    a = store.guardar_borrador("san-jorge", "2", BORRADOR[:1])["pedidos"][0]
    b = store.guardar_borrador("san-jorge", "2", BORRADOR[:2])["pedidos"][0]
    assert store.uno(a["id"])["estado"] == "reemplazado"
    assert [p["id"] for p in store.borradores("san-jorge")] == [b["id"]]


def test_borrador_no_pisa_lo_de_tati():
    gen = store.guardar_generado("san-jorge", "weekly", "2", ITEMS[:1], quien="tati")[0]
    r = store.guardar_borrador("san-jorge", "2", BORRADOR)
    assert r["salteados"] == [{"proveedor": "TAHONA", "estado": "generado"}]
    assert [p["proveedor"] for p in r["pedidos"]] == ["VITALIA"]
    assert store.uno(gen["id"])["estado"] == "generado"
    store.marcar_mandado(gen["id"], "tati")
    assert store.guardar_borrador("san-jorge", "2", BORRADOR[:1])["salteados"][0]["estado"] == "mandado"


def test_tati_genera_y_queda_de_que_borrador_salio():
    b = store.guardar_borrador("san-jorge", "2", BORRADOR[:1])["pedidos"][0]
    gen = store.guardar_generado("san-jorge", "weekly", "2", ITEMS[:1], quien="tati")[0]
    assert gen["reemplaza"] == b["id"]
    assert store.uno(b["id"])["estado"] == "reemplazado"
    assert store.borradores("san-jorge") == []


def test_columna_duda_en_base_vieja(tmp_path):
    ruta = store.db_path()
    with sqlite3.connect(ruta) as c:
        c.execute("CREATE TABLE pedido_items (id INTEGER PRIMARY KEY AUTOINCREMENT, pedido_id INTEGER NOT NULL,"
                  " sku TEXT NOT NULL DEFAULT '', producto TEXT NOT NULL, cantidad REAL NOT NULL, sugerida REAL,"
                  " es_frac INTEGER NOT NULL DEFAULT 0, proveedor_alt TEXT NOT NULL DEFAULT '', stock_real REAL,"
                  " stock_ideal REAL, motivo TEXT NOT NULL DEFAULT '', falto INTEGER NOT NULL DEFAULT 0)")
    store.guardar_borrador("san-jorge", "2", BORRADOR[2:])
    assert store.borradores("san-jorge")[0]["items"][0]["duda"] == "viene en 250 g o 500 g?"


def test_fichas_arrancan_con_lo_que_dijo_tati_una_sola_vez():
    f = {x["proveedor"]: x for x in store.fichas()}
    assert set(f) == {"BUVAS", "NATURALMENTE"}
    assert (f["BUVAS"]["dias_pide"], f["BUVAS"]["dias_llega"], f["BUVAS"]["hora_limite"], f["BUVAS"]["dura_dias"]) == ("0,2", "1,3", "", None)
    assert f["NATURALMENTE"]["dias_pide"] == "0,1,2,3,4,5"
    assert len(store.historial_fichas()) == 2
    store.sacar_ficha("buvas", "tati")
    store.sacar_ficha("NATURALMENTE", "tati")
    assert store.fichas() == []  # no vuelve la carga inicial


def test_guardar_ficha_anota_historial_y_valida():
    f = store.guardar_ficha(" buvas ", [3, 1, 1, 9], "17:30", [2, 4], 3, "tati")
    assert (f["proveedor"], f["dias_pide"], f["hora_limite"], f["dias_llega"], f["dura_dias"], f["por"]) == \
        ("BUVAS", "1,3", "17:30", "2,4", 3, "tati")
    h = store.historial_fichas()[0]
    assert h["antes"]["dias_pide"] == "0,2" and h["despues"]["dias_pide"] == "1,3" and h["por"] == "tati"
    store.guardar_ficha("BUVAS", [1, 3], "17:30", [2, 4], 3, "francisco")  # igual: no se anota
    assert len(store.historial_fichas()) == 3
    for mal in ({"hora_limite": "5pm"}, {"dura_dias": 0}, {"proveedor": " "}):
        args = {"proveedor": "X", "dias_pide": [], "hora_limite": "", "dias_llega": [], "dura_dias": None, "quien": "t"} | mal
        with pytest.raises(ValueError):
            store.guardar_ficha(**args)
    assert store.sacar_ficha("NO EXISTE", "tati") is False
