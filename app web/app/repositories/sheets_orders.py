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
    unificar_proveedores,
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


def _alertas_weekly(si: pd.DataFrame, prov: pd.DataFrame, col_ideal: str, col_prov: str) -> dict:
    """Replica el bloque 'alertas' de cargar_datos (datos incompletos que NO
    entran al pedido). Se calcula sobre la hoja Stock completa, sin filtrar."""
    pv_validos = set(prov[col_prov].dropna().astype(str).map(normalizar_proveedor))
    ideal_raw = si[col_ideal].astype(str).str.strip()
    ideal_num = pd.to_numeric(ideal_raw.str.replace(",", ".", regex=False), errors="coerce")
    prov_norm = si["Proveedor"].fillna("").astype(str).map(normalizar_proveedor)
    sin_prov = si[si["Proveedor"].isna() | (si["Proveedor"].astype(str).str.strip() == "")]["Producto"].dropna().tolist()
    prov_no_reg = si[
        si["Proveedor"].notna()
        & (si["Proveedor"].astype(str).str.strip() != "")
        & (~prov_norm.isin(pv_validos))
    ][["Producto", "Proveedor"]].dropna().values.tolist()
    sin_stock_ideal = si[
        si[col_ideal].isna()
        | (ideal_raw == "")
        | ((ideal_raw != "") & ideal_num.isna())
    ]["Producto"].dropna().tolist()
    total = len(set(sin_prov) | {x[0] for x in prov_no_reg} | set(sin_stock_ideal))
    return {
        "sin_proveedor": sin_prov,
        "prov_no_reg": prov_no_reg,
        "sin_stock_ideal": sin_stock_ideal,
        "total": total,
    }


def _cargar_df(localidad: str, semana: int, umbral: float):
    """Replica cargar_datos: devuelve (df, alertas). df con Diferencia, Es_Frac,
    hab_p1/p2, met_p1/p2. alertas = datos incompletos que no entran al pedido."""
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
    df = unificar_proveedores(df, prov, buscar_columna(prov, ["Proveedor"]) or "Proveedor")
    df.rename(columns={col_ideal: "Stock Ideal"}, inplace=True)
    # Igual que la desktop: to_numeric pelado (sin coma->punto) para Stock Ideal.
    df["Stock Ideal"] = pd.to_numeric(df["Stock Ideal"], errors="coerce").fillna(0)
    # Si el codigo no esta en Dux, el producto se borro: no se pide (Tati, 2026-11-11).
    df = pd.merge(df, stock_real, on="CODIGO", how="inner")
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
    col_met = buscar_columna(prov, ["metodo de pedido"]) or "metodo de pedido"
    prov_clave = prov[col_prov].fillna("").astype(str).map(normalizar_proveedor)
    mapa_sem = dict(zip(prov_clave, prov[col_sem].apply(parse_semanas)))
    mapa_met = (
        dict(zip(prov_clave, prov[col_met].fillna("").astype(str)))
        if col_met in prov.columns
        else {}
    )

    alertas = _alertas_weekly(si, prov, col_ideal=col_ideal, col_prov=col_prov)
    # Solo web (la compu no lo avisa): productos con stock ideal cuyo codigo no esta en la hoja
    # de Dux. No entran al pedido (Tati, 2026-11-11) y antes desaparecian sin aviso.
    con_ideal = _to_num(si[col_ideal]).fillna(0) > 0
    fuera = si[con_ideal & ~si["CODIGO"].isin(set(sr["CODIGO"]))]
    alertas["sin_dux"] = [f"{p} ({c})" for p, c in fuera[["Producto", "CODIGO"]].fillna("").values.tolist()]

    df["Proveedor2"] = df["Proveedor 2"].fillna("").astype(str) if "Proveedor 2" in df.columns else ""
    df["sem_p1"] = df["Proveedor"].apply(lambda p: mapa_sem.get(normalizar_proveedor(p), []))
    df["sem_p2"] = df["Proveedor2"].apply(lambda p: mapa_sem.get(normalizar_proveedor(p), []))
    df["hab_p1"] = df["sem_p1"].apply(lambda s: semana in s)
    df["hab_p2"] = df["sem_p2"].apply(lambda s: semana in s)
    df["met_p1"] = df["Proveedor"].apply(lambda p: mapa_met.get(normalizar_proveedor(p), ""))
    df["met_p2"] = df["Proveedor2"].apply(lambda p: mapa_met.get(normalizar_proveedor(p), "") if p else "")
    return df, alertas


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
    df = unificar_proveedores(df, prov, col_prov)
    df.rename(columns={col_ideal: "Stock Ideal"}, inplace=True)
    df["Stock Ideal"] = _to_num(df["Stock Ideal"]).fillna(0)
    # Si el codigo no esta en Dux, el producto se borro: no se pide (Tati, 2026-11-11).
    df = pd.merge(df, stock_real, on="CODIGO", how="inner")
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
    # ProveedorExtra2: proveedor alternativo valido para el toggle de la UI (igual
    # que la desktop, lineas 856-858). No cambia el export por defecto.
    pv_validos = set(prov[col_prov].dropna().astype(str).map(normalizar_proveedor))
    p2_norm = df["Proveedor2"].map(normalizar_proveedor)
    ambos = (df["Proveedor2"].astype(str).str.strip() != "") & (p2_norm.isin(pv_validos))
    df["ProveedorExtra2"] = ""
    df.loc[ambos, "ProveedorExtra2"] = df.loc[ambos, "Proveedor2"]
    return df


