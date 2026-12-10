"""Sync Dux -> Google Sheet. Port fiel de la desktop v4.17:
dux_importar_stock + _sync_procesar + sincronizar_stock.

Escribe la MISMA Sheet que usa la desktop. Antes de escribir hace backup
fechado local de las dos hojas. Si el backup falla, NO escribe.
"""
import threading
import time
from datetime import datetime
from pathlib import Path

import httpx
import pandas as pd

from app.core.config import get_settings
from app.core.google_sheets import (
    invalidate_sheet_cache,
    read_sheet_as_dataframe,
    write_sheet_dataframe,
)


DUX_DEPOSITO_SAN_JORGE = 10752
DUX_DEPOSITO_EL_TREBOL = 10754

SHEET_STOCK_REAL = "Stock real y codigos de product"
SHEET_STOCK = "Stock"

BACKUP_ROOT = Path(__file__).resolve().parents[2] / "backups_sheet"
BACKUPS_A_GUARDAR = 30


def _backup_root(settings) -> Path:
    return Path(settings.data_dir) / "backups_sheet" if settings.data_dir else BACKUP_ROOT


class SyncCancelled(Exception):
    pass


def run_dux_sync(log=None, cancel_flag: threading.Event | None = None) -> dict:
    def _log(text: str) -> None:
        if log:
            log(text)

    settings = get_settings()
    _copia_bases(_log)
    if not settings.dux_token:
        raise RuntimeError("Falta DUX_TOKEN en el .env.")

    df_dux = _dux_importar_stock(settings, _log, cancel_flag)
    _foto_stock_diario(df_dux, _log)
    resumen = _sync_procesar(settings, df_dux, _log)
    _ventas_diarias(settings, _log, cancel_flag)
    return resumen


# Ventas por dia, para los frescos (venta diaria reciente). Sucursales de Dux: San Jorge 1 y 4, El Trebol 2.
VENTAS_SUCURSALES = {1: "san-jorge", 4: "san-jorge", 2: "el-trebol"}
VENTAS_DIAS_GUARDADOS = 180  # mas viejo se borra (ventas y fotos de stock): la base no crece sin fin
VENTAS_DIAS_REPASO = 3  # cada noche se vuelven a bajar los ultimos dias por si Dux cargo algo tarde


def _ventas_diarias(settings, log, cancel_flag) -> None:
    """Si falla, quedan las ventas que ya estaban y la noche siguiente repasa desde la ultima que guardo."""
    from datetime import date, timedelta

    from app.services.pedidos_store import guardar_ventas_diarias, limpiar_viejos, ultima_venta_diaria
    try:
        hoy = date.today()
        tope = hoy - timedelta(days=VENTAS_DIAS_GUARDADOS)
        ultima = ultima_venta_diaria()
        desde = max(tope, date.fromisoformat(ultima) - timedelta(days=VENTAS_DIAS_REPASO)) if ultima else tope
        log(f"\nBajando ventas de Dux desde {desde:%d/%m}...")
        ventas = _bajar_ventas(settings, desde.isoformat(), hoy.isoformat(), cancel_flag)
        guardar_ventas_diarias(desde.isoformat(), hoy.isoformat(), ventas)
        borrados = limpiar_viejos(VENTAS_DIAS_GUARDADOS)
        log(f"  OK  {len(ventas)} renglones de venta guardados" + (f", {borrados} viejos borrados." if borrados else "."))
    except SyncCancelled:
        raise
    except Exception as e:  # noqa: BLE001
        log(f"(No se pudieron bajar las ventas: {e}. Se reintenta en la proxima actualizacion.)")


