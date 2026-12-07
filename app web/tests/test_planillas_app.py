import io

import openpyxl
import pytest

from app.core.config import get_settings
from app.services.planillas import plantillas


@pytest.fixture(autouse=True)
def base_temporal(monkeypatch, tmp_path):
    monkeypatch.setattr(get_settings(), "data_dir", str(tmp_path))

    def sin_internet(prov):
        raise OSError("sin internet en las pruebas")

    monkeypatch.setattr(plantillas, "actualizar", sin_internet)


_CACHE: dict[int, bytes] = {}


def tahona_xlsx(n=60) -> bytes:
    """Siempre los mismos bytes para el mismo n (el Excel guarda la hora: armarlo dos veces da archivos distintos)."""
    if n not in _CACHE:
        _CACHE[n] = _armar(n)
    return _CACHE[n]


def _armar(n: int) -> bytes:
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
    assert client.post("/api/planillas/TAHONA/unir", json={"sku": "S1", "codigo": "0001"}, headers=h).status_code in (401, 403)
    assert client.post("/api/planillas/VITALIA/plantilla", files={"archivo": ("v.xlsx", b"x")}, headers=h).status_code in (401, 403)
    assert client.get("/api/planillas/OTRO").status_code in (401, 422)


def test_subir_archivo_malo_no_pisa(servidor):
    sesion()
    r = client.post("/api/planillas/TAHONA/plantilla", files={"archivo": ("t.xlsx", b"nada")})
    assert r.status_code == 400 and "Excel" in r.json()["detail"]
    assert plantillas.leer("TAHONA") == tahona_xlsx()
    assert client.get("/planillas").status_code == 200


# ---- planilla en el zip del pedido ----
import zipfile  # noqa: E402

from app.services.planillas import pedido  # noqa: E402


def _zip(**archivos) -> bytes:
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        for n, d in archivos.items():
            z.writestr(n, d)
    return b.getvalue()


PAYLOAD = {"location": "san-jorge", "items": [
    {"supplier": "TAHONA", "product": "Producto 1", "sku": "S1", "qty": 3},
    {"supplier": "TAHONA", "product": "Producto 2", "sku": "S2", "qty": 1},
    {"supplier": "OTRO", "product": "Nada", "sku": "S9", "qty": 5}]}


def test_suma_planilla_sin_tocar_el_excel_de_siempre():
    plantillas.guardar("TAHONA", tahona_xlsx())
    store.unir_planilla("TAHONA", "S1", "0001", "Marca1 - Producto 1", "tati")
    original = _zip(**{"PEDIDO - TAHONA.xlsx": b"excel de siempre"})
    nuevo, aviso = pedido.sumar(original, PAYLOAD)
    z = zipfile.ZipFile(io.BytesIO(nuevo))
    assert z.read("PEDIDO - TAHONA.xlsx") == b"excel de siempre"
    ws = openpyxl.load_workbook(io.BytesIO(z.read("PLANILLA TAHONA - para mandar.xlsx"))).active
    assert ws["E9"].value == 3 and ws["F9"].value == "=D9*E9"
    assert "1 de 2 productos no se cargaron" in aviso


def test_sin_planilla_avisa_y_no_cambia_nada():
    original = _zip(**{"PEDIDO - TAHONA.xlsx": b"x"})
    nuevo, aviso = pedido.sumar(original, PAYLOAD)
    assert nuevo == original and "todavia no hay planilla" in aviso
    assert pedido.sumar(original, {"items": [{"supplier": "OTRO", "product": "x", "qty": 1}]}) == (original, "")


