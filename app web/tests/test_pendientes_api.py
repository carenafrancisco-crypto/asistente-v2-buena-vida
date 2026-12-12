import pytest
from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.main import app

TOKEN = "t" * 32
client = TestClient(app)


@pytest.fixture(autouse=True)
def servidor(monkeypatch, tmp_path):
    s = get_settings()
    monkeypatch.setattr(s, "auth_enabled", True)
    monkeypatch.setattr(s, "auth_session_secret", "x" * 32)
    monkeypatch.setattr(s, "auth_pilot_token", "p" * 32)
    monkeypatch.setattr(s, "alexa_token", TOKEN)
    monkeypatch.setattr(s, "data_dir", str(tmp_path))


def post(body, token=TOKEN, ruta="/api/pendientes"):
    return client.post(ruta, json=body, headers={"X-Alexa-Token": token})


def test_anotar_clasifica():
    r = post({"texto": "para el trebol que falta avena"})
    assert r.status_code == 201
    item = r.json()["item"]
    assert (item["texto"], item["lista"], item["sucursal"], item["origen"]) == ("avena", "faltantes", "el-trebol", "alexa")
    assert r.json()["nuevo"] is True


def test_anotar_con_lista_explicita():
    r = post({"texto": "  Avena fina ", "lista": "compras", "sucursal": "san-jorge", "origen": "telegram"})
    assert r.status_code == 201
    item = r.json()["item"]
    assert (item["texto"], item["lista"], item["sucursal"], item["origen"]) == ("Avena fina", "compras", "san-jorge", "telegram")


def test_texto_vacio_422():
    assert post({"texto": "   "}).status_code == 422


def test_lista_invalida_422():
    assert post({"texto": "avena", "lista": "otra", "sucursal": "san-jorge"}).status_code == 422


def test_leer_y_cerrar():
    ids = [post({"texto": t}).json()["item"]["id"] for t in ("falta avena", "falta miel", "hay que pagar la luz")]
    r = client.get("/api/pendientes", params={"limite": 2}, headers={"X-Alexa-Token": TOKEN})
    assert r.status_code == 200 and len(r.json()["items"]) == 2 and r.json()["total"] == 3
    assert post({"quien": "telegram:Tati"}, ruta=f"/api/pendientes/{ids[0]}/hecho").json()["item"]["estado"] == "hecho"
    assert client.get("/api/pendientes", headers={"X-Alexa-Token": TOKEN}).json()["total"] == 2
    assert client.get("/api/pendientes", params={"lista": "pagos"}, headers={"X-Alexa-Token": TOKEN}).json()["total"] == 1
    assert post({"quien": "x"}, ruta="/api/pendientes/999/hecho").status_code == 404


def test_sin_token_401():
    assert client.post("/api/pendientes", json={"texto": "falta avena"}).status_code == 401
    assert post({"texto": "falta avena"}, token="otro").status_code == 401


def test_piloto_tambien_entra():
    r = client.get("/api/pendientes", headers={"X-BV-Token": "p" * 32})
    assert r.status_code == 200


def test_token_alexa_no_abre_otras_rutas():
    h = {"X-Alexa-Token": TOKEN}
    assert client.get("/orders?mode=weekly", headers=h, follow_redirects=False).status_code in (303, 401)
    assert client.get("/sync", headers=h, follow_redirects=False).status_code in (303, 401)


def test_token_vacio_no_abre(monkeypatch):
    monkeypatch.setattr(get_settings(), "alexa_token", "")
    assert post({"texto": "falta avena"}, token="").status_code == 401


def test_token_alexa_no_abre_prefijo_parecido():
    assert client.get("/api/pendientesX", headers={"X-Alexa-Token": TOKEN}).status_code == 401


def test_guarda_frase_original():
    item = post({"texto": "Pagar el gas del Trébol"}).json()["item"]
    assert item["frase"] == "Pagar el gas del Trébol"


def test_pagina_pendientes_con_sesion():
    from app.core.auth import COOKIE, make_cookie
    client.cookies.set(COOKIE, make_cookie(get_settings(), "buenavida"))
    try:
        r = client.get("/pendientes")
    finally:
        client.cookies.clear()
    assert r.status_code == 200
    assert 'id="pend-lista"' in r.text and 'id="pend-form"' in r.text
    assert 'href="/pendientes"' in r.text


def test_pagina_pendientes_no_abre_con_token_alexa():
    r = client.get("/pendientes", headers={"X-Alexa-Token": TOKEN}, follow_redirects=False)
    assert r.status_code == 303