def _bajar_ventas(settings, desde: str, hasta: str, cancel_flag) -> dict[tuple[str, str, str], float]:
    """{(fecha, sucursal, sku): unidades}. Solo lee GET /v2/facturas. Si una pagina no sale, corta todo:
    guardar a medias borraria ventas que si estaban."""
    headers = {"Authorization": f"Bearer {settings.dux_token}"}
    ventas: dict[tuple[str, str, str], float] = {}
    with httpx.Client(headers=headers, timeout=60) as cli:
        for id_suc, sucursal in VENTAS_SUCURSALES.items():
            offset, total = 0, None
            while total is None or offset < total:
                _check_cancel(cancel_flag)
                params = {"id_empresa": 5462, "id_sucursal": id_suc, "fecha_desde": desde, "fecha_hasta": hasta,
                          "trae_detalles": "true", "limit": 50, "offset": offset}
                for intento in range(6):
                    time.sleep(0.25)  # Dux deja 5 llamadas por segundo
                    try:
                        r = cli.get(f"{settings.dux_base_url}/v2/facturas", params=params)
                    except httpx.HTTPError:
                        time.sleep(3 * (intento + 1))
                        continue
                    if r.status_code == 200:
                        break
                    if r.status_code in (400, 429) or r.status_code >= 500:  # Dux tira 400 sueltos que al repetir salen
                        time.sleep(3 * (intento + 1))
                        continue
                    r.raise_for_status()
                else:
                    raise RuntimeError(f"Dux no devolvio las ventas de la sucursal {id_suc} (offset {offset})")
                d = r.json()
                total = int((d.get("paginacion") or {}).get("total") or 0)
                filas = d.get("datos") or []
                if not filas and offset < total:
                    raise RuntimeError(f"Dux corto las ventas de la sucursal {id_suc} en el offset {offset}")
                for f in filas:
                    # "BUENA VIDA EL TREBOL" = pasamanos: mercaderia del Trebol que entra por San Jorge y se le pasa
                    # al costo (gestor finanzas/tasks/negocio.md 2.2). No es venta del local. La cuenta de Tati
                    # (retiros de la casa) SI queda: es stock que sale.
                    if f.get("anulada") or str(f.get("apellido_razon_soc") or "").strip().upper().startswith("BUENA VIDA"):
                        continue
                    fecha = str(f.get("fecha") or "")[:10]
                    for det in f.get("detalles") or []:
                        sku = str(det.get("cod_item") or "").strip()
                        if not sku:
                            continue
                        clave = (fecha, sucursal, sku)
                        ventas[clave] = round(ventas.get(clave, 0.0) + float(det.get("ctd") or 0), 3)
                offset += 50
    return ventas


def _copia_bases(log) -> None:
    """Copia diaria de pedidos y pendientes. Si falla, la actualizacion sigue igual."""
    try:
        from app.services.copia_bases import copiar
        carpeta = copiar()
        if carpeta:
            log(f"Copia de pedidos y pendientes en {carpeta}")
    except Exception as e:  # noqa: BLE001
        log(f"(No se pudo copiar pedidos y pendientes: {e})")


def _foto_stock_diario(df_dux: pd.DataFrame, log) -> None:
    """Para el semaforo del ideal (dias en 0). Si falla, la actualizacion sigue igual."""
    try:
        from app.services.pedidos_store import guardar_stock_diario
        filas = []
        for _, r in df_dux.iterrows():
            filas.append(("san-jorge", r["CODIGO"], r["Stock Real San Jorge"]))
            filas.append(("el-trebol", r["CODIGO"], r["Stock Real El Trebol"]))
        guardar_stock_diario(filas)
    except Exception as e:  # noqa: BLE001
        log(f"(No se pudo guardar la foto diaria del stock: {e})")


def _check_cancel(cancel_flag: threading.Event | None) -> None:
    if cancel_flag and cancel_flag.is_set():
        raise SyncCancelled("Importacion cancelada por el usuario.")


def _dux_get(settings, endpoint: str, params: dict, cancel_flag, intentos: int = 5) -> dict:
    url = f"{settings.dux_base_url}/{endpoint}"
    headers = {"Authorization": settings.dux_token, "Content-Type": "application/json"}
    ultimo = "HTTP 429"
    for intento in range(intentos):
        _check_cancel(cancel_flag)
        try:
            response = httpx.get(url, headers=headers, params=params, timeout=30.0)
        except httpx.HTTPError as exc:
            ultimo = f"{type(exc).__name__}: {exc}"
            time.sleep(6 * (intento + 1))
            continue
        if response.status_code == 429 or response.status_code >= 500:
            ultimo = f"HTTP {response.status_code}"
            time.sleep(6 * (intento + 1))
            continue
        response.raise_for_status()
        return response.json()
    raise RuntimeError(f"Dux no respondio tras {intentos} intentos en '{endpoint}' ({ultimo}).")