def list_incomplete(localidad: str) -> list[dict]:
    """Replica 'Productos sin datos' de la local (motivos_producto_incompleto) para
    una sucursal. Solo lectura. A diferencia de la local, el proveedor se compara
    normalizado (como el aviso del pedido semanal): 'X S.A.' cuenta como 'X'."""
    si = asegurar_columna_codigo(_read(SHEET_STOCK))
    prov = _read(SHEET_PROVEEDORES)
    col_prov = buscar_columna(prov, ["Proveedor"]) or "Proveedor"
    validos = set(prov[col_prov].dropna().astype(str).map(normalizar_proveedor)) - {""}
    col_ideal = f"Stock Ideal {localidad}"
    filas = []
    for _, row in si.iterrows():
        motivos = []
        proveedor = str(row.get("Proveedor", "")).strip()
        if proveedor == "":
            motivos.append("Sin proveedor")
        elif validos and normalizar_proveedor(proveedor) not in validos:
            motivos.append("Proveedor no registrado")
        if col_ideal in row.index:
            raw = str(row.get(col_ideal, "")).strip()
            if raw == "":
                motivos.append("Sin stock ideal")
            elif pd.isna(pd.to_numeric(raw.replace(",", "."), errors="coerce")):
                motivos.append("Stock ideal invalido")
        if motivos:
            filas.append({
                "sku": str(row.get("CODIGO", "")).strip(),
                "name": str(row.get("Producto", "")).strip(),
                "supplier": proveedor,
                "supplier_2": str(row.get("Proveedor 2", "")).strip(),
                "ideal": str(row.get(col_ideal, "")).strip(),
                "issue": ", ".join(motivos),
            })
    return filas


def list_product_names() -> list[dict]:
    """Codigo y nombre de cada producto de la hoja Stock (para el buscador del bot)."""
    si = asegurar_columna_codigo(_read(SHEET_STOCK))
    filas = ({"sku": str(r.get("CODIGO", "")).strip(), "nombre": str(r.get("Producto", "")).strip()}
             for _, r in si.iterrows())
    return [f for f in filas if f["nombre"] and f["nombre"].lower() != "nan"]


def list_suppliers() -> list[str]:
    """Replica listar_proveedores_registrados de la local."""
    prov = _read(SHEET_PROVEEDORES)
    col_prov = buscar_columna(prov, ["Proveedor"]) or "Proveedor"
    return sorted(prov[col_prov].dropna().astype(str).str.strip().unique().tolist())


def _cargar_puntual_df(localidad: str, proveedor: str, umbral: float):
    """Replica cargar_pedido_por_proveedor: todo lo bajo de stock del proveedor
    elegido (como proveedor 1 o 2), sin mirar la semana. Igual que la local, NO
    unifica nombres de proveedores ni exige proveedor registrado."""
    sr = asegurar_columna_codigo(_read(SHEET_STOCK_REAL))
    si = asegurar_columna_codigo(_read(SHEET_STOCK))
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
    df["Stock Ideal"] = _to_num(df["Stock Ideal"]).fillna(0)
    # Si el codigo no esta en Dux, el producto se borro: no se pide (Tati, 2026-11-11).
    df = pd.merge(df, stock_real, on="CODIGO", how="inner")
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

    df["Proveedor2"] = df["Proveedor 2"].fillna("").astype(str) if "Proveedor 2" in df.columns else ""
    clave = normalizar_proveedor(proveedor)
    es_p1 = df["Proveedor"].apply(lambda p: normalizar_proveedor(p) == clave)
    es_p2 = df["Proveedor2"].apply(lambda p: normalizar_proveedor(p) == clave)
    return df[es_p1 | es_p2].copy()


