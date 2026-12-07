from vista import AYUDA, ERROR_API, PRIVADO, confirmado, elegir_correccion, elegir_sucursal, inicio, pendientes


ITEM = {"id": 7, "texto": "avena", "lista": "faltantes", "sucursal": "san-jorge", "estado": "abierto"}


def test_ayuda_tres_lineas_y_boton():
    texto, botones = inicio()
    assert texto == AYUDA and len(texto.splitlines()) == 3
    assert botones == [[("Ver pendientes", "lista")]]
    assert PRIVADO == "Este bot es privado."
    assert "Proba de nuevo" in ERROR_API


def test_confirmar_nuevo_y_repetido_tienen_botones_para_corregir():
    texto, botones = confirmado({"item": ITEM, "nuevo": True})
    assert texto == "Anotado en Faltantes - San Jorge: avena"
    assert botones[0] == [("Cambiar lista", "cl:7"), ("Cambiar sucursal", "cs:7")]
    repetido, botones2 = confirmado({"item": ITEM, "nuevo": False})
    assert repetido == "Eso ya estaba anotado."
    assert botones2 == botones


def test_elegir_sucursal_y_correcciones():
    _, botones = elegir_sucursal()
    assert [valor for fila in botones for _, valor in fila] == ["ver:san-jorge", "ver:el-trebol", "ver:ambas"]
    assert ("Compras", "l:7:compras") in elegir_correccion(7, "lista")[1][1]
    assert ("El Tr\u00e9bol", "s:7:el-trebol") in elegir_correccion(7, "sucursal")[1][1]


def test_pendientes_agrupados_y_boton_hecho_por_item():
    datos = {"items": [ITEM, {"id": 8, "texto": "pagar la luz", "lista": "pagos", "sucursal": "el-trebol"}], "total": 2}
    texto, botones = pendientes(datos, "ambas")
    assert texto.index("Faltantes:") < texto.index("Pagos:")
    assert "avena (San Jorge)" in texto
    assert "pagar la luz (El Tr\u00e9bol)" in texto
    assert ("Hecho: avena", "h:7:ambas") in botones[0]
    assert ("Corregir", "c:7") in botones[0]
    assert ("Hecho: pagar la luz", "h:8:ambas") in botones[1]
    vacio, _ = pendientes({"items": [], "total": 0}, "san-jorge")
    assert vacio == "No hay pendientes en San Jorge."


def test_lista_de_50_cabe_en_el_mensaje_y_botones():
    items = [{**ITEM, "id": n, "texto": "avena " * 30} for n in range(50)]
    texto, botones = pendientes({"items": items, "total": 50}, "san-jorge")
    assert len(texto) <= 4096
    assert sum(map(len, botones)) <= 100
