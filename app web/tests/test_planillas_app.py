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
