import io
import math
import re
import unicodedata
from decimal import Decimal

import httpx
from openpyxl import load_workbook


TAHONA_URL = "https://docs.google.com/spreadsheets/d/1iMgie9d-_IhnSMq6pz41KgzA7Udc5Vhl/export?format=xlsx"
RELLENO = {
    "de", "del", "la", "el", "los", "las", "con", "sin", "y", "en", "x",
    "por", "para", "a", "al", "unid", "un", "una", "gr", "g", "kg",
    "cc", "ml", "lt", "l",
}


def _columnas(proveedor: str) -> tuple[int, int, int, int, int]:
    if proveedor == "TAHONA":
        return 8, 1, 2, 3, 5
    if proveedor == "VITALIA":
        return 4, 2, 3, 4, 1
    raise ValueError(f"Proveedor desconocido: {proveedor}")


def _productos_hoja(hoja, proveedor: str) -> list[dict]:
    inicio, codigo_col, descripcion_col, presentacion_col, _ = _columnas(proveedor)
    precio_col = 4 if proveedor == "TAHONA" else 5
    productos = []
    for fila in range(inicio, hoja.max_row + 1):
        codigo = hoja.cell(fila, codigo_col).value
        descripcion = hoja.cell(fila, descripcion_col).value
        precio = hoja.cell(fila, precio_col).value
        if (codigo is None or not str(codigo).strip()
                or descripcion is None or not str(descripcion).strip()
                or isinstance(precio, bool) or not isinstance(precio, (int, float))):
            continue
        presentacion = hoja.cell(fila, presentacion_col).value
        productos.append({
            "codigo": str(codigo).strip(),
            "descripcion": str(descripcion).strip() if descripcion is not None else "",
            "presentacion": str(presentacion).strip() if presentacion is not None else "",
            "fila": fila,
        })
    return productos


def leer_productos(xlsx: bytes, proveedor: str) -> list[dict]:
    _columnas(proveedor)
    libro = load_workbook(io.BytesIO(xlsx), data_only=False)
    return _productos_hoja(libro.active, proveedor)


def _normalizar(texto: str) -> str:
    texto = unicodedata.normalize("NFKD", str(texto).lower())
    return "".join(c for c in texto if not unicodedata.combining(c))


def _palabras(texto: str) -> set[str]:
    return set(re.findall(r"[a-z]+", texto)) - RELLENO


def _medidas(texto: str) -> set[tuple[str, float]]:
    medidas = set()
    patron = r"(?<![a-z0-9])(?:x\s*)?(\d+(?:[.,]\d+)?)\s*(kg|grs?|g|cc|ml|lts?|l)\b"
    for numero, unidad in re.findall(patron, texto):
        valor = float(numero.replace(",", "."))
        tipo = "peso" if unidad in ("kg", "gr", "grs", "g") else "volumen"
        if unidad in ("kg", "l", "lt", "lts"):
            valor *= 1000
        medidas.add((tipo, valor))
    for numero in re.findall(r"(?<![a-z0-9])x\s*(\d+(?:[.,]\d+)?)\b", texto):
        medidas.add(("sin_unidad", float(numero.replace(",", "."))))
    return medidas


def sugerir(items: list[dict], productos: list[dict]) -> list[dict]:
    resultado = []
    for item in items:
        nombre = _normalizar(item["producto"])
        palabras = _palabras(nombre)
        medidas = _medidas(nombre)
        candidatos = []
        for producto in productos:
            descripcion = _normalizar(producto["descripcion"] + " " + producto["presentacion"])
            comunes = palabras & _palabras(descripcion)
            if len(comunes) < (1 if len(palabras) == 1 else 2):
                continue
            puntaje = 10 * len(comunes) + 20 * bool(medidas & _medidas(descripcion))
            candidatos.append({
                "codigo": producto["codigo"],
                "descripcion": producto["descripcion"],
                "presentacion": producto["presentacion"],
                "puntaje": puntaje,
            })
        candidatos.sort(key=lambda p: (-p["puntaje"], p["codigo"]))
        resultado.append({
            "sku": item["sku"],
            "producto": item["producto"],
            "candidatos": candidatos[:3],
        })
    return resultado


def llenar(xlsx: bytes, proveedor: str, items: list[dict], mapa: dict[str, str],
           cliente: str = "", fecha: str = "") -> dict:
    _, _, _, _, cantidad_col = _columnas(proveedor)
    libro = load_workbook(io.BytesIO(xlsx), data_only=False)
    hoja = libro.active
    filas = {producto["codigo"]: producto["fila"] for producto in _productos_hoja(hoja, proveedor)}
    cantidades = {}
    sin_mapa = []
    no_esta = []
    avisos = []

    for item in items:
        sku = item["sku"]
        if sku not in mapa:
            sin_mapa.append(item)
            continue
        codigo = str(mapa[sku])
        if codigo not in filas:
            no_esta.append(item)
            continue
        cantidad = item.get("cantidad")
        if (isinstance(cantidad, bool) or not isinstance(cantidad, (int, float, Decimal))
                or (isinstance(cantidad, float) and not math.isfinite(cantidad))
                or (isinstance(cantidad, Decimal) and not cantidad.is_finite())):
            avisos.append(f"{sku}: cantidad vacia o no numerica: revisar")
            continue
        if cantidad % 1:
            avisos.append(f"{sku}: va con decimales: revisar")
        if codigo in cantidades:
            avisos.append(f"{codigo}: dos items al mismo codigo; se suman cantidades")
        cantidades[codigo] = cantidades.get(codigo, 0) + cantidad

    cargados = []
    for codigo, cantidad in cantidades.items():
        fila = filas[codigo]
        hoja.cell(fila, cantidad_col).value = cantidad
        cargados.append({"codigo": codigo, "fila": fila, "cantidad": cantidad})

    if proveedor == "VITALIA":
        if cliente:
            hoja["C1"] = cliente
        if fecha:
            hoja["E1"] = fecha

    salida = io.BytesIO()
    libro.save(salida)
    return {"xlsx": salida.getvalue(), "cargados": cargados, "sin_mapa": sin_mapa,
            "no_esta": no_esta, "avisos": avisos}


def bajar_tahona() -> bytes:
    respuesta = httpx.get(TAHONA_URL, timeout=30)
    respuesta.raise_for_status()
    return respuesta.content
