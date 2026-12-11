from vista import AYUDA, ERROR_API, PRIVADO, confirmado, elegir_correccion, elegir_sucursal, inicio, pendientes


ITEM = {"id": 7, "texto": "avena", "lista": "faltantes", "sucursal": "san-jorge", "estado": "abierto"}


def test_ayuda_y_cuatro_botones():
    texto, botones = inicio()
    assert texto == AYUDA and len(texto.splitlines()) == 2
    assert [b for fila in botones for _, b in fila] == ["m:retiro", "m:vencido", "m:faltante", "lista"]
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
    assert ("Hecho: avena", "h:7:ambas:0") in botones[0]
    assert ("Corregir", "c:7") in botones[0]
    assert ("Hecho: pagar la luz", "h:8:ambas:0") in botones[1]
    vacio, _ = pendientes({"items": [], "total": 0}, "san-jorge")
    assert vacio == "No hay pendientes en San Jorge."


def test_lista_grande_en_paginas_de_40():
    items = [{**ITEM, "id": n, "texto": "avena " * 30} for n in range(90)]
    texto, botones = pendientes({"items": items[:40], "total": 90}, "san-jorge")
    assert len(texto) <= 4096
    assert sum(map(len, botones)) <= 82
    assert ("Ver mas", "ver:san-jorge:1") in botones[-2]
    texto2, botones2 = pendientes({"items": items[:80], "total": 90}, "san-jorge", pagina=1)
    assert ("Hecho: avena avena avena avena avena", "h:40:san-jorge:1") in botones2[0]
    assert ("Ver mas", "ver:san-jorge:2") in botones2[-2]
    _, botones3 = pendientes({"items": items, "total": 90}, "san-jorge", pagina=2)
    assert len(botones3) == 11
    assert all(valor != "ver:san-jorge:3" for fila in botones3 for _, valor in fila)
