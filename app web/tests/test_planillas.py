import io

import httpx
from openpyxl import Workbook, load_workbook

from app.services.planillas.llenar import TAHONA_URL, _medidas, bajar_tahona, leer_productos, llenar, sugerir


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
        hoja["A11"] = "PANIFICADOS"
        hoja["A12"] = "0999"
        hoja["B12"] = "Sin precio"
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
        hoja["B7"] = "IKEY - ..."
        hoja["B8"] = "0999"
        hoja["C8"] = "Sin precio"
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


def test_sugerir_compara_sin_acentos_y_premia_peso():
    productos = leer_productos(plantilla("TAHONA"), "TAHONA")
    productos.extend([
        {"codigo": "0200", "descripcion": "Murke coco", "presentacion": "500 g"},
        {"codigo": "0300", "descripcion": "Murke coco", "presentacion": "1 kg"},
        {"codigo": "0400", "descripcion": "Murke coco", "presentacion": "2 kg"},
        {"codigo": "0500", "descripcion": "Aceite de coco", "presentacion": "360 cc"},
    ])
    resultado = sugerir([
        {"sku": "M1", "producto": "MURKE COCO 250 GR", "cantidad": 2},
        {"sku": "M2", "producto": "PAN INTEGRAL 1kg", "cantidad": 1},
        {"sku": "M3", "producto": "Aceite de c\xf3co 360cc", "cantidad": 1},
    ], productos)
    assert resultado[0]["candidatos"][0]["codigo"] == "0044"
    assert resultado[0]["candidatos"][0]["puntaje"] > resultado[0]["candidatos"][1]["puntaje"]
    assert len(resultado[0]["candidatos"]) == 3
    assert resultado[1]["candidatos"][0]["codigo"] == "0130"
    assert resultado[2]["candidatos"][0]["codigo"] == "0500"


def test_sugerir_no_acepta_coincidencias_superficiales():
    productos = [
        {"codigo": "01", "descripcion": "Harina de Vino - suplementos antioxidantes", "presentacion": ""},
        {"codigo": "02", "descripcion": "Aceite de oliva", "presentacion": "500cc"},
        {"codigo": "03", "descripcion": "Patagonia - Copos de maiz con azucar", "presentacion": ""},
        {"codigo": "04", "descripcion": "Aldana - Alfajor santafesino", "presentacion": ""},
    ]
    nombres = [
        "AMOLA HARINA DE ARVEJA GERMINADA",
        "ANAHATA TOMATE TRITURADO ORGANICO 500CC",
        "BROCAL ARANDANOS CON AZUCAR",
        "ALDANA TRIANGULITOS",
    ]
    items = [{"sku": str(i), "producto": nombre} for i, nombre in enumerate(nombres)]
    assert all(not r["candidatos"] for r in sugerir(items, productos))


def test_sugerir_admite_un_nombre_con_una_sola_palabra_util():
    productos = [{"codigo": "05", "descripcion": "Avena fina", "presentacion": "500 g"}]
    resultado = sugerir([{"sku": "A", "producto": "AVENA"}], productos)
    assert resultado[0]["candidatos"][0]["codigo"] == "05"


def test_sugerir_reconoce_medidas_pegadas_a_x():
    productos = [
        {"codigo": "A", "descripcion": "Aldana - Bizcochitos dulces", "presentacion": "160 g"},
        {"codigo": "B", "descripcion": "Aldana - Alfajor santafesino", "presentacion": "6 x 50 g"},
        {"codigo": "C", "descripcion": "Aldana - Pan rallado", "presentacion": "380 g"},
        {"codigo": "D", "descripcion": "Aldana - Bizcochitos dulces", "presentacion": "500 g"},
        {"codigo": "E", "descripcion": "Aldana - Pan rallado", "presentacion": "500 g"},
    ]
    items = [
        {"sku": "1", "producto": "ALDANA BIZCOCHITOS DULCES X160GR"},
        {"sku": "2", "producto": "ALDANA PAN RALLADO X 380GR"},
    ]
    sugerencias = sugerir(items, productos)
    assert sugerencias[0]["candidatos"][0]["codigo"] == "A"
    assert sugerencias[1]["candidatos"][0]["codigo"] == "C"


def test_medidas_con_y_sin_unidad():
    assert ("peso", 160) in _medidas("x160grs")
    assert ("peso", 1500) in _medidas("1,5 kg")
    assert ("volumen", 500) in _medidas("500cc")
    assert ("volumen", 1000) in _medidas("1 lt")
    assert ("sin_unidad", 100) in _medidas("x100")
    assert not (_medidas("x100") & _medidas("100 g"))


