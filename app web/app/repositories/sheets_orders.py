"""Camino 'desde Sheets' para pedidos. Lee la MISMA Google Sheet que la desktop.

Solo lectura: no escribe nada en la Sheet (Milestone 1). La desktop sigue siendo
la unica que la modifica. Logica portada fiel desde cargar_datos /
cargar_pedido_extraordinario de app_buena_vida_v4_17.py.
"""
import pandas as pd

from app.core.config import get_settings
from app.core.google_sheets import read_sheet_as_dataframe
from app.services.order_math import (
    asegurar_columna_codigo,
    buscar_columna,
    es_frac,
    fmt_cant,
    normalizar_proveedor,
    norm_cod,
    parse_semanas,
)


LOCATIONS = {
    "san-jorge": "San Jorge",
    "el-trebol": "El Trebol",
}

SHEET_STOCK_REAL = "Stock real y codigos de product"
SHEET_STOCK = "Stock"
SHEET_PROVEEDORES = "proveedores datos"


def _read(worksheet: str) -> pd.DataFrame:
    settings = get_settings()
    return read_sheet_as_dataframe(
        spreadsheet_id=settings.google_spreadsheet_id,
        worksheet_name=worksheet,
        credentials_path=settings.google_credentials_path,
    )


def _to_num(serie: pd.Series) -> pd.Series:
    return pd.to_numeric(
        serie.astype(str).str.replace(",", ".", regex=False),
        errors="coerce",
    )


def _cargar_df(localidad: str, semana: int, umbral: float):
    """Replica cargar_datos: devuelve df con Diferencia, Es_Frac, hab_p1/p2."""
    sr = asegurar_columna_codigo(_read(SHEET_STOCK_REAL))
    si = asegurar_columna_codigo(_read(SHEET_STOCK))
    prov = _read(SHEET_PROVEEDORES)

    sr["CODIGO"] = norm_cod(sr["CODIGO"])
    si["CODIGO"] = norm_cod(si["CODIGO"])

    col_sr = f"Stock Real {localidad}"
    if col_sr not in sr.columns:
        col_sr = "Stock Real" if "Stock Real" in sr.columns else (sr.columns[2] if len(sr.columns) > 2 else None)
        if col_sr is None:
            raise ValueError("No se encontro columna de Stock Real en la hoja.")
    sr[col_sr] = _to_num(sr[col_sr]).fillna(0).clip(lower=0)
    stock_real = sr[["CODIGO", col_sr]].rename(columns={col_sr: "Stock Real"}).copy()

    mapa_costo = {}
    if "Costo Dux" in sr.columns:
        sr["Costo Dux"] = _to_num(sr["Costo Dux"]).fillna(0)
        mapa_costo = dict(zip(sr["CODIGO"], sr["Costo Dux"]))

    col_ideal = f"Stock Ideal {localidad}"
    if col_ideal not in si.columns:
        raise ValueError(f"No existe la columna '{col_ideal}' en la hoja Stock.")

    cols = ["Producto", "CODIGO", "Proveedor"]
    if "Proveedor 2" in si.columns:
        cols.append("Proveedor 2")
    cols.append(col_ideal)

    df = si[cols].copy()
    df.rename(columns={col_ideal: "Stock Ideal"}, inplace=True)
    # Igual que la desktop: to_numeric pelado (sin coma->punto) para Stock Ideal.
    df["Stock Ideal"] = pd.to_numeric(df["Stock Ideal"], errors="coerce").fillna(0)
    df = pd.merge(df, stock_real, on="CODIGO", how="left")
    df["Stock Real"] = df["Stock Real"].fillna(0)

    df["Es_Frac"] = df["Producto"].apply(es_frac)
    df["Stock Real"] = df["Stock Real"].astype(float)
    df["Stock Ideal"] = df["Stock Ideal"].astype(float)
    df.loc[df["Es_Frac"], "Stock Real"] = df.loc[df["Es_Frac"], "Stock Real"] / 10
    df.loc[df["Es_Frac"], "Stock Ideal"] = df.loc[df["Es_Frac"], "Stock Ideal"] / 10

    df = df[(df["Stock Ideal"] > 0)
            & ((df["Stock Ideal"] == 1) | (df["Stock Real"] <= df["Stock Ideal"] * umbral))].copy()
    df["Diferencia"] = df["Stock Ideal"] - df["Stock Real"]
    df = df[df["Diferencia"] > 0].copy()
    df["Costo"] = df["CODIGO"].map(mapa_costo).fillna(0)

    col_prov = buscar_columna(prov, ["Proveedor"]) or "Proveedor"
    col_sem = buscar_columna(prov, ["semana"]) or "semana"
    prov_clave = prov[col_prov].fillna("").astype(str).map(normalizar_proveedor)
    mapa_sem = dict(zip(prov_clave, prov[col_sem].apply(parse_semanas)))

    df["Proveedor2"] = df["Proveedor 2"].fillna("").astype(str) if "Proveedor 2" in df.columns else ""
    df["sem_p1"] = df["Proveedor"].apply(lambda p: mapa_sem.get(normalizar_proveedor(p), []))
    df["sem_p2"] = df["Proveedor2"].apply(lambda p: mapa_sem.get(normalizar_proveedor(p), []))
    df["hab_p1"] = df["sem_p1"].apply(lambda s: semana in s)
    df["hab_p2"] = df["sem_p2"].apply(lambda s: semana in s)
    return df


