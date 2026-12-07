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


def _excel_pedido_bytes(proveedor: str, items: list[dict], localidad: str, fecha: str,
                        con_stock: bool = False) -> bytes | None:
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

    ult = "E" if con_stock else "D"  # sin stock real el Excel tiene 4 columnas
    ws.merge_cells(f"A1:{ult}1")
    c = ws["A1"]
    c.value = f"ORDEN DE COMPRA - BUENA VIDA {localidad.upper()}"
    c.font = Font(name="Arial", bold=True, size=13, color="FFFFFF")
    c.fill = PatternFill("solid", fgColor=verde_osc)
    c.alignment = center

    ws.merge_cells(f"A2:{ult}2")
    c = ws["A2"]
    c.value = f"Proveedor: {proveedor}     |     Fecha: {fecha}     |     Contacto Tati: 3406457748"
    c.font = Font(name="Arial", size=10, color="FFFFFF")
    c.fill = PatternFill("solid", fgColor=verde_med)
    c.alignment = center

    ws.merge_cells(f"A3:{ult}3")
    c = ws["A3"]
    c.value = "Por favor confirmar recepcion. Enviar la menor cantidad de bultos posible."
    c.font = Font(name="Arial", italic=True, size=9, color="555555")
    c.fill = PatternFill("solid", fgColor="F0F4F0")
    c.alignment = center

    titulos = ["#", "Descripcion del producto"] + (["Stock real"] if con_stock else []) + ["Cantidad a pedir", "Observaciones"]
    for col, h in enumerate(titulos, 1):
        cel(4, col, h, font=hdr_font, fill=hdr_fill, align=center)

    ws.column_dimensions["A"].width = 5
    ws.column_dimensions["B"].width = 48
    for letra, ancho in zip("CDE", [14, 18, 30] if con_stock else [18, 30]):
        ws.column_dimensions[letra].width = ancho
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
        c_cant = 3
        if con_stock:
            cel(fila, 3, real_str, font=Font(name="Arial", size=10, color="888888"), fill=bg, align=center)
            c_cant = 4
        cel(fila, c_cant, cant_str, font=Font(name="Arial", size=10, bold=True, color=verde_osc), fill=bg, align=center)
        cel(fila, c_cant + 1, "", font=body_font, fill=PatternFill("solid", fgColor=amarillo), align=left)
        ws.row_dimensions[fila].height = 16
        fila += 1

    if n == 0:
        return None

    fila += 1
    ws.merge_cells(f"A{fila}:{ult}{fila}")
    c = ws.cell(row=fila, column=1,
                value="NOTA: Las cantidades pueden variar segun disponibilidad. "
                      "Avisar faltantes y fecha de entrega."
                      + (" La columna 'Stock real' es de uso interno - borrar antes de enviar." if con_stock else ""))
    c.font = Font(name="Arial", italic=True, size=9, color="666666")
    c.alignment = Alignment(horizontal="left", wrap_text=True)
    ws.row_dimensions[fila].height = 28
    ws.freeze_panes = "A5"

    buffer = io.BytesIO()
    wb.save(buffer)
    return buffer.getvalue()


def _nota_control_bytes(alertas: dict, localidad: str, fecha: str, semana) -> bytes | None:
    """Port fiel de generar_nota_control de la desktop: productos que no entran al
    pedido por datos incompletos. Solo en el pedido semanal."""
    sin_p = alertas.get("sin_proveedor") or []
    pnr = alertas.get("prov_no_reg") or []
    sin_si = alertas.get("sin_stock_ideal") or []
    if not sin_p and not pnr and not sin_si:
        return None

    wb = Workbook()
    ws = wb.active
    ws.title = "Control"
    ws["A1"] = "NOTA DE CONTROL - PRODUCTOS INCOMPLETOS"
    ws["A2"] = f"Localidad: {localidad} | Semana: {semana} | Fecha: {fecha}"
    fila = 4

    def seccion(titulo, items, doble=False):
        nonlocal fila
        if not items:
            return
        ws[f"A{fila}"] = titulo
        fila += 1
        for it in items:
            ws[f"A{fila}"] = f"- {it[0]} -> proveedor '{it[1]}'" if doble else f"- {it}"
            fila += 1
        fila += 1

    seccion("Sin proveedor:", sin_p)
    seccion("Proveedor no registrado:", pnr, doble=True)
    seccion(f"Sin stock ideal ({localidad}):", sin_si)
    ws[f"A{fila}"] = "Corregir en la app o en la hoja Stock y volver a cargar."

    buffer = io.BytesIO()
    wb.save(buffer)
    return buffer.getvalue()


def _safe_name(nombre: str) -> str:
    return re.sub(r'[\\/*?:"<>|]', "_", str(nombre))


def build_orders_zip(review: dict, fecha: str, con_stock: bool = False) -> bytes:
    """Un Excel por proveedor, todo empaquetado en un zip (bytes)."""
    grupos: dict[str, list[dict]] = defaultdict(list)
    for item in review["items"]:
        grupos[item["supplier"]].append(item)

    localidad = review["location_label"]
    zip_buffer = io.BytesIO()
    with zipfile.ZipFile(zip_buffer, "w", zipfile.ZIP_DEFLATED) as zf:
        for proveedor, items in grupos.items():
            data = _excel_pedido_bytes(proveedor, items, localidad, fecha, con_stock)
            if data is None:
                continue
            zf.writestr(f"PEDIDO - {_safe_name(proveedor)}.xlsx", data)
        # Igual que la desktop: el semanal lleva la NOTA DE CONTROL si hubo algo para pedir.
        if review.get("mode") == "weekly" and review.get("alertas") and review["items"]:
            nota = _nota_control_bytes(review["alertas"], localidad, fecha, review.get("week", ""))
            if nota is not None:
                zf.writestr("NOTA DE CONTROL.xlsx", nota)
    return zip_buffer.getvalue()
