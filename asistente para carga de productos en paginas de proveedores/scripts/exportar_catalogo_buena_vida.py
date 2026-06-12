#!/usr/bin/env python3
"""
Exporta el catalogo interno Buena Vida desde el Excel usado por el generador local.

Lee principalmente la hoja "Stock":
- Producto
- CODIGO
- Proveedor
- Proveedor 2
- Stock Ideal San Jorge
- Stock Ideal El Trebol

Uso:
  python scripts/exportar_catalogo_buena_vida.py "C:\\ruta\\stock.xlsx" --output datos/catalogo_buena_vida.json
"""

from __future__ import annotations

import argparse
import json
import re
import unicodedata
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET


NS = {
    "a": "http://schemas.openxmlformats.org/spreadsheetml/2006/main",
    "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships",
}


def canon(value: str) -> str:
    text = str(value or "").strip().upper()
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii")
    text = re.sub(r"[^A-Z0-9]+", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def col_from_ref(ref: str) -> str:
    return "".join(ch for ch in ref if ch.isalpha())


def read_xml(zip_file: zipfile.ZipFile, name: str) -> ET.Element:
    return ET.fromstring(zip_file.read(name))


def shared_strings(zip_file: zipfile.ZipFile) -> list[str]:
    if "xl/sharedStrings.xml" not in zip_file.namelist():
        return []
    root = read_xml(zip_file, "xl/sharedStrings.xml")
    values = []
    for item in root.findall("a:si", NS):
        values.append("".join(node.text or "" for node in item.findall(".//a:t", NS)))
    return values


def sheet_paths(zip_file: zipfile.ZipFile) -> dict[str, str]:
    workbook = read_xml(zip_file, "xl/workbook.xml")
    rels = read_xml(zip_file, "xl/_rels/workbook.xml.rels")
    rel_by_id = {rel.attrib["Id"]: rel.attrib["Target"] for rel in rels}

    paths = {}
    for sheet in workbook.findall("a:sheets/a:sheet", NS):
        rel_id = sheet.attrib[f"{{{NS['r']}}}id"]
        target = rel_by_id[rel_id].lstrip("/")
        paths[sheet.attrib["name"]] = target if target.startswith("xl/") else f"xl/{target}"
    return paths


def cell_value(cell: ET.Element, strings: list[str]) -> str:
    cell_type = cell.attrib.get("t")
    if cell_type == "inlineStr":
        return "".join(node.text or "" for node in cell.findall(".//a:t", NS)).strip()

    value = cell.find("a:v", NS)
    if value is None or value.text is None:
        return ""

    raw = value.text.strip()
    if cell_type == "s" and raw.isdigit():
        idx = int(raw)
        return strings[idx].strip() if idx < len(strings) else raw
    return raw


def read_sheet(path: Path, sheet_name: str) -> list[dict[str, str]]:
    with zipfile.ZipFile(path) as zip_file:
        strings = shared_strings(zip_file)
        paths = sheet_paths(zip_file)
        if sheet_name not in paths:
            raise ValueError(f"No existe la hoja {sheet_name!r}.")
        root = read_xml(zip_file, paths[sheet_name])

    raw_rows: list[dict[str, str]] = []
    for row in root.findall("a:sheetData/a:row", NS):
        values = {}
        for cell in row.findall("a:c", NS):
            values[col_from_ref(cell.attrib.get("r", ""))] = cell_value(cell, strings)
        raw_rows.append(values)

    header_row_index = None
    headers_by_col: dict[str, str] = {}
    for idx, row in enumerate(raw_rows[:15]):
        row_canon = {col: canon(value) for col, value in row.items()}
        if "PRODUCTO" in row_canon.values() and any("PROVEEDOR" == value for value in row_canon.values()):
            header_row_index = idx
            headers_by_col = {col: value for col, value in row.items()}
            break

    if header_row_index is None:
        raise ValueError(f"No encontre encabezados en la hoja {sheet_name!r}.")

    rows = []
    for raw in raw_rows[header_row_index + 1 :]:
        item = {}
        for col, header in headers_by_col.items():
            name = str(header).strip()
            if name:
                item[name] = raw.get(col, "").strip()
        if any(str(value).strip() for value in item.values()):
            rows.append(item)
    return rows


def find_field(row: dict[str, str], options: list[str]) -> str:
    by_canon = {canon(key): value for key, value in row.items()}
    for option in options:
        value = by_canon.get(canon(option))
        if value is not None:
            return value
    return ""


def to_number(value: str) -> float:
    text = str(value or "").strip().replace(",", ".")
    try:
        return float(text)
    except ValueError:
        return 0.0


def export_catalog(path: Path) -> dict[str, object]:
    stock_rows = read_sheet(path, "Stock")
    products = []
    for row in stock_rows:
        product = find_field(row, ["Producto"])
        code = find_field(row, ["CODIGO", "CÓDIGO", "Codigo"])
        if not product:
            continue
        products.append(
            {
                "producto": product,
                "codigo": code,
                "proveedor": find_field(row, ["Proveedor"]),
                "proveedor_2": find_field(row, ["Proveedor 2"]),
                "stock_ideal_san_jorge": to_number(find_field(row, ["Stock Ideal San Jorge"])),
                "stock_ideal_el_trebol": to_number(find_field(row, ["Stock Ideal El Trebol"])),
            }
        )
    return {
        "origen": str(path),
        "cantidad": len(products),
        "productos": products,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Exporta catalogo interno Buena Vida desde stock.xlsx")
    parser.add_argument("xlsx", type=Path)
    parser.add_argument("--output", "-o", type=Path, required=True)
    args = parser.parse_args()

    payload = export_catalog(args.xlsx)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Productos Buena Vida exportados: {payload['cantidad']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

