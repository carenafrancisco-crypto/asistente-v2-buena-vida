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
