import io

import openpyxl
import pytest

from app.core.config import get_settings
from app.services.planillas import plantillas


@pytest.fixture(autouse=True)
def base_temporal(monkeypatch, tmp_path):
    monkeypatch.setattr(get_settings(), "data_dir", str(tmp_path))


def tahona_xlsx(n=60) -> bytes:
    wb = openpyxl.Workbook()
    ws = wb.active
    ws["A1"] = "Tahona Distribuidora"
    for col, t in enumerate(["Codigo", "Descripcion", "Peso", "Precio", "Cantidad", "Total"], 1):
        ws.cell(5, col, t)
    ws["A6"] = "PRODUCTOS COMUNES"
    ws["A7"] = "GALLETITAS DULCES"
    for i in range(n):
        f = 8 + i
        ws.cell(f, 1, f"{i:04d}")
        ws.cell(f, 2, f"Marca{i} - Producto {i}")
        ws.cell(f, 3, "250 g")
        ws.cell(f, 4, 1000 + i)
        ws.cell(f, 6, f"=D{f}*E{f}")
    b = io.BytesIO()
    wb.save(b)
    return b.getvalue()


def test_guardar_y_leer_plantilla():
    assert plantillas.info("TAHONA") == {"hay": False, "fecha": ""}
    assert plantillas.guardar("TAHONA", tahona_xlsx()) == 60
    assert plantillas.info("TAHONA")["hay"] and plantillas.leer("TAHONA") == tahona_xlsx()


def test_no_pisa_con_un_archivo_que_no_es_la_planilla():
    plantillas.guardar("TAHONA", tahona_xlsx())
    with pytest.raises(ValueError):
        plantillas.guardar("TAHONA", tahona_xlsx(n=3))
    with pytest.raises(ValueError):
        plantillas.guardar("TAHONA", b"no soy un excel")
    assert plantillas.leer("TAHONA") == tahona_xlsx()


# ---- pantalla de unir (API) ----
from fastapi.testclient import TestClient  # noqa: E402

from app.api import planillas as api  # noqa: E402
from app.core.auth import COOKIE, _serializer  # noqa: E402
from app.main import app  # noqa: E402
from app.services import pedidos_store as store  # noqa: E402

PILOTO = "p" * 32
client = TestClient(app)
NUESTROS = [{"sku": "S1", "producto": "MARCA1 PRODUCTO 1 X250GR", "cantidad": 0},
            {"sku": "S2", "producto": "OTRA COSA", "cantidad": 0}]


@pytest.fixture
def servidor(monkeypatch):
    s = get_settings()
    monkeypatch.setattr(s, "auth_enabled", True)
    monkeypatch.setattr(s, "auth_session_secret", "x" * 32)
    monkeypatch.setattr(s, "auth_pilot_token", PILOTO)
    monkeypatch.setattr(api, "nuestros", lambda prov: [dict(i) for i in NUESTROS])
    client.cookies.clear()
    plantillas.guardar("TAHONA", tahona_xlsx())


def sesion():
    client.cookies.set(COOKIE, _serializer(get_settings()).dumps({"u": "tati"}))


def test_estado_unir_y_cambiar(servidor):
    sesion()
    d = client.get("/api/planillas/TAHONA").json()
    assert d["total"] == 2 and len(d["faltan"]) == 2 and len(d["productos"]) == 60
    assert client.post("/api/planillas/TAHONA/unir", json={"sku": "S1", "codigo": "0001", "descripcion": "x"}).status_code == 200
    assert client.post("/api/planillas/TAHONA/unir", json={"sku": "S2", "codigo": ""}).status_code == 200  # no esta
    d = client.get("/api/planillas/TAHONA").json()
    assert d["faltan"] == [] and [u["codigo"] for u in d["unidos"]] == ["0001", ""]
    assert store.codigos_planilla("TAHONA")["S1"]["confirmado_por"] == "tati"
    client.post("/api/planillas/TAHONA/olvidar", json={"sku": "S1"})
    assert [f["sku"] for f in client.get("/api/planillas/TAHONA").json()["faltan"]] == ["S1"]


def test_codigo_que_no_esta_en_la_planilla(servidor):
    sesion()
    assert client.post("/api/planillas/TAHONA/unir", json={"sku": "S1", "codigo": "9999"}).status_code == 400


def test_piloto_no_une_ni_sube(servidor):
    h = {"X-BV-Token": PILOTO}
    assert client.get("/api/planillas/TAHONA", headers=h).status_code == 200
    assert client.post("/api/planillas/TAHONA/unir", json={"sku": "S1", "codigo": "0001"}, headers=h).status_code == 403
    assert client.post("/api/planillas/VITALIA/plantilla", files={"archivo": ("v.xlsx", b"x")}, headers=h).status_code == 403
    assert client.get("/api/planillas/OTRO").status_code in (401, 422)


def test_subir_archivo_malo_no_pisa(servidor):
    sesion()
    r = client.post("/api/planillas/TAHONA/plantilla", files={"archivo": ("t.xlsx", b"nada")})
    assert r.status_code == 400 and "Excel" in r.json()["detail"]
    assert plantillas.leer("TAHONA") == tahona_xlsx()
    assert client.get("/planillas").status_code == 200
