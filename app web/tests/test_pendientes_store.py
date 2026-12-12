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


def test_duenos_iniciales_y_editables():
    assert [(d["nombre"], d["sucursal"]) for d in store.duenos()] == [
        ("Tati", "san-jorge"), ("Fran", "san-jorge"), ("Mela", "el-trebol")]
    nuevo = store.agregar_dueno("Pedro", "el-trebol")
    assert store.sacar_dueno(nuevo["id"]) and not store.sacar_dueno(nuevo["id"])
    for d in store.duenos():  # borrar todos vale: no vuelven solos
        store.sacar_dueno(d["id"])
    assert store.duenos() == []


def test_retiro_de_un_dueno_queda_con_su_nombre():
    a, _ = store.crear("1 Yogur", "retiros", "san-jorge", "telegram", quien="Francisco Carena")
    b, _ = store.crear("1 Yogur", "retiros", "san-jorge", "telegram", quien="Juan Empleado")
    c, _ = store.crear("1 Queso", "retiros", "el-trebol", "telegram", quien="Melani Huens")
    d, _ = store.crear("1 Queso", "vencidos", "san-jorge", "telegram", quien="Tatiana Caneti")
    assert (a["llevo"], b["llevo"], c["llevo"], d["llevo"]) == ("Fran", "", "Mela", "")
    assert store.editar(b["id"], llevo="Tati")["llevo"] == "Tati"


def test_elegir_producto_aprende():
    item, _ = store.crear("1 Pan murke con semillas de lino", "retiros", "san-jorge", "telegram", revisar=True)
    hecho = store.elegir_producto(item["id"], "772", "PAN MURKE LINO X500G")
    assert (hecho["sku"], hecho["producto"], hecho["revisar"]) == ("772", "PAN MURKE LINO X500G", 0)
    assert store.aprendido("pan murke con semillas de lino")["sku"] == "772"
    assert store.aprendido("3 Pan Murke con semillas de LINO")["sku"] == "772"
    assert store.aprendido("pan murke") is None
    # la proxima vez (lo dicho o el nombre de la planilla) el renglon nuevo ya trae el codigo
    otro, _ = store.crear("2 Pan murke con semillas de lino", "vencidos", "san-jorge", "telegram", revisar=True)
    nombre, _ = store.crear("1 PAN MURKE LINO X500G", "retiros", "el-trebol", "telegram")
    assert (otro["sku"], otro["revisar"], nombre["sku"]) == ("772", 0, "772")
    assert store.elegir_producto(999, "1", "x") is None


def test_dicho_saca_la_cantidad():
    assert [store.dicho(t) for t in ("500 G Yerba", "1 Lentejas", "2 kg Avena", "Karnevil")] == [
        "yerba", "lentejas", "avena", "karnevil"]


def test_nombre_corto_o_parecido_no_es_dueno():
    a, _ = store.crear("1 Yogur", "retiros", "san-jorge", "telegram", quien="T")
    b, _ = store.crear("1 Queso", "retiros", "el-trebol", "telegram", quien="Me")
    assert (a["llevo"], b["llevo"]) == ("", "")


def test_corregir_un_nombre_de_planilla_no_lo_pisa():
    # el bot reconocio solo "YOGUR FRUTILLA X190G"; elegir otro no cambia el codigo de ese nombre
    item, _ = store.crear("1 YOGUR FRUTILLA X190G", "retiros", "san-jorge", "telegram")
    store.elegir_producto(item["id"], "55", "YOGUR DURAZNO X190G")
    assert store.aprendido("yogur frutilla x190g") is None
    assert store.aprendido("yogur durazno x190g")["sku"] == "55"