def _cargar_extra_df(localidad: str, semana: int, umbral: float):
    """Replica cargar_pedido_extraordinario_v2: urgencias fuera de la semana.

    Diferencia clave con el semanal: aplica mask_completo (solo proveedor
    registrado + stock ideal valido > 0) ANTES de armar el df. Si no, la web
    incluiria productos que la desktop excluye.
    """
    sr = asegurar_columna_codigo(_read(SHEET_STOCK_REAL))
    si = asegurar_columna_codigo(_read(SHEET_STOCK))
    prov = _read(SHEET_PROVEEDORES)

    sr["CODIGO"] = norm_cod(sr["CODIGO"])
    si["CODIGO"] = norm_cod(si["CODIGO"])

    col_sr = f"Stock Real {localidad}"
    if col_sr not in sr.columns:
        col_sr = "Stock Real" if "Stock Real" in sr.columns else (sr.columns[2] if len(sr.columns) > 2 else None)
        if col_sr is None:
            raise ValueError("No se encontro columna de stock real en la hoja tecnica.")
    sr[col_sr] = _to_num(sr[col_sr]).fillna(0).clip(lower=0)
    stock_real = sr[["CODIGO", col_sr]].rename(columns={col_sr: "Stock Real"}).copy()

    mapa_costo = {}
    if "Costo Dux" in sr.columns:
        sr["Costo Dux"] = _to_num(sr["Costo Dux"]).fillna(0)
        mapa_costo = dict(zip(sr["CODIGO"], sr["Costo Dux"]))

    col_ideal = f"Stock Ideal {localidad}"
    if col_ideal not in si.columns:
        raise ValueError(f"No existe la columna '{col_ideal}' en la hoja Stock.")

    col_prov = buscar_columna(prov, ["Proveedor"]) or "Proveedor"
    pv_validos = set(prov[col_prov].dropna().astype(str).map(normalizar_proveedor))
    ideal_raw = si[col_ideal].astype(str).str.strip()
    ideal_num = pd.to_numeric(ideal_raw.str.replace(",", ".", regex=False), errors="coerce")
    prov_norm = si["Proveedor"].fillna("").astype(str).map(normalizar_proveedor)
    mask_completo = (
        (si["Proveedor"].fillna("").astype(str).str.strip() != "")
        & prov_norm.isin(pv_validos)
        & (ideal_raw != "")
        & ideal_num.notna()
        & (ideal_num > 0)
    )

    cols = ["Producto", "CODIGO", "Proveedor"]
    if "Proveedor 2" in si.columns:
        cols.append("Proveedor 2")
    cols.append(col_ideal)

    df = si.loc[mask_completo, cols].copy()
    df.rename(columns={col_ideal: "Stock Ideal"}, inplace=True)
    df["Stock Ideal"] = _to_num(df["Stock Ideal"]).fillna(0)
    df = pd.merge(df, stock_real, on="CODIGO", how="left")
    df["Stock Real"] = df["Stock Real"].fillna(0)

    df["Es_Frac"] = df["Producto"].apply(es_frac)
    df["Stock Real"] = df["Stock Real"].astype(float)
    df["Stock Ideal"] = df["Stock Ideal"].astype(float)
    df.loc[df["Es_Frac"], "Stock Real"] = df.loc[df["Es_Frac"], "Stock Real"] / 10
    df.loc[df["Es_Frac"], "Stock Ideal"] = df.loc[df["Es_Frac"], "Stock Ideal"] / 10

    df = df[(df["Stock Ideal"] > 0)
            & ((df["Stock Ideal"] == 1) | (df["Stock Real"] <= df["Stock Ideal"] * umbral))].copy()
    df["Diferencia"] = df["Stock Ideal"] - df["Stock Real"]
    df = df[df["Diferencia"] > 0].copy()
    df["Costo"] = df["CODIGO"].map(mapa_costo).fillna(0)

    col_sem = buscar_columna(prov, ["semana"]) or "semana"
    prov_clave = prov[col_prov].fillna("").astype(str).map(normalizar_proveedor)
    mapa_sem = dict(zip(prov_clave, prov[col_sem].apply(parse_semanas)))

    df["Proveedor2"] = df["Proveedor 2"].fillna("").astype(str) if "Proveedor 2" in df.columns else ""
    df["sem_p1"] = df["Proveedor"].apply(lambda p: mapa_sem.get(normalizar_proveedor(p), []))
    df["sem_p2"] = df["Proveedor2"].apply(lambda p: mapa_sem.get(normalizar_proveedor(p), []))
    df["hab_p1"] = df["sem_p1"].apply(lambda s: semana in s)
    df["hab_p2"] = df["sem_p2"].apply(lambda s: semana in s)
    df = df[~(df["hab_p1"] | df["hab_p2"])].copy()
    df["ProveedorExtra"] = df["Proveedor"]
    return df


