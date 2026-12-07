import io

from openpyxl import load_workbook


def _columnas(proveedor: str) -> tuple[int, int, int, int, int]:
    if proveedor == "TAHONA":
        return 8, 1, 2, 3, 5
    if proveedor == "VITALIA":
        return 4, 2, 3, 4, 1
    raise ValueError(f"Proveedor desconocido: {proveedor}")


def _productos_hoja(hoja, proveedor: str) -> list[dict]:
    inicio, codigo_col, descripcion_col, presentacion_col, _ = _columnas(proveedor)
    productos = []
    for fila in range(inicio, hoja.max_row + 1):
        codigo = hoja.cell(fila, codigo_col).value
        if codigo is None or not str(codigo).strip():
            continue
        descripcion = hoja.cell(fila, descripcion_col).value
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
