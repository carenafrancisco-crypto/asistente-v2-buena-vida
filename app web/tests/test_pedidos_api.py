import pytest
from fastapi.testclient import TestClient

from app.core.auth import COOKIE, _serializer
from app.core.config import get_settings
from app.main import app

PILOTO = "p" * 32
client = TestClient(app)


@pytest.fixture(autouse=True)
def servidor(monkeypatch, tmp_path):
    s = get_settings()
    monkeypatch.setattr(s, "auth_enabled", True)
    monkeypatch.setattr(s, "auth_session_secret", "x" * 32)
    monkeypatch.setattr(s, "auth_pilot_token", PILOTO)
    monkeypatch.setattr(s, "alexa_token", "a" * 32)
    monkeypatch.setattr(s, "data_dir", str(tmp_path))
    client.cookies.clear()


def sesion(usuario="tati"):
    client.cookies.set(COOKIE, _serializer(get_settings()).dumps({"u": usuario}))


BODY = {"mode": "weekly", "location": "san-jorge", "week": 2, "stock_fecha": "2026-12-07 05:04",
        "items": [{"supplier": "TAHONA", "product": "Pan", "sku": "1", "qty": 2, "original_qty": 3, "alt_supplier": "PEPINO"}]}


def test_ciclo_completo_con_sesion():
    sesion()
    r = client.post("/api/pedidos/generados", json=BODY)
    assert r.status_code == 201
    p = r.json()["pedidos"][0]
    assert p["creado_por"] == "tati"
    assert client.post(f"/api/pedidos/{p['id']}/mandado").json()["pedido"]["estado"] == "mandado"
    r = client.post(f"/api/pedidos/{p['id']}/llego", json={"faltaron": [p["items"][0]["id"]]})
    assert r.json()["pedido"]["estado"] == "llego" and len(r.json()["pendientes"]) == 1
    assert client.get("/api/pedidos/faltaron?sucursal=san-jorge").json()["items"][0]["producto"] == "Pan"
    assert client.get("/api/pendientes?sucursal=san-jorge").json()["total"] == 1


def test_piloto_puede_leer_pero_no_marcar():
    sesion()
    p = client.post("/api/pedidos/generados", json=BODY).json()["pedidos"][0]
    client.cookies.clear()
    h = {"X-BV-Token": PILOTO}
    assert client.get("/api/pedidos", headers=h).status_code == 200
    assert client.post(f"/api/pedidos/{p['id']}/mandado", headers=h).status_code in (401, 403)
    assert client.post("/api/pedidos/generados", json=BODY, headers=h).status_code in (401, 403)


def test_alexa_no_entra():
    assert client.get("/api/pedidos", headers={"X-Alexa-Token": "a" * 32}).status_code == 401


def test_no_existe_404():
    sesion()
    assert client.post("/api/pedidos/999/mandado").status_code == 404


def test_pagina():
    sesion()
    r = client.get("/pedidos")
    assert r.status_code == 200 and "Pedidos en camino" in r.text


def test_doble_llego_devuelve_conflicto():
    sesion()
    p = client.post("/api/pedidos/generados", json=BODY).json()["pedidos"][0]
    client.post(f"/api/pedidos/{p['id']}/mandado")
    assert client.post(f"/api/pedidos/{p['id']}/llego", json={"faltaron": []}).status_code == 200
    r = client.post(f"/api/pedidos/{p['id']}/llego", json={"faltaron": [p["items"][0]["id"]]})
    assert r.status_code == 409
    assert client.post(f"/api/pedidos/{p['id']}/mandado").status_code == 409
    assert client.post("/api/pedidos/999/llego", json={"faltaron": []}).status_code == 404


BORRADOR = {"location": "san-jorge", "week": 2, "stock_fecha": "2026-12-14 05:04", "notas": {"TAHONA": "pedir martes"},
            "items": [{"supplier": "TAHONA", "product": "Pan", "sku": "1", "qty": 4, "motivo": "se vende 2 por semana"},
                      {"supplier": "VITALIA", "product": "Tahini", "sku": "9", "qty": 0, "duda": "lo sigue trayendo?"}]}


def test_piloto_deja_borrador_y_no_puede_mas_que_eso():
    h = {"X-BV-Token": PILOTO}
    r = client.post("/api/pedidos/borradores", json=BORRADOR, headers=h)
    assert r.status_code == 201 and r.json()["salteados"] == []
    pedidos = client.get("/api/pedidos/borradores?sucursal=san-jorge", headers=h).json()["pedidos"]
    assert [(p["proveedor"], p["origen"]) for p in pedidos] == [("TAHONA", "piloto"), ("VITALIA", "piloto")]
    pid = pedidos[0]["id"]
    for ruta in (f"/api/pedidos/{pid}/mandado", f"/api/pedidos/{pid}/descartar", f"/api/pedidos/{pid}/llego"):
        assert client.post(ruta, json={}, headers=h).status_code == 401
    assert client.post("/api/pedidos/generados", json=BODY, headers=h).status_code == 401
    assert client.post("/api/pedidos/borradores/x", json=BORRADOR, headers=h).status_code == 401


def test_borrador_no_pisa_lo_generado_por_tati():
    sesion()
    client.post("/api/pedidos/generados", json=BODY)
    client.cookies.clear()
    r = client.post("/api/pedidos/borradores", json=BORRADOR, headers={"X-BV-Token": PILOTO}).json()
    assert r["salteados"] == [{"proveedor": "TAHONA", "estado": "generado"}]
    assert [p["proveedor"] for p in r["pedidos"]] == ["VITALIA"]


def test_sin_token_ni_sesion_no_sube():
    assert client.post("/api/pedidos/borradores", json=BORRADOR).status_code == 401
    assert client.post("/api/pedidos/borradores", json=BORRADOR, headers={"X-Alexa-Token": "a" * 32}).status_code == 401
