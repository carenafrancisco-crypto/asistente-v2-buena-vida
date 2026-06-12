#!/usr/bin/env python3
"""
Lee un Excel de pedido generado por Buena Vida y lo convierte a JSON.

No usa librerias externas: abre el .xlsx como ZIP y lee el XML interno.
Uso:
  python scripts/leer_pedido_excel.py "C:\\ruta\\PEDIDO - PEPINO.xlsx" --output datos/pedido_pepino.json
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET


NS = {
    "a": "http://schemas.openxmlformats.org/spreadsheetml/2006/main",
    "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships",
}


def column_from_cell_ref(cell_ref: str) -> str:
    return "".join(ch for ch in cell_ref if ch.isalpha())


def read_xml(zip_file: zipfile.ZipFile, name: str) -> ET.Element:
    return ET.fromstring(zip_file.read(name))


def read_shared_strings(zip_file: zipfile.ZipFile) -> list[str]:
    if "xl/sharedStrings.xml" not in zip_file.namelist():
        return []

    root = read_xml(zip_file, "xl/sharedStrings.xml")
    values: list[str] = []
    for item in root.findall("a:si", NS):
        text_parts = [node.text or "" for node in item.findall(".//a:t", NS)]
        values.append("".join(text_parts))
    return values


def first_sheet_path(zip_file: zipfile.ZipFile) -> str:
    workbook = read_xml(zip_file, "xl/workbook.xml")
    rels = read_xml(zip_file, "xl/_rels/workbook.xml.rels")
    rel_by_id = {rel.attrib["Id"]: rel.attrib["Target"] for rel in rels}

    first_sheet = workbook.find("a:sheets/a:sheet", NS)
    if first_sheet is None:
        raise ValueError("El archivo no contiene hojas.")

    rel_id = first_sheet.attrib[f"{{{NS['r']}}}id"]
    target = rel_by_id[rel_id].lstrip("/")
    if target.startswith("xl/"):
        return target
    return "xl/" + target


def cell_text(cell: ET.Element, shared_strings: list[str]) -> str:
    cell_type = cell.attrib.get("t")

    if cell_type == "inlineStr":
        return "".join(node.text or "" for node in cell.findall(".//a:t", NS)).strip()

    value_node = cell.find("a:v", NS)
    if value_node is None or value_node.text is None:
        return ""

    raw = value_node.text.strip()
    if cell_type == "s" and raw.isdigit():
        idx = int(raw)
        if idx < len(shared_strings):
            return shared_strings[idx].strip()

    return raw


def read_rows(path: Path) -> list[dict[str, str]]:
    with zipfile.ZipFile(path) as zip_file:
        shared_strings = read_shared_strings(zip_file)
        sheet = read_xml(zip_file, first_sheet_path(zip_file))

    rows: list[dict[str, str]] = []
    for row in sheet.findall("a:sheetData/a:row", NS):
        values: dict[str, str] = {}
        for cell in row.findall("a:c", NS):
            ref = cell.attrib.get("r", "")
            col = column_from_cell_ref(ref)
            values[col] = cell_text(cell, shared_strings)
        rows.append(values)
    return rows


def parse_header(text: str) -> dict[str, str]:
    proveedor = ""
    fecha = ""
    contacto = ""

    proveedor_match = re.search(r"Proveedor:\s*([^|]+?)(?:\s{2,}|\s*\|\s*|$)", text, re.I)
    fecha_match = re.search(r"Fecha:\s*([^|]+?)(?:\s{2,}|\s*\|\s*|$)", text, re.I)
    contacto_match = re.search(r"Contacto\s*([^:|]+)?:\s*([^|]+)", text, re.I)

    if proveedor_match:
        proveedor = proveedor_match.group(1).strip()
    if fecha_match:
        fecha = fecha_match.group(1).strip()
    if contacto_match:
        contacto_nombre = (contacto_match.group(1) or "").strip()
        contacto_valor = contacto_match.group(2).strip()
        contacto = f"{contacto_nombre}: {contacto_valor}".strip(": ")

    return {"proveedor": proveedor, "fecha": fecha, "contacto": contacto}


def parse_quantity(raw: str) -> dict[str, object]:
    text = str(raw).strip()
    match = re.match(r"^([0-9]+(?:[.,][0-9]+)?)\s*(.*)$", text)
    if not match:
        return {"texto": text, "numero": None, "unidad": ""}

    number = float(match.group(1).replace(",", "."))
    unit = match.group(2).strip()
    if number.is_integer():
        number = int(number)
    return {"texto": text, "numero": number, "unidad": unit}


def parse_order(path: Path) -> dict[str, object]:
    rows = read_rows(path)
    metadata = {"proveedor": "", "fecha": "", "contacto": ""}

    for row in rows[:5]:
        merged_text = " | ".join(value for value in row.values() if value)
        if "Proveedor:" in merged_text:
            metadata = parse_header(merged_text)
            break

    header_index = None
    header_by_col: dict[str, str] = {}
    for idx, row in enumerate(rows):
        normalized_values = {col: value.lower() for col, value in row.items()}
        if any("descripcion del producto" in value for value in normalized_values.values()):
            header_index = idx
            header_by_col = normalized_values
            break

    if header_index is None:
        raise ValueError("No encontre la fila de encabezados del pedido.")

    product_col = next(col for col, value in header_by_col.items() if "descripcion" in value)
    stock_col = next((col for col, value in header_by_col.items() if "stock" in value), "")
    qty_col = next((col for col, value in header_by_col.items() if "cantidad" in value), "")
    obs_col = next((col for col, value in header_by_col.items() if "observaciones" in value), "")

    products = []
    for row in rows[header_index + 1 :]:
        first_text = (row.get("A") or "").strip()
        product_name = (row.get(product_col) or "").strip()
        quantity = (row.get(qty_col) or "").strip() if qty_col else ""

        if first_text.upper().startswith("NOTA:"):
            break
        if not product_name and not quantity:
            continue

        products.append(
            {
                "producto": product_name,
                "stock_real": (row.get(stock_col) or "").strip() if stock_col else "",
                "cantidad_a_pedir": parse_quantity(quantity),
                "observaciones": (row.get(obs_col) or "").strip() if obs_col else "",
            }
        )

    return {
        "archivo_origen": str(path),
        "proveedor": metadata["proveedor"],
        "fecha": metadata["fecha"],
        "contacto": metadata["contacto"],
        "productos": products,
    }


def order_to_panel_text(order: dict[str, object]) -> str:
    products = order.get("productos", [])
    lines = []
    if isinstance(products, list):
        for item in products:
            if not isinstance(item, dict):
                continue
            quantity = item.get("cantidad_a_pedir", "")
            if isinstance(quantity, dict):
                quantity_text = str(quantity.get("texto", "")).strip()
            else:
                quantity_text = str(quantity).strip()
            product = str(item.get("producto", "")).strip()
            if product:
                lines.append(f"{product} | {quantity_text}")
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description="Convierte un pedido .xlsx de Buena Vida a JSON.")
    parser.add_argument("xlsx", type=Path, help="Ruta del archivo .xlsx")
    parser.add_argument("--output", "-o", type=Path, help="Ruta de salida JSON")
    parser.add_argument("--panel-output", type=Path, help="Ruta de salida TXT para pegar en el panel del asistente")
    args = parser.parse_args()

    order = parse_order(args.xlsx)
    output = json.dumps(order, ensure_ascii=False, indent=2)

    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(output + "\n", encoding="utf-8")
    else:
        print(output)

    if args.panel_output:
        args.panel_output.parent.mkdir(parents=True, exist_ok=True)
        args.panel_output.write_text(order_to_panel_text(order) + "\n", encoding="utf-8")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