def test_dos_conexiones_a_una_base_vieja_no_chocan(tmp_path):
    with sqlite3.connect(store.db_path()) as c:  # base vieja: sin columnas ni tablas nuevas
        c.execute("CREATE TABLE pendientes (id INTEGER PRIMARY KEY AUTOINCREMENT, texto TEXT NOT NULL, frase TEXT NOT NULL"
                  " DEFAULT '', lista TEXT NOT NULL, sucursal TEXT NOT NULL, origen TEXT NOT NULL, creado TEXT NOT NULL,"
                  " estado TEXT NOT NULL DEFAULT 'abierto', cerrado_por TEXT, cerrado TEXT)")
    import threading
    errores = []
    def uno():
        try:
            store.listar()
        except Exception as e:
            errores.append(e)
    hilos = [threading.Thread(target=uno) for _ in range(6)]
    for h in hilos: h.start()
    for h in hilos: h.join()
    assert errores == [] and len(store.duenos()) == 3


def test_el_bot_manda_el_producto_y_si_es_dueno():
    # el bot encontro el producto sin dudas: queda con su codigo, sin aprenderlo (aprender es solo de una persona)
    a, _ = store.crear("1 YERBA AJEDREZ X100G", "retiros", "san-jorge", "telegram", quien="Francisco Carena",
                       revisar=True, sku="1651", producto="YERBA AJEDREZ X100G")
    assert (a["sku"], a["producto"], a["revisar"], a["llevo"]) == ("1651", "YERBA AJEDREZ X100G", 0, "Fran")
    assert store.aprendido("yerba ajedrez x100g") is None
    # lo elegido por una persona manda sobre lo que encontro el bot
    b, _ = store.crear("1 Pan murke", "retiros", "san-jorge", "telegram", revisar=True)
    store.elegir_producto(b["id"], "772", "PAN MURKE LINO X500G")
    c, _ = store.crear("2 Pan murke", "vencidos", "san-jorge", "telegram", sku="9", producto="OTRO")
    assert c["sku"] == "772"
    # empleado que se llama parecido a un dueno: el bot dice que no es dueno
    d, _ = store.crear("1 Yogur", "retiros", "san-jorge", "telegram", quien="Franco Perez", llevo="")
    assert d["llevo"] == ""
    # faltantes no guardan producto aunque lo manden
    e, _ = store.crear("Avena", "faltantes", "san-jorge", "telegram", sku="1", producto="AVENA")
    assert (e["sku"], e["producto"]) == ("", "")


def test_corregir_cambia_o_borra_el_producto():
    a, _ = store.crear("1 YERBA AJEDREZ X100G", "retiros", "san-jorge", "telegram", sku="1651",
                       producto="YERBA AJEDREZ X100G")
    b = store.editar(a["id"], texto="1 Mate cocido", sku="", producto="", revisar=1)
    assert (b["sku"], b["producto"], b["revisar"]) == ("", "", 1)
    c = store.editar(a["id"], texto="1 YOGUR X190G", sku="55", producto="YOGUR X190G", revisar=0)
    assert (c["sku"], c["producto"], c["revisar"]) == ("55", "YOGUR X190G", 0)


def test_cambiar_lo_que_encontro_el_bot_no_ensena_mal():
    a, _ = store.crear("1 YOGUR FRUTILLA X190G", "retiros", "san-jorge", "telegram", sku="54",
                       producto="YOGUR FRUTILLA X190G")
    store.elegir_producto(a["id"], "55", "YOGUR DURAZNO X190G")
    assert store.aprendido("yogur frutilla x190g") is None
    b, nuevo = store.crear("1 YOGUR FRUTILLA X190G", "retiros", "san-jorge", "telegram", quien="Otro", sku="54",
                           producto="YOGUR FRUTILLA X190G")
    assert nuevo and b["sku"] == "54"


def test_corregir_desde_el_bot_respeta_lo_aprendido():
    a, _ = store.crear("1 Pan murke lino", "retiros", "san-jorge", "telegram", revisar=True)
    store.elegir_producto(a["id"], "B", "PAN MURKE LINO X500G")
    b, _ = store.crear("1 Yogur", "retiros", "san-jorge", "telegram", revisar=True)
    c = store.editar(b["id"], texto="1 Pan murke lino", sku="A", producto="PAN LINO MURKE", revisar=0)
    assert (c["sku"], c["producto"]) == ("B", "PAN MURKE LINO X500G")