def test_retiro_por_bot_queda_aparte():
    r = post({"texto": "2 yogures griegos", "lista": "retiros", "sucursal": "san-jorge", "origen": "telegram"})
    assert r.status_code == 201 and r.json()["item"]["lista"] == "retiros"
    h = {"X-Alexa-Token": TOKEN}
    assert client.get("/api/pendientes", headers=h).json()["total"] == 0
    assert client.get("/api/pendientes?lista=retiros", headers=h).json()["total"] == 1


def test_vencido_con_quien_y_fecha():
    r = post({"texto": "2 budines de banana", "lista": "vencidos", "sucursal": "san-jorge", "origen": "telegram",
              "quien": "Tati", "fecha": "2026-12-10"})
    item = r.json()["item"]
    assert r.status_code == 201 and (item["lista"], item["quien"], item["fecha"]) == ("vencidos", "Tati", "2026-12-10")
    h = {"X-Alexa-Token": TOKEN}
    assert client.get("/api/pendientes", headers=h).json()["total"] == 0
    assert client.get("/api/pendientes?lista=vencidos", headers=h).json()["total"] == 1
    assert post({"texto": "x", "lista": "vencidos", "sucursal": "san-jorge", "fecha": "ayer"}).status_code == 422


def test_editar():
    item = post({"texto": "2 yogures", "lista": "retiros", "sucursal": "san-jorge", "origen": "telegram"}).json()["item"]
    r = post({"texto": "3 yogures"}, ruta=f"/api/pendientes/{item['id']}/editar")
    assert r.status_code == 200 and r.json()["item"]["texto"] == "3 yogures" and r.json()["item"]["lista"] == "retiros"
    r = post({"lista": "vencidos", "fecha": "2026-12-10"}, ruta=f"/api/pendientes/{item['id']}/editar")
    assert (r.json()["item"]["lista"], r.json()["item"]["fecha"]) == ("vencidos", "2026-12-10")
    assert post({"texto": "  "}, ruta=f"/api/pendientes/{item['id']}/editar").status_code == 422
    assert post({"texto": "x"}, ruta="/api/pendientes/999/editar").status_code == 404


PRODUCTOS = [{"sku": "1", "nombre": "Poroto aduki x 500 g"}, {"sku": "2", "nombre": "Yogur griego natural"},
             {"sku": "3", "nombre": "Tarta de verdura"}, {"sku": "4", "nombre": "Avena arrollada"},
             {"sku": "5", "nombre": "Poroto negro x 500 g"}]


def test_buscar_productos_con_faltas(monkeypatch):
    from app.repositories import sheets_orders
    monkeypatch.setattr(sheets_orders, "list_product_names", lambda: PRODUCTOS)
    h = {"X-Alexa-Token": TOKEN}
    buscar = lambda q: client.get("/api/productos/buscar", params={"q": q}, headers=h).json()["items"]
    assert buscar("poroto a duki")[0]["nombre"] == "Poroto aduki x 500 g"
    assert buscar("yogures griegos")[0]["sku"] == "2"
    assert buscar("tarta de verduras")[0]["sku"] == "3"
    assert buscar("zzzz") == [] and buscar("") == []


def test_buscar_productos_si_la_planilla_falla(monkeypatch):
    from app.repositories import sheets_orders
    def falla():
        raise RuntimeError("sin credenciales")
    monkeypatch.setattr(sheets_orders, "list_product_names", falla)
    r = client.get("/api/productos/buscar", params={"q": "avena"}, headers={"X-Alexa-Token": TOKEN})
    assert r.status_code == 200 and r.json()["items"] == []


def test_token_alexa_solo_abre_el_buscador():
    h = {"X-Alexa-Token": TOKEN}
    assert client.get("/api/productos/buscarX", headers=h).status_code == 401
    assert client.get("/api/productos", headers=h).status_code == 401
    assert client.get("/api/productos/buscar", params={"q": "a"}).status_code == 401


def test_deshacer_no_cuenta_como_hecho():
    item = post({"texto": "1 budin", "lista": "vencidos", "sucursal": "san-jorge", "origen": "telegram"}).json()["item"]
    r = post({}, ruta=f"/api/pendientes/{item['id']}/deshacer")
    assert r.status_code == 200 and r.json()["item"]["estado"] == "anulado"
    h = {"X-Alexa-Token": TOKEN}
    for estado in ("abierto", "hecho"):
        assert client.get(f"/api/pendientes?lista=vencidos&estado={estado}", headers=h).json()["total"] == 0
    assert post({}, ruta="/api/pendientes/999/deshacer").status_code == 404


def test_buscar_devuelve_puntos(monkeypatch):
    from app.repositories import sheets_orders
    monkeypatch.setattr(sheets_orders, "list_product_names", lambda: PRODUCTOS)
    items = client.get("/api/productos/buscar", params={"q": "poroto a duki"}, headers={"X-Alexa-Token": TOKEN}).json()["items"]
    assert items[0]["puntos"] >= 1 and all(i["puntos"] < 1 for i in items[1:])