def build_order_review(mode: str, location: str, week: int, threshold: float, supplier: str = "") -> dict:
    safe_mode = mode if mode in {"weekly", "extraordinary", "supplier"} else "weekly"
    safe_location = location if location in LOCATIONS else "san-jorge"
    localidad = LOCATIONS[safe_location]
    supplier = supplier.strip()

    alertas = {"sin_proveedor": [], "prov_no_reg": [], "sin_stock_ideal": [], "total": 0, "sin_dux": []}
    if safe_mode == "weekly":
        df, alertas = _cargar_df(localidad, week, threshold)
        df = df[df["hab_p1"] | df["hab_p2"]].copy()
    elif safe_mode == "supplier":
        if not supplier:
            raise ValueError("Elegi un proveedor.")
        df = _cargar_puntual_df(localidad, supplier, threshold)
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
            hab1 = bool(row["hab_p1"])
            supplier = str(row["Proveedor"]).strip() if hab1 else str(row["Proveedor2"]).strip()
            metodo = str(row["met_p1"] if hab1 else row["met_p2"]).strip()
            p2_str = str(row["Proveedor2"]).strip()
            both = bool(row["hab_p1"] and row["hab_p2"] and p2_str not in ("", "nan"))
            alt_supplier = p2_str if both else ""
        elif safe_mode == "supplier":
            # La local arma un solo Excel con el nombre elegido, sea proveedor 1 o 2.
            supplier, metodo, both, alt_supplier = supplier, "", False, ""
        else:
            supplier = str(row["ProveedorExtra"]).strip()
            metodo = ""
            alt = str(row.get("ProveedorExtra2", "")).strip()
            both = alt not in ("", "nan")
            alt_supplier = alt if both else ""

        # Segundo proveedor de la planilla, este habilitado o no esta semana (para "pedirselo a otro" si no llega).
        p1, p2 = str(row.get("Proveedor", "")).strip(), str(row.get("Proveedor2", "")).strip()
        otro = p2 if p1.upper() == supplier.upper() else p1
        second_supplier = "" if otro.upper() in ("", "NAN", supplier.upper()) else otro

        producto = str(row["Producto"])
        # Floats crudos, sin redondear: la desktop no redondea y el string
        # "Stock real" del Excel (f"{x:.1f}") depende del valor exacto.
        stock_real = float(row["Stock Real"])
        stock_ideal = float(row["Stock Ideal"])
        costo = float(row["Costo"])
        stock_real_str = f"{stock_real:.1f} kg" if es_f else f"{stock_real:.0f}"
        items.append({
            "supplier": supplier,
            "alt_supplier": alt_supplier,
            "both_available": both,
            "second_supplier": second_supplier,
            "metodo": metodo,
            "sku": str(row["CODIGO"]),
            "product": producto,
            "stock_real": stock_real,
            "stock_real_str": stock_real_str,
            "stock_ideal": stock_ideal,
            "suggested_qty": diferencia,
            "final_qty": qty_val,
            "original_qty": qty_val,
            "step": 0.5 if es_f else 1.0,
            "unit_cost": costo,
            "estimated_cost": int(qty_val * costo),
            "reason": {
                "weekly": "Bajo umbral de reposicion",
                "supplier": "Pedido a un proveedor",
            }.get(safe_mode, "Urgencia fuera del flujo semanal"),
            "es_frac": es_f,
            "diferencia": diferencia,
        })

    # NO ordenar: la desktop preserva el orden de fila de la Sheet, y el numero de
    # linea (#) del Excel sigue ese orden. Ordenar aca ensuciaria el diff vs la local.
    total_estimated = sum(it["estimated_cost"] for it in items)
    return {
        "mode": safe_mode,
        "mode_label": {
            "extraordinary": "Pedido extraordinario",
            "supplier": "Pedido a un proveedor",
        }.get(safe_mode, "Pedido semanal"),
        "supplier": supplier if safe_mode == "supplier" else "",
        "location": safe_location,
        "location_label": localidad,
        "week": week,
        "threshold": threshold,
        "items": items,
        "alertas": alertas,
        "totals": {
            "product_count": len(items),
            "supplier_count": len({it["supplier"] for it in items}),
            "estimated_amount": total_estimated,
        },
    }