def test_si_la_planilla_falla_sale_el_zip_de_siempre(monkeypatch):
    s = get_settings()
    monkeypatch.setattr(s, "auth_enabled", False)

    def explota(*a, **k):
        raise RuntimeError("boom")

    monkeypatch.setattr(pedido, "sumar", explota)
    r = client.post("/orders/export", json={"mode": "extraordinary", "location": "san-jorge", "week": 1,
                                            "items": [{"supplier": "TAHONA", "product": "Pan", "sku": "S1", "qty": 2}]})
    assert r.status_code == 200 and "Excel de siempre" in r.headers["X-Planillas"]
    assert zipfile.ZipFile(io.BytesIO(r.content)).namelist() == ["PEDIDO - TAHONA.xlsx"]


def test_ia_propone_tati_confirma_con_un_boton(servidor):
    h = {"X-BV-Token": PILOTO}  # el piloto propone
    r = client.post("/api/planillas/TAHONA/propuestas", headers=h, json={"quien": "claude", "propuestas": [
        {"sku": "S1", "codigo": "0001", "descripcion": "Marca1 - Producto 1"},
        {"sku": "S2", "codigo": "0002", "descripcion": "Marca2", "duda": "no se si es el mismo sabor"}]})
    assert r.json()["guardadas"] == 2
    assert client.post("/api/planillas/TAHONA/propuestas", headers=h,
                       json={"propuestas": [{"sku": "S1", "codigo": "9999"}]}).status_code == 400
    assert client.post("/api/planillas/TAHONA/confirmar", headers=h).status_code in (401, 403)  # el piloto no confirma
    sesion()
    d = client.get("/api/planillas/TAHONA").json()
    assert [p["sku"] for p in d["propuestos"]] == ["S1"] and [p["sku"] for p in d["dudas"]] == ["S2"]
    assert d["dudas"][0]["candidatos"][0] == {"codigo": "0002", "descripcion": "Marca2 - Producto 2", "presentacion": "250 g", "ia": True}
    assert d["unidos"] == [] and d["faltan"] == []
    assert client.post("/api/planillas/TAHONA/confirmar").json()["confirmados"] == 1
    d = client.get("/api/planillas/TAHONA").json()
    assert [u["sku"] for u in d["unidos"]] == ["S1"] and len(d["dudas"]) == 1


def test_factor_kilos_a_bolsas():
    plantillas.guardar("TAHONA", tahona_xlsx())
    store.proponer_planilla("TAHONA", [{"sku": "S1", "codigo": "0001", "factor": 2, "duda": "bolsas de 500 g"}], "claude")
    store.unir_planilla("TAHONA", "S1", "0001", "Marca1", "tati")  # elige lo mismo que la IA: queda el factor
    assert store.codigos_planilla("TAHONA")["S1"]["factor"] == 2
    nuevo, _ = pedido.sumar(_zip(**{"PEDIDO - TAHONA.xlsx": b"x"}),
                            {"location": "san-jorge", "items": [{"supplier": "TAHONA", "product": "P1", "sku": "S1", "qty": 1.5}]})
    ws = openpyxl.load_workbook(io.BytesIO(zipfile.ZipFile(io.BytesIO(nuevo)).read("PLANILLA TAHONA - para mandar.xlsx"))).active
    assert ws["E9"].value == 3
    store.unir_planilla("TAHONA", "S1", "0002", "otro", "tati")  # elige otro: factor 1
    assert store.codigos_planilla("TAHONA")["S1"]["factor"] == 1


def test_cada_pedido_baja_la_planilla_de_tahona_del_dia(monkeypatch):
    plantillas.guardar("TAHONA", tahona_xlsx(60))
    store.unir_planilla("TAHONA", "S1", "0001", "Marca1 - Producto 1", "tati")
    bajadas = []
    monkeypatch.setattr(plantillas, "actualizar", lambda prov: bajadas.append(prov) or plantillas.guardar(prov, tahona_xlsx(61)))
    nuevo, _ = pedido.sumar(_zip(**{"PEDIDO - TAHONA.xlsx": b"x"}), PAYLOAD)
    assert bajadas == ["TAHONA"]
    assert "PLANILLA TAHONA - para mandar.xlsx" in zipfile.ZipFile(io.BytesIO(nuevo)).namelist()