def verificar_solo_celdas(xlsx_original, xlsx_nuevo, cambios):
    antes = load_workbook(io.BytesIO(xlsx_original), data_only=False).active
    despues = load_workbook(io.BytesIO(xlsx_nuevo), data_only=False).active
    assert antes.title == despues.title
    for fila in antes:
        for celda in fila:
            nueva = despues[celda.coordinate]
            if celda.coordinate not in cambios:
                assert nueva.value == celda.value, celda.coordinate
            assert nueva.style_id == celda.style_id, celda.coordinate
    assert antes.column_dimensions["A"].width == despues.column_dimensions["A"].width
    assert antes.column_dimensions["E"].width == despues.column_dimensions["E"].width
    return despues


def test_llenar_tahona_solo_toca_cantidad_y_preserva_formulas():
    original = plantilla("TAHONA")
    item = {"sku": "DUX-44", "producto": "Murke", "cantidad": 3}
    resultado = llenar(original, "TAHONA", [item], {"DUX-44": "0044"})
    hoja = verificar_solo_celdas(original, resultado["xlsx"], {"E8"})
    assert hoja["E8"].value == 3
    assert hoja["F8"].value == "=D8*E8"
    assert hoja["H8"].value == "=SUM(F8:F9)"
    assert resultado["cargados"] == [{"codigo": "0044", "fila": 8, "cantidad": 3}]
    assert resultado["avisos"] == []


def test_llenar_deja_sin_mapa_y_codigo_ausente():
    original = plantilla("TAHONA")
    sin = {"sku": "SIN", "producto": "Sin mapa", "cantidad": 1}
    ausente = {"sku": "VIEJO", "producto": "Eliminado", "cantidad": 1}
    resultado = llenar(original, "TAHONA", [sin, ausente], {"VIEJO": "0999"})
    verificar_solo_celdas(original, resultado["xlsx"], set())
    assert resultado["cargados"] == []
    assert resultado["sin_mapa"] == [sin]
    assert resultado["no_esta"] == [ausente]


def test_llenar_suma_items_y_avisa_decimales():
    original = plantilla("TAHONA")
    items = [
        {"sku": "UNO", "producto": "Murke 1", "cantidad": 0.5},
        {"sku": "DOS", "producto": "Murke 2", "cantidad": 2},
    ]
    resultado = llenar(original, "TAHONA", items, {"UNO": "0044", "DOS": "0044"})
    hoja = verificar_solo_celdas(original, resultado["xlsx"], {"E8"})
    assert hoja["E8"].value == 2.5
    assert resultado["cargados"] == [{"codigo": "0044", "fila": 8, "cantidad": 2.5}]
    assert any("va con decimales: revisar" in aviso for aviso in resultado["avisos"])
    assert any("se suman cantidades" in aviso for aviso in resultado["avisos"])


def test_llenar_omite_cantidades_invalidas_sin_perder_las_validas():
    original = plantilla("TAHONA")
    invalidos = [None, "", "dos", True, float("nan")]
    items = [{"sku": f"MAL-{n}", "producto": "Murke", "cantidad": cantidad}
             for n, cantidad in enumerate(invalidos)]
    items.append({"sku": "BIEN", "producto": "Pan integral", "cantidad": 2})
    mapa = {item["sku"]: "0044" for item in items}
    mapa["BIEN"] = "0130"
    resultado = llenar(original, "TAHONA", items, mapa)
    hoja = verificar_solo_celdas(original, resultado["xlsx"], {"E10"})
    assert hoja["E8"].value is None and hoja["E10"].value == 2
    assert resultado["cargados"] == [{"codigo": "0130", "fila": 10, "cantidad": 2}]
    assert len(resultado["avisos"]) == len(invalidos)


def test_llenar_vitalia_cliente_fecha_y_cantidad():
    original = plantilla("VITALIA")
    items = [{"sku": "DUX-44", "producto": "Murke", "cantidad": 4}]
    resultado = llenar(original, "VITALIA", items, {"DUX-44": "0044"}, "Buena Vida", "2026-12-07")
    hoja = verificar_solo_celdas(original, resultado["xlsx"], {"A5", "C1", "E1"})
    assert (hoja["A5"].value, hoja["C1"].value, hoja["E1"].value) == (4, "Buena Vida", "2026-12-07")
    assert hoja["F5"].value == "=A5*E5"


def test_bajar_tahona_sin_internet(monkeypatch):
    llamadas = []

    def fake_get(url, timeout):
        llamadas.append((url, timeout))
        return httpx.Response(200, content=b"xlsx", request=httpx.Request("GET", url))

    monkeypatch.setattr(httpx, "get", fake_get)
    assert bajar_tahona() == b"xlsx"
    assert llamadas == [(TAHONA_URL, 30)]