def _dux_importar_stock(settings, log, cancel_flag) -> pd.DataFrame:
    todos = []
    offset = 0
    limit = 50
    total = None

    log("Conectando con Dux...")

    while True:
        _check_cancel(cancel_flag)

        # Dux a veces devuelve una pagina corta o vacia en medio de la descarga.
        # Eso no es fin de catalogo: se reintenta el mismo offset antes de aceptarlo.
        for intento in range(3):
            data = _dux_get(settings, "items", {"offset": offset, "limit": limit}, cancel_flag)
            results = data.get("results", [])
            if total is None:
                paging = data.get("paging") or {}
                if paging.get("total") is None:
                    raise RuntimeError("Dux no informo 'paging.total'. Se aborta sin escribir nada.")
                total = int(paging["total"])
                log(f"Total de productos en Dux: {total}")
            if len(results) == limit or offset + limit >= total:
                break
            log(f"  Dux devolvio {len(results)} de {limit} en el offset {offset}. Reintento {intento + 1}/3...")
            time.sleep(6 * (intento + 1))

        if len(results) < limit and offset + limit < total:
            raise RuntimeError(
                f"Dux corto la descarga en el offset {offset}: devolvio {len(results)} de {limit} "
                f"despues de 3 reintentos ({len(todos)} de {total} productos). NO se escribio nada."
            )

        todos.extend(results)
        log(f"  Importando... {len(todos)} / {total}")

        offset += limit
        if offset >= total:
            break
        time.sleep(6)

    if not todos or len(todos) < total:
        raise RuntimeError(
            f"Descarga incompleta: {len(todos)} de {total} productos. NO se escribio nada."
        )

    log(f"Descarga completa: {len(todos)} productos.")

    rows = []
    for item in todos:
        _check_cancel(cancel_flag)
        cod = str(item.get("cod_item", "")).strip()
        nombre = str(item.get("item", "")).strip()
        proveedor = ""
        prov_obj = item.get("proveedor")
        if prov_obj and prov_obj.get("proveedor"):
            proveedor = str(prov_obj["proveedor"]).strip()

        try:
            costo = float(item.get("costo") or 0)
        except Exception:
            costo = 0.0

        stock_sj = 0.0
        stock_et = 0.0
        for dep in item.get("stock", []):
            dep_id = dep.get("id")
            val = dep.get("stock_real")
            try:
                val = float(val) if val is not None else 0.0
            except Exception:
                val = 0.0
            val = max(val, 0.0)
            if dep_id == DUX_DEPOSITO_SAN_JORGE:
                stock_sj = val
            elif dep_id == DUX_DEPOSITO_EL_TREBOL:
                stock_et = val

        if str(item.get("habilitado", "S")).strip().upper() != "S":
            continue

        rows.append({
            "Producto": nombre,
            "CODIGO": cod,
            "Proveedor_Dux": proveedor,
            "Stock Real San Jorge": stock_sj,
            "Stock Real El Trebol": stock_et,
            "Costo Dux": costo,
        })

    return pd.DataFrame(rows)


def _read(settings, worksheet: str) -> pd.DataFrame:
    return read_sheet_as_dataframe(
        spreadsheet_id=settings.google_spreadsheet_id,
        worksheet_name=worksheet,
        credentials_path=settings.google_credentials_path,
    )


def _write(settings, worksheet: str, df: pd.DataFrame) -> None:
    write_sheet_dataframe(
        spreadsheet_id=settings.google_spreadsheet_id,
        worksheet_name=worksheet,
        credentials_path=settings.google_credentials_path,
        df=df,
    )


def _backup_sheets(settings, log) -> None:
    """Backup fechado de las dos hojas ANTES de escribir. Falla = no se escribe."""
    invalidate_sheet_cache()  # el backup lee la Sheet fresca, nunca del cache
    stamp = datetime.now().strftime("%Y-%m-%d_%H%M%S")
    raiz = _backup_root(settings)
    carpeta = raiz / f"_backup_{stamp}"
    carpeta.mkdir(parents=True, exist_ok=True)
    for hoja in (SHEET_STOCK_REAL, SHEET_STOCK):
        df = _read(settings, hoja)
        if df.empty:
            raise RuntimeError(f"Backup aborta: la hoja '{hoja}' vino vacia.")
        nombre = hoja.replace(" ", "_") + ".csv"
        df.to_csv(carpeta / nombre, index=False, encoding="utf-8-sig")
    log(f"Backup de la Sheet guardado en {carpeta}")
    viejos = sorted(raiz.glob("_backup_*"))[:-BACKUPS_A_GUARDAR]
    for vieja in viejos:
        for f in vieja.glob("*"):
            f.unlink()
        vieja.rmdir()


