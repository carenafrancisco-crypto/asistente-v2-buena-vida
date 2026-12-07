import io

from openpyxl import Workbook

from app.services.planillas.llenar import leer_productos


def plantilla(proveedor):
    libro = Workbook()
    hoja = libro.active
    if proveedor == "TAHONA":
        hoja.title = "Worksheet"
        for columna, titulo in enumerate(("Codigo", "Descripcion", "Peso", "Precio", "Cantidad", "Total"), 1):
            hoja.cell(5, columna, titulo)
        hoja["B7"] = "GALLETITAS DULCES"
        hoja["A8"] = "0044"
        hoja["B8"] = "Murke coco"
        hoja["C8"] = "250 g"
        hoja["D8"] = 10
        hoja["F8"] = "=D8*E8"
        hoja["H8"] = "=SUM(F8:F9)"
        hoja["B9"] = "OTRA SECCION"
        hoja["A10"] = "0130"
        hoja["B10"] = "Pan integral"
        hoja["C10"] = "1kg"
        hoja["D10"] = 7
        hoja["F10"] = "=D10*E10"
    else:
        hoja["C1"] = "INGRESE SU NOMBRE AQUI"
        hoja["D1"] = "Fecha Pedido"
        for columna, titulo in enumerate(("Cantidad", "Codigo", "Descripcion", "Presentacion", "Precio Unidad", "Total"), 1):
            hoja.cell(3, columna, titulo)
        hoja["C4"] = "IKEY - ..."
        hoja["B5"] = "0044"
        hoja["C5"] = "Murke coco"
        hoja["D5"] = "250 g"
        hoja["E5"] = 10
        hoja["F5"] = "=A5*E5"
        hoja["B6"] = "0130"
        hoja["C6"] = "Pan integral"
        hoja["D6"] = "1kg"
        hoja["E6"] = 7
        hoja["F6"] = "=A6*E6"
    salida = io.BytesIO()
    libro.save(salida)
    return salida.getvalue()


def test_leer_productos_salta_secciones_y_mantiene_ceros():
    for proveedor, filas in (("TAHONA", [8, 10]), ("VITALIA", [5, 6])):
        productos = leer_productos(plantilla(proveedor), proveedor)
        assert [p["codigo"] for p in productos] == ["0044", "0130"]
        assert [p["fila"] for p in productos] == filas
        assert productos[0]["presentacion"] == "250 g"


def test_leer_productos_rechaza_proveedor_desconocido():
    import pytest

    with pytest.raises(ValueError):
        leer_productos(plantilla("TAHONA"), "OTRO")
