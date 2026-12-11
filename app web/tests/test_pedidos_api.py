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


BORR = {"location": "san-jorge", "week": 2, "stock_fecha": "2026-12-14 05:04", "notas": {"TAHONA": "pan para 3 semanas"},
        "items": [{"supplier": "TAHONA", "product": "Pan", "sku": "1", "qty": 4, "motivo": "vende 2 por semana", "duda": "tamano?"}],
        "resumen": {"texto": "Repase San Jorge.", "salteados": [{"proveedor": "PEPINO", "porque": "pedido el 01/12"}],
                    "preguntas": ["Seguimos sin alfajores?"]}}


def test_asistente_resumen_y_preparados():
    h = {"X-BV-Token": PILOTO}
    assert client.post("/api/pedidos/borradores", json=BORR, headers=h).status_code == 201
    d = client.get("/api/pedidos/asistente?sucursal=san-jorge", headers=h).json()
    assert d["resumen"]["texto"] == "Repase San Jorge."
    assert d["resumen"]["salteados"] == [{"proveedor": "PEPINO", "porque": "pedido el 01/12"}]
    assert d["resumen"]["preguntas"] == ["Seguimos sin alfajores?"]
    assert [p["proveedor"] for p in d["preparados"]] == ["TAHONA"]
    assert d["preparados"][0]["items"][0]["duda"] == "tamano?"
    # Tati genera: sigue en la lista como "ya generado", no desaparece
    sesion()
    client.post("/api/pedidos/generados", json=BODY)
    d = client.get("/api/pedidos/asistente?sucursal=san-jorge").json()
    assert d["preparados"][0]["estado"] == "reemplazado" and d["preparados"][0]["generado_estado"] == "generado"
    assert client.get("/api/pedidos/asistente?sucursal=el-trebol").json() == {"resumen": None, "preparados": [], "notas": []}


def test_solo_resumen_y_salteado_por_tati():
    sesion()
    client.post("/api/pedidos/generados", json=BODY)
    client.cookies.clear()
    h = {"X-BV-Token": PILOTO}
    r = client.post("/api/pedidos/borradores", json={**BORR, "resumen": {"texto": "x", "salteados": []}}, headers=h)
    assert r.json()["salteados"][0]["proveedor"] == "TAHONA"
    sal = client.get("/api/pedidos/asistente?sucursal=san-jorge", headers=h).json()["resumen"]["salteados"]
    assert sal == [{"proveedor": "TAHONA", "porque": "ya lo generaste vos"}]
    r = client.post("/api/pedidos/borradores", json={"location": "el-trebol", "resumen": {"texto": "nada esta semana"}}, headers=h)
    assert r.status_code == 201
    assert client.get("/api/pedidos/asistente?sucursal=el-trebol", headers=h).json()["resumen"]["texto"] == "nada esta semana"


def test_notas_de_tati_sobreviven_borrador_nuevo():
    sesion()
    r = client.post("/api/pedidos/notas", json={"sucursal": "san-jorge", "proveedor": "tahona ", "texto": "el pan integral no"})
    assert r.status_code == 200 and r.json()["nota"]["proveedor"] == "TAHONA" and r.json()["nota"]["por"] == "tati"
    client.cookies.clear()
    h = {"X-BV-Token": PILOTO}
    client.post("/api/pedidos/borradores", json=BORR, headers=h)
    client.post("/api/pedidos/borradores", json=BORR, headers=h)
    notas = client.get("/api/pedidos/notas?sucursal=san-jorge", headers=h).json()["notas"]
    assert [(n["proveedor"], n["texto"]) for n in notas] == [("TAHONA", "el pan integral no")]
    assert len(client.get("/api/pedidos/asistente?sucursal=san-jorge", headers=h).json()["preparados"]) == 1
    sesion()
    client.post("/api/pedidos/notas", json={"sucursal": "san-jorge", "proveedor": "TAHONA", "texto": "  "})
    assert client.get("/api/pedidos/notas").json()["notas"] == []


def test_piloto_no_escribe_notas():
    h = {"X-BV-Token": PILOTO}
    r = client.post("/api/pedidos/notas", json={"sucursal": "san-jorge", "proveedor": "X", "texto": "y"}, headers=h)
    assert r.status_code in (401, 403)
    assert client.get("/api/pedidos/notas").status_code == 401  # sin sesion ni token


def test_nota_muy_larga_rechazada():
    sesion()
    r = client.post("/api/pedidos/notas", json={"sucursal": "san-jorge", "proveedor": "X", "texto": "a" * 1001})
    assert r.status_code == 422


def test_pagina_asistente():
    sesion()
    r = client.get("/asistente")
    assert r.status_code == 200 and "asistente.js" in r.text
    client.cookies.clear()
    assert client.get("/asistente", follow_redirects=False).status_code == 303


def test_frescos_leer_con_token_cambiar_solo_con_sesion():
    h = {"x-bv-token": PILOTO}
    fichas = client.get("/api/frescos", headers=h).json()["fichas"]
    assert {f["proveedor"] for f in fichas} == {"BUVAS", "NATURALMENTE"}
    nueva = {"proveedor": "ALVARO ARTESANAL", "dias_pide": [0, 1, 2, 3, 6], "hora_limite": "12:00", "dias_llega": [], "dura_dias": 4}
    assert client.post("/api/frescos", json=nueva, headers=h).status_code == 401
    assert client.post("/api/frescos/sacar", json={"proveedor": "BUVAS"}, headers=h).status_code == 401
    assert client.post("/api/frescos", json=nueva).status_code == 401
    sesion()
    f = client.post("/api/frescos", json=nueva).json()["ficha"]
    assert (f["dias_pide"], f["hora_limite"], f["dura_dias"], f["por"]) == ("0,1,2,3,6", "12:00", 4, "tati")
    assert client.post("/api/frescos", json=nueva | {"hora_limite": "a la tarde"}).status_code == 422
    assert client.post("/api/frescos/sacar", json={"proveedor": "buvas"}).json() == {"sacado": True}
    d = client.get("/api/frescos").json()
    assert {f["proveedor"] for f in d["fichas"]} == {"ALVARO ARTESANAL", "NATURALMENTE"}
    assert d["historial"][0]["proveedor"] == "BUVAS" and d["historial"][0]["despues"] is None