def build_order_review(mode: str, location: str, week: int, threshold: float) -> dict:
    safe_mode = mode if mode in {"weekly", "extraordinary"} else "weekly"
    safe_location = location if location in LOCATIONS else "san-jorge"
    localidad = LOCATIONS[safe_location]

    if safe_mode == "weekly":
        df = _cargar_df(localidad, week, threshold)
        df = df[df["hab_p1"] | df["hab_p2"]].copy()
    else:
        df = _cargar_extra_df(localidad, week, threshold)

    items = []
    for _, row in df.iterrows():
        es_f = bool(row["Es_Frac"])
        diferencia = float(row["Diferencia"])
        qty_val, _ = fmt_cant(diferencia, es_f)
        if qty_val is None:
            continue  # fraccionado < 0.5 kg: la desktop no lo pide

        if safe_mode == "weekly":
            supplier = str(row["Proveedor"]).strip() if row["hab_p1"] else str(row["Proveedor2"]).strip()
        else:
            supplier = str(row["ProveedorExtra"]).strip()

        producto = str(row["Producto"])
        # Floats crudos, sin redondear: la desktop no redondea y el string
        # "Stock real" del Excel (f"{x:.1f}") depende del valor exacto.
        stock_real = float(row["Stock Real"])
        stock_ideal = float(row["Stock Ideal"])
        costo = float(row["Costo"])
        items.append({
            "supplier": supplier,
            "sku": str(row["CODIGO"]),
            "product": producto,
            "stock_real": stock_real,
            "stock_ideal": stock_ideal,
            "suggested_qty": diferencia,
            "final_qty": qty_val,
            "estimated_cost": int(qty_val * costo),
            "reason": (
                "Bajo umbral de reposicion"
                if safe_mode == "weekly"
                else "Urgencia fuera del flujo semanal"
            ),
            "es_frac": es_f,
            "diferencia": diferencia,
        })

    # NO ordenar: la desktop preserva el orden de fila de la Sheet, y el numero de
    # linea (#) del Excel sigue ese orden. Ordenar aca ensuciaria el diff vs la local.
    total_estimated = sum(it["estimated_cost"] for it in items)
    return {
        "mode": safe_mode,
        "mode_label": "Pedido extraordinario" if safe_mode == "extraordinary" else "Pedido semanal",
        "location": safe_location,
        "location_label": localidad,
        "week": week,
        "threshold": threshold,
        "items": items,
        "totals": {
            "product_count": len(items),
            "supplier_count": len({it["supplier"] for it in items}),
            "estimated_amount": total_estimated,
        },
    }
