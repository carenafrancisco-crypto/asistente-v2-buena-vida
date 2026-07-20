"""Export del pedido a Excel. Formato portado verbatim desde generar_excel_pedido
de la desktop (app_buena_vida_v4_17.py). Solo cambia el destino: BytesIO en vez
de archivo en disco, y multi-proveedor se empaqueta en un zip.
"""
import io
import re
import zipfile
from collections import defaultdict

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side

from app.services.order_math import fmt_cant, limpiar


def _excel_pedido_bytes(proveedor: str, items: list[dict], localidad: str, fecha: str) -> bytes | None:
    wb = Workbook()
    ws = wb.active
    ws.title = "Pedido"

    verde_osc = "2D6A4F"; verde_med = "40916C"; amarillo = "FFF9C4"
    hdr_font = Font(name="Arial", bold=True, color="FFFFFF", size=11)
    hdr_fill = PatternFill("solid", fgColor=verde_osc)
    body_font = Font(name="Arial", size=10)
    center = Alignment(horizontal="center", vertical="center")
    left = Alignment(horizontal="left", vertical="center", wrap_text=True)
    thin = Side(style="thin", color="CCCCCC")
    border = Border(left=thin, right=thin, top=thin, bottom=thin)

    def cel(row, col, valor="", font=None, fill=None, align=None):
        c = ws.cell(row=row, column=col, value=valor)
        if font:
            c.font = font
        if fill:
            c.fill = fill
        if align:
            c.alignment = align
        c.border = border
        return c

    ws.merge_cells("A1:E1")
    c = ws["A1"]
    c.value = f"ORDEN DE COMPRA - BUENA VIDA {localidad.upper()}"
    c.font = Font(name="Arial", bold=True, size=13, color="FFFFFF")
    c.fill = PatternFill("solid", fgColor=verde_osc)
    c.alignment = center

    ws.merge_cells("A2:E2")
    c = ws["A2"]
    c.value = f"Proveedor: {proveedor}     |     Fecha: {fecha}     |     Contacto Tati: 3406457748"
    c.font = Font(name="Arial", size=10, color="FFFFFF")
    c.fill = PatternFill("solid", fgColor=verde_med)
    c.alignment = center

    ws.merge_cells("A3:E3")
    c = ws["A3"]
    c.value = "Por favor confirmar recepcion. Enviar la menor cantidad de bultos posible."
    c.font = Font(name="Arial", italic=True, size=9, color="555555")
    c.fill = PatternFill("solid", fgColor="F0F4F0")
    c.alignment = center

    for col, h in enumerate(["#", "Descripcion del producto", "Stock real", "Cantidad a pedir", "Observaciones"], 1):
        cel(4, col, h, font=hdr_font, fill=hdr_fill, align=center)

    ws.column_dimensions["A"].width = 5
    ws.column_dimensions["B"].width = 48
    ws.column_dimensions["C"].width = 14
    ws.column_dimensions["D"].width = 18
    ws.column_dimensions["E"].width = 30
    ws.row_dimensions[1].height = 22
    ws.row_dimensions[4].height = 18

    fila = 5; n = 0
    for item in items:
        frac = bool(item.get("es_frac", False))
        diferencia = item.get("diferencia", item.get("final_qty", item.get("suggested_qty", 0)))
        cant_val, cant_str = fmt_cant(diferencia, frac)
        if cant_val is None:
            continue
        n += 1
        display = limpiar(item["product"]) if frac else item["product"]
        real_str = f"{item['stock_real']:.1f} kg" if frac else f"{item['stock_real']:.0f}"
        bg = PatternFill("solid", fgColor="FFFFFF" if n % 2 == 0 else "F0F7F0")
        cel(fila, 1, n, font=body_font, fill=bg, align=center)
        cel(fila, 2, display, font=body_font, fill=bg, align=left)
        cel(fila, 3, real_str, font=Font(name="Arial", size=10, color="888888"), fill=bg, align=center)
        cel(fila, 4, cant_str, font=Font(name="Arial", size=10, bold=True, color=verde_osc), fill=bg, align=center)
        cel(fila, 5, "", font=body_font, fill=PatternFill("solid", fgColor=amarillo), align=left)
        ws.row_dimensions[fila].height = 16
        fila += 1

    if n == 0:
        return None

    fila += 1
    ws.merge_cells(f"A{fila}:E{fila}")
    c = ws.cell(row=fila, column=1,
                value="NOTA: Las cantidades pueden variar segun disponibilidad. "
                      "Avisar faltantes y fecha de entrega. "
                      "La columna 'Stock real' es de uso interno - borrar antes de enviar.")
    c.font = Font(name="Arial", italic=True, size=9, color="666666")
    c.alignment = Alignment(horizontal="left", wrap_text=True)
    ws.row_dimensions[fila].height = 28
    ws.freeze_panes = "A5"

    buffer = io.BytesIO()
    wb.save(buffer)
    return buffer.getvalue()


def _safe_name(nombre: str) -> str:
    return re.sub(r'[\\/*?:"<>|]', "_", str(nombre))


def build_orders_zip(review: dict, fecha: str) -> bytes:
    """Un Excel por proveedor, todo empaquetado en un zip (bytes)."""
    grupos: dict[str, list[dict]] = defaultdict(list)
    for item in review["items"]:
        grupos[item["supplier"]].append(item)

    localidad = review["location_label"]
    zip_buffer = io.BytesIO()
    with zipfile.ZipFile(zip_buffer, "w", zipfile.ZIP_DEFLATED) as zf:
        for proveedor, items in grupos.items():
            data = _excel_pedido_bytes(proveedor, items, localidad, fecha)
            if data is None:
                continue
            zf.writestr(f"PEDIDO - {_safe_name(proveedor)}.xlsx", data)
    return zip_buffer.getvalue()
