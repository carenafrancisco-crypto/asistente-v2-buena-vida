"""Control rapido de stock. Port fiel de _obtener_control_stock_df de la desktop.
Solo lectura: muestreo de productos prioritarios para revisar en gondola/deposito.
"""
import pandas as pd

from app.core.config import get_settings
from app.core.google_sheets import read_sheet_as_dataframe
from app.services.order_math import buscar_columna


LOCATIONS = {
    "san-jorge": "San Jorge",
    "el-trebol": "El Trebol",
}

SHEET_STOCK_REAL = "Stock real y codigos de product"
SHEET_STOCK = "Stock"


def _read(worksheet: str) -> pd.DataFrame:
    settings = get_settings()
    return read_sheet_as_dataframe(
        spreadsheet_id=settings.google_spreadsheet_id,
        worksheet_name=worksheet,
        credentials_path=settings.google_credentials_path,
    )


def build_control_df(localidad: str, cantidad: int) -> pd.DataFrame:
    sr = _read(SHEET_STOCK_REAL)
    si = _read(SHEET_STOCK)

    col_cod_sr = buscar_columna(sr, ["CODIGO", "Codigo Producto", "Codigo"])
    col_cod_si = buscar_columna(si, ["CODIGO", "Codigo Producto", "Codigo"])
    col_prod = buscar_columna(si, ["Producto"])
    col_prov = buscar_columna(si, ["Proveedor"])
    col_sr = buscar_columna(sr, [f"Stock Real {localidad}", "Stock Real"])
    col_ideal = buscar_columna(si, [f"Stock Ideal {localidad}"])

    if not col_cod_sr or not col_cod_si:
        raise ValueError("Falta la columna de codigo para hacer el control rapido.")
    if not col_prod or not col_prov:
        raise ValueError("La hoja Stock no tiene Producto o Proveedor.")
    if not col_sr:
        raise ValueError(f"No existe la columna de stock real para {localidad}.")
    if not col_ideal:
        raise ValueError(f"No existe la columna de stock ideal para {localidad}.")

    def limpiar_cod(serie):
        return serie.astype(str).str.strip()

    base = si[[col_prod, col_cod_si, col_prov, col_ideal]].copy()
    base.columns = ["Producto", "CODIGO", "Proveedor", "Stock Ideal"]
    base["CODIGO"] = limpiar_cod(base["CODIGO"])
    base["Proveedor"] = base["Proveedor"].fillna("").astype(str).str.strip()
    base["Stock Ideal"] = pd.to_numeric(
        base["Stock Ideal"].astype(str).str.replace(",", ".", regex=False),
        errors="coerce",
    ).fillna(0)
    base = base[(base["Proveedor"] != "") & (base["Stock Ideal"] > 0)].copy()

    real = sr[[col_cod_sr, col_sr]].copy()
    real.columns = ["CODIGO", "Stock Sistema"]
    real["CODIGO"] = limpiar_cod(real["CODIGO"])
    real["Stock Sistema"] = pd.to_numeric(
        real["Stock Sistema"].astype(str).str.replace(",", ".", regex=False),
        errors="coerce",
    ).fillna(0)

    df = base.merge(real, on="CODIGO", how="left")
    df["Stock Sistema"] = df["Stock Sistema"].fillna(0)
    df["Ratio"] = df["Stock Sistema"] / df["Stock Ideal"].replace(0, pd.NA)

    def prioridad(row):
        if float(row["Stock Sistema"]) <= 0:
            return "Critico"
        ratio = row["Ratio"]
        if pd.isna(ratio) or float(ratio) <= 0.25:
            return "Atencion"
        return "Control"

    orden = {"Critico": 0, "Atencion": 1, "Control": 2}
    df["Prioridad"] = df.apply(prioridad, axis=1)
    df["Orden"] = df["Prioridad"].map(orden)
    df = df.sort_values(
        ["Orden", "Ratio", "Stock Ideal", "Producto"],
        ascending=[True, True, False, True],
    ).head(int(cantidad)).reset_index(drop=True)
    return df[["CODIGO", "Producto", "Proveedor", "Stock Sistema", "Stock Ideal", "Prioridad"]]


def build_stock_control(location: str, cantidad: int) -> dict:
    safe_location = location if location in LOCATIONS else "san-jorge"
    localidad = LOCATIONS[safe_location]
    df = build_control_df(localidad, cantidad)
    items = []
    for _, row in df.iterrows():
        items.append({
            "sku": str(row["CODIGO"]),
            "product": str(row["Producto"]),
            "supplier": str(row["Proveedor"]),
            "stock_system": float(row["Stock Sistema"]),
            "stock_ideal": float(row["Stock Ideal"]),
            "priority": str(row["Prioridad"]),
        })
    return {
        "location": safe_location,
        "location_label": localidad,
        "cantidad": int(cantidad),
        "items": items,
    }