def _norm_cod(serie: pd.Series) -> pd.Series:
    return serie.astype(str).str.strip()


def _sincronizar_stock(df_dux: pd.DataFrame, df_stock: pd.DataFrame):
    codigos_dux = set(df_dux["CODIGO"].astype(str).str.strip())
    codigos_stock = set(df_stock["CODIGO"].astype(str).str.strip())
    nuevos = codigos_dux - codigos_stock
    eliminados = codigos_stock - codigos_dux

    nuevos_df = df_dux[df_dux["CODIGO"].astype(str).str.strip().isin(nuevos)][["Producto", "CODIGO"]].copy()
    nuevos_df["Proveedor"] = ""
    nuevos_df["Proveedor 2"] = ""
    nuevos_df["Stock Ideal San Jorge"] = 0
    nuevos_df["Stock Ideal El Trebol"] = 0

    # No eliminamos filas automaticamente: pueden tener configuracion manual valiosa.
    df_actualizado = pd.concat([df_stock.copy(), nuevos_df], ignore_index=True)
    return list(nuevos), list(eliminados), df_actualizado


def _sync_procesar(settings, df_dux: pd.DataFrame, log) -> dict:
    log(f"\nOK  {len(df_dux)} productos importados de Dux.")

    _backup_sheets(settings, log)

    # 1. Escribir hoja stock real (incluye costo)
    log(f"\nActualizando '{SHEET_STOCK_REAL}'...")
    df_sr = df_dux[["Producto", "CODIGO",
                    "Stock Real San Jorge", "Stock Real El Trebol",
                    "Costo Dux"]].copy()
    df_sr.rename(columns={"CODIGO": "Codigo Producto"}, inplace=True)
    _write(settings, SHEET_STOCK_REAL, df_sr)
    log("  OK  Hoja de stock real actualizada.")

    # 2. Sincronizar catalogo
    log("\nAnalizando cambios en catalogo...")
    si = _read(settings, SHEET_STOCK)
    si.rename(columns={"CÓDIGO": "CODIGO"}, inplace=True)
    si["CODIGO"] = _norm_cod(si["CODIGO"])
    df_dux = df_dux.copy()
    df_dux["CODIGO"] = _norm_cod(df_dux["CODIGO"])

    nuevos, eliminados, df_actualizado = _sincronizar_stock(df_dux, si)

    if not nuevos and not eliminados:
        log("OK  Sin cambios en el catalogo.")
    else:
        if nuevos:
            log(f"\n+  {len(nuevos)} producto(s) NUEVOS en Dux:")
            for c in nuevos[:30]:
                row = df_dux[df_dux["CODIGO"].astype(str).str.strip() == c]
                nombre = row["Producto"].iloc[0] if not row.empty else "?"
                log(f"    {c}  -  {nombre}")
            if len(nuevos) > 30:
                log(f"    ...y {len(nuevos) - 30} mas")

        if eliminados:
            log(f"\n-  {len(eliminados)} producto(s) ELIMINADOS de Dux:")
            for c in eliminados[:30]:
                row = si[si["CODIGO"].astype(str).str.strip() == c]
                nombre = row["Producto"].iloc[0] if not row.empty else "?"
                log(f"    {c}  -  {nombre}")
            if len(eliminados) > 30:
                log(f"    ...y {len(eliminados) - 30} mas")

        log("\nGuardando catalogo...")
        cols_orden = ["Producto", "Stock Ideal San Jorge", "Proveedor",
                      "Proveedor 2", "CODIGO", "Stock Ideal El Trebol"]
        cols_base = [c for c in cols_orden if c in df_actualizado.columns]
        cols_extra = [c for c in df_actualizado.columns if c not in cols_base]
        _write(settings, SHEET_STOCK, df_actualizado[cols_base + cols_extra])
        log("  OK  Hoja 'Stock' actualizada.")

        if nuevos:
            log(
                f"\nATENCION: Hay {len(nuevos)} producto(s) nuevos sin datos.\n"
                "   Anda a 'Productos sin datos' para completarlos."
            )

    log(f"\n---- Completado {datetime.now().strftime('%H:%M')} ----")
    return {
        "productos": len(df_dux),
        "nuevos": len(nuevos),
        "eliminados": len(eliminados),
    }