def test_revisar_producto():
    item = post({"texto": "2 Yogures", "lista": "retiros", "sucursal": "san-jorge", "origen": "telegram",
                 "revisar": True}).json()["item"]
    assert item["revisar"] == 1
    assert post({"texto": "a", "lista": "faltantes", "sucursal": "san-jorge"}).json()["item"]["revisar"] == 0
    r = post({"texto": "2 CHOPPED YOGUR GRIEGO 250G", "revisar": False}, ruta=f"/api/pendientes/{item['id']}/editar")
    assert r.json()["item"]["revisar"] == 0


@pytest.fixture
def sesion():
    from app.core.auth import COOKIE, make_cookie
    client.cookies.set(COOKIE, make_cookie(get_settings(), "buenavida"))
    yield
    client.cookies.clear()


def test_duenos_con_token_solo_leer():
    h = {"X-Alexa-Token": TOKEN}
    assert [d["nombre"] for d in client.get("/api/pendientes/duenos", headers=h).json()["items"]] == ["Tati", "Fran", "Mela"]
    assert post({"nombre": "Pedro", "sucursal": "el-trebol"}, ruta="/api/pendientes/duenos").status_code == 401
    assert client.delete("/api/pendientes/duenos/1", headers=h).status_code == 401
    assert post({"sku": "1", "nombre": "x"}, ruta="/api/pendientes/1/producto").status_code == 401
    assert client.get("/api/pendientes/duenos").status_code == 401


def test_duenos_api(sesion):
    nuevo = client.post("/api/pendientes/duenos", json={"nombre": " Pedro ", "sucursal": "el-trebol"})
    assert nuevo.status_code == 201 and nuevo.json()["item"]["nombre"] == "Pedro"
    assert client.post("/api/pendientes/duenos", json={"nombre": "  ", "sucursal": "el-trebol"}).status_code == 422
    assert client.delete(f"/api/pendientes/duenos/{nuevo.json()['item']['id']}").status_code == 200
    assert client.delete("/api/pendientes/duenos/999").status_code == 404


def test_elegir_producto_y_el_bot_lo_reconoce(monkeypatch, sesion):
    from app.repositories import sheets_orders
    monkeypatch.setattr(sheets_orders, "list_product_names", lambda: PRODUCTOS)
    item = client.post("/api/pendientes", json={"texto": "1 Poroto japones", "lista": "retiros", "sucursal": "san-jorge",
                                                "revisar": True}).json()["item"]
    assert client.post(f"/api/pendientes/{item['id']}/producto", json={"sku": " ", "nombre": "x"}).status_code == 422
    r = client.post(f"/api/pendientes/{item['id']}/producto", json={"sku": "1", "nombre": "Poroto aduki x 500 g"})
    assert r.status_code == 200 and (r.json()["item"]["sku"], r.json()["item"]["revisar"]) == ("1", 0)
    client.cookies.clear()
    h = {"X-Alexa-Token": TOKEN}
    # el bot busca lo que dijeron: le llega solo el aprendido (no duda)
    solo = client.get("/api/productos/buscar", params={"q": "poroto japones"}, headers=h).json()["items"]
    assert [(p["sku"], p.get("aprendido")) for p in solo] == [("1", True)]
    # el buscador de la pantalla: primero el aprendido, despues los demas para poder corregir
    todos = client.get("/api/productos/buscar", params={"q": "poroto", "todos": True}, headers=h).json()["items"]
    assert "1" in [p["sku"] for p in todos] and "5" in [p["sku"] for p in todos]
    assert post({"llevo": "Tati"}, ruta=f"/api/pendientes/{item['id']}/editar").json()["item"]["llevo"] == "Tati"


def test_el_bot_manda_sku_y_corrige():
    item = post({"texto": "1 YERBA AJEDREZ X100G", "lista": "retiros", "sucursal": "san-jorge", "origen": "telegram",
                 "quien": "Franco Perez", "llevo": "", "sku": "1651", "producto": "YERBA AJEDREZ X100G"}).json()["item"]
    assert (item["sku"], item["revisar"], item["llevo"]) == ("1651", 0, "")
    r = post({"texto": "1 Mate cocido", "sku": "", "producto": "", "revisar": True},
             ruta=f"/api/pendientes/{item['id']}/editar").json()["item"]
    assert (r["sku"], r["producto"], r["revisar"]) == ("", "", 1)
    viejo = post({"texto": "1 Yogur", "lista": "retiros", "sucursal": "san-jorge", "quien": "Francisco"}).json()["item"]
    assert viejo["llevo"] == "Fran"  # sin llevo (Alexa, bot viejo): como antes
