"""Comparador automatico: app web vs app local (desktop v4.17).

Corre las DOS apps sobre la MISMA copia congelada de la planilla (ver
copiar_planilla.py) y compara lo que generan:
  - pedido semanal: Excel por proveedor (contenido celda a celda) + alertas
  - pedido extraordinario (urgentes): Excel por proveedor
  - pedido a un proveedor (puntual): su Excel
  - control rapido de stock: la lista
  - con y sin cambios de Tati (destildar, +/- cantidad, pasar a proveedor 2)

La local se maneja por su pantalla real (App de Tkinter, oculta): _cargar() y
_generar() de verdad, no una copia de su logica. No se toca ningun archivo de la
local, no se lee ni escribe la planilla real, los Excel van a una carpeta temporal.

Uso:
  python -I scripts/comparador/comparar.py                 # base + 300 casos
  python -I scripts/comparador/comparar.py --casos 50 --semilla 7
  python -I scripts/comparador/comparar.py --mutante       # rompe la web a proposito: debe dar ROJO
"""
import argparse
import copy
import glob
import importlib.util
import io
import json
import random
import sys
import tempfile
import time
import traceback
import zipfile
from collections import Counter
from pathlib import Path

import pandas as pd
from openpyxl import load_workbook

AQUI = Path(__file__).resolve().parent
RAIZ_WEB = AQUI.parents[1]
LOCAL_PY = RAIZ_WEB.parent / "app local" / "app_buena_vida_v4_17.py"
sys.path.insert(0, str(RAIZ_WEB))

SLUG = {"San Jorge": "san-jorge", "El Trebol": "el-trebol"}
H_SR, H_ST, H_PV = "Stock real y codigos de product", "Stock", "proveedores datos"

GRILLAS: dict = {}  # la "planilla" del caso actual: {hoja: [[str]]}
GENERADOS_LOCAL: list = []  # (nombre de archivo, contenido) en el orden en que la local los genera


def grilla_a_df(nombre: str) -> pd.DataFrame:
    g = GRILLAS[nombre]
    if not g:
        return pd.DataFrame()
    return pd.DataFrame([list(f) for f in g[1:]], columns=list(g[0]))


# ---------------------------------------------------------------- las dos apps

def cargar_local():
    spec = importlib.util.spec_from_file_location("local_v417", LOCAL_PY)
    desk = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(desk)

    def _init_drive_falso():
        desk._drive_ok = True
        return True

    def _prohibido(*a, **k):
        raise RuntimeError("COMPARADOR: la local intento escribir/subir algo")

    desk._init_drive = _init_drive_falso
    desk._leer_hoja_drive = grilla_a_df
    desk._escribir_hoja_drive = _prohibido
    desk.escribir_hoja = _prohibido
    desk._drive_upload_file = _prohibido
    desk._get_drive_service = _prohibido
    desk._guardar_pedidos_en_drive = _prohibido
    desk.webbrowser.open = lambda *a, **k: None

    errores = []
    desk.messagebox.showinfo = lambda *a, **k: None
    desk.messagebox.showwarning = lambda *a, **k: None
    desk.messagebox.showerror = lambda titulo, msg="", **k: errores.append(f"{titulo}: {msg}")
    desk.messagebox.askyesno = lambda *a, **k: False

    carpetas = []

    def _carpeta_temporal(*a, **k):
        c = tempfile.mkdtemp(prefix="cmp_local_")
        carpetas.append(c)
        return c

    desk._crear_carpeta_local_pedidos = _carpeta_temporal

    # Cada Excel de la local se lee apenas se guarda: en Windows dos proveedores que
    # solo difieren en mayusculas pisan el mismo archivo y se perderia uno.
    original = desk.generar_excel_pedido

    def _generar_y_guardar(proveedor, productos_df, localidad, fecha, carpeta, **kw):
        ruta = original(proveedor, productos_df, localidad, fecha, carpeta, **kw)
        if ruta:
            GENERADOS_LOCAL.append((Path(ruta).name, leer_xlsx(ruta)))
        return ruta

    desk.generar_excel_pedido = _generar_y_guardar
    desk.App._ofrecer_recalibracion_extra = lambda self, sel: None
    desk.App._avisar_si_algo_anda_mal = lambda self: None

    GRILLAS.update(json.loads(Path(ultima_copia()).read_text(encoding="utf-8")))
    app = desk.App()
    app.withdraw()
    return desk, app, errores, carpetas


def cargar_web():
    from app.repositories import sheets_orders, sheets_stock_control
    from app.services import order_export, order_service

    sheets_orders._read = grilla_a_df
    sheets_stock_control._read = grilla_a_df
    order_service.repo_build_order_review = sheets_orders.build_order_review
    return sheets_orders, sheets_stock_control, order_export, order_service


def ultima_copia() -> str:
    copias = sorted(glob.glob(str(AQUI / "_datos" / "planilla_*.json")))
    if not copias:
        sys.exit("No hay copia de la planilla: correr primero copiar_planilla.py")
    return copias[-1]


# ---------------------------------------------------------------- leer Excel

def leer_xlsx(fuente) -> dict:
    wb = load_workbook(fuente)
    ws = wb.active
    return {
        "celdas": [list(f) for f in ws.iter_rows(values_only=True)],
        "unidas": sorted(str(r) for r in ws.merged_cells.ranges),
    }


def excels_de_carpeta(carpeta: str) -> dict:
    return {p.name: leer_xlsx(p) for p in sorted(Path(carpeta).glob("*.xlsx"))}


def excels_de_zip(data: bytes) -> dict:
    with zipfile.ZipFile(io.BytesIO(data)) as zf:
        return {n: leer_xlsx(io.BytesIO(zf.read(n))) for n in sorted(zf.namelist())}


def pisados(nombres) -> list[str]:
    """Archivos que en Windows caen en el mismo nombre (mayusculas) y se pisan."""
    c = Counter(n.casefold() for n in nombres)
    return sorted(n for n in nombres if c[n.casefold()] > 1)


def generados_local() -> dict:
    gen = dict(GENERADOS_LOCAL)
    if len(gen) != len(GENERADOS_LOCAL):
        gen["__repetido__"] = {"celdas": [[n for n, _ in GENERADOS_LOCAL]], "unidas": []}
    return gen


def diff_excels(loc: dict, web: dict) -> list[str]:
    dif = []
    for n in sorted(set(loc) | set(web)):
        if n not in web:
            dif.append(f"archivo solo en la local: {n}")
        elif n not in loc:
            dif.append(f"archivo solo en la web: {n}")
        else:
            a, b = loc[n], web[n]
            if a["unidas"] != b["unidas"]:
                dif.append(f"{n}: celdas unidas distintas {a['unidas']} vs {b['unidas']}")
            fa, fb = a["celdas"], b["celdas"]
            for i in range(max(len(fa), len(fb))):
                ra = fa[i] if i < len(fa) else None
                rb = fb[i] if i < len(fb) else None
                if ra != rb:
                    dif.append(f"{n} fila {i + 1}: local={ra} web={rb}")
                    if len(dif) > 20:
                        return dif
    return dif


# ---------------------------------------------------------------- un caso

def correr_semanal(ctx, loc, sem, umbral, rng, editar):
    desk, app, errores, carpetas, so, sc, ox, osv = ctx
    cob = Counter()
    errores.clear()
    nota = None

    # --- local, por su pantalla real
    app.loc_var.set(loc); app.semana_var.set(sem); app.umbral_var.set(umbral)
    ediciones = {}
    try:
        app._cargar()
        if editar:
            ediciones = editar_local(app.checks, app.cantidades, app.prov_override, rng, app.df_global)
        n0 = len(carpetas)
        GENERADOS_LOCAL.clear()
        app._generar()
        exc_loc = errores[0] if errores else None
        archivos_loc = generados_local()
        if len(carpetas) > n0 and (Path(carpetas[-1]) / "NOTA DE CONTROL.xlsx").exists():
            archivos_loc["NOTA DE CONTROL.xlsx"] = leer_xlsx(Path(carpetas[-1]) / "NOTA DE CONTROL.xlsx")
            nota = True
        alertas_loc = app.alertas_global
    except Exception as e:  # noqa: BLE001
        exc_loc, archivos_loc, alertas_loc = f"{type(e).__name__}: {e}", {}, None

    # --- web
    try:
        review = so.build_order_review("weekly", SLUG[loc], sem, umbral)
        fecha = time.strftime("%d/%m/%Y")
        if editar:
            payload = payload_web(review, ediciones, "weekly", SLUG[loc], sem)
            data, _ = osv.build_orders_zip_from_selection(payload)
        else:
            data = ox.build_orders_zip(review, fecha)
            # el boton "Generar" de la pantalla web manda POST con lo seleccionado (todo por defecto)
            data_post, _ = osv.build_orders_zip_from_selection(payload_web(review, {}, "weekly", SLUG[loc], sem))
            dif_post = diff_excels(excels_de_zip(data), excels_de_zip(data_post))
            if dif_post:
                return {"dif": ["web GET vs POST distintos: " + dif_post[0]], "cob": cob}
        archivos_web = excels_de_zip(data)
        alertas_web = review["alertas"]
        exc_web = None
    except Exception as e:  # noqa: BLE001
        exc_web, archivos_web, alertas_web, review = f"{type(e).__name__}: {e}", {}, None, None

    dif = []
    if bool(exc_loc) != bool(exc_web):
        dif.append(f"error solo en un lado: local={exc_loc} web={exc_web}")
    elif exc_loc:
        cob["ambos_error"] += 1
    else:
        dif += diff_excels(archivos_loc, archivos_web)
        if alertas_loc is not None:
            for k in ("sin_proveedor", "prov_no_reg", "sin_stock_ideal"):
                if [list(x) if isinstance(x, (list, tuple)) else x for x in alertas_loc[k]] != \
                   [list(x) if isinstance(x, (list, tuple)) else x for x in alertas_web[k]]:
                    dif.append(f"alertas '{k}' distintas: local={len(alertas_loc[k])} web={len(alertas_web[k])}")
        cobertura(cob, app.df_global, archivos_loc)
        if pisados(archivos_loc):
            cob["archivos_que_se_pisan_en_windows"] += 1
    if nota is not None:
        cob["con_nota_de_control"] += 1
    return {"dif": dif, "cob": cob}


def correr_extra(ctx, loc, sem, umbral, rng, editar):
    desk, app, errores, carpetas, so, sc, ox, osv = ctx
    cob = Counter()
    errores.clear()
    app.loc_var.set(loc); app.semana_var.set(sem); app.umbral_var.set(umbral)
    ediciones = {}
    try:
        app._cargar_extra()
        if editar:
            ediciones = editar_local(app.extra_checks, app.extra_cantidades, app.extra_prov_override, rng,
                                     app.extra_df_global, extra=True)
        GENERADOS_LOCAL.clear()
        app._generar_extra()
        exc_loc = errores[0] if errores else None
        archivos_loc = generados_local()
    except Exception as e:  # noqa: BLE001
        exc_loc, archivos_loc = f"{type(e).__name__}: {e}", {}

    try:
        review = so.build_order_review("extraordinary", SLUG[loc], sem, umbral)
        if editar:
            data, _ = osv.build_orders_zip_from_selection(payload_web(review, ediciones, "extraordinary", SLUG[loc], sem))
        else:
            data = ox.build_orders_zip(review, time.strftime("%d/%m/%Y"))
        archivos_web = excels_de_zip(data)
        exc_web = None
    except Exception as e:  # noqa: BLE001
        exc_web, archivos_web = f"{type(e).__name__}: {e}", {}

    dif = []
    if bool(exc_loc) != bool(exc_web):
        dif.append(f"error solo en un lado: local={exc_loc} web={exc_web}")
    elif exc_loc:
        cob["ambos_error"] += 1
    else:
        dif += diff_excels(archivos_loc, archivos_web)
        if archivos_loc:
            cob["extra_con_pedido"] += 1
        if pisados(archivos_loc):
            cob["archivos_que_se_pisan_en_windows"] += 1
    return {"dif": dif, "cob": cob}


def correr_puntual(ctx, loc, proveedor, umbral, rng, editar):
    desk, app, errores, carpetas, so, sc, ox, osv = ctx
    cob = Counter()
    errores.clear()
    app.loc_puntual_var.set(loc); app.proveedor_puntual_var.set(proveedor); app.umbral_puntual_var.set(umbral)
    ediciones = {}
    try:
        app._cargar_puntual()
        if editar:
            ediciones = editar_local(app.puntual_checks, app.puntual_cantidades, {}, rng, app.puntual_df_global)
        GENERADOS_LOCAL.clear()
        si_no = desk.messagebox.askyesno
        desk.messagebox.askyesno = lambda *a, **k: True  # el puntual pide confirmar antes de generar
        try:
            app._confirmar_y_generar_puntual()
        finally:
            desk.messagebox.askyesno = si_no
        exc_loc = errores[0] if errores else None
        archivos_loc = generados_local()
    except Exception as e:  # noqa: BLE001
        exc_loc, archivos_loc = f"{type(e).__name__}: {e}", {}

    try:
        review = so.build_order_review("supplier", SLUG[loc], 0, umbral, supplier=proveedor)
        payload = payload_web(review, ediciones, "supplier", SLUG[loc], "")
        payload["supplier"] = proveedor
        data, _ = osv.build_orders_zip_from_selection(payload)
        archivos_web = excels_de_zip(data)
        exc_web = None
    except Exception as e:  # noqa: BLE001
        exc_web, archivos_web = f"{type(e).__name__}: {e}", {}

    dif = []
    if bool(exc_loc) != bool(exc_web):
        dif.append(f"error solo en un lado: local={exc_loc} web={exc_web}")
    elif exc_loc:
        cob["ambos_error"] += 1
    else:
        dif += diff_excels(archivos_loc, archivos_web)
        if archivos_loc:
            cob["puntual_con_pedido"] += 1
    return {"dif": dif, "cob": cob}


def correr_control(ctx, loc, cantidad):
    desk, app, errores, carpetas, so, sc, ox, osv = ctx
    try:
        a = desk.App._obtener_control_stock_df(app, loc, cantidad)
        ea = None
    except Exception as e:  # noqa: BLE001
        a, ea = None, f"{type(e).__name__}: {e}"
    try:
        b = sc.build_control_df(loc, cantidad)
        eb = None
    except Exception as e:  # noqa: BLE001
        b, eb = None, f"{type(e).__name__}: {e}"
    if bool(ea) != bool(eb):
        return {"dif": [f"control: error solo en un lado: local={ea} web={eb}"], "cob": Counter()}
    if ea:
        return {"dif": [], "cob": Counter({"ambos_error": 1})}
    ra, rb = a.to_dict("records"), b.to_dict("records")
    if ra != rb:
        for i, (x, y) in enumerate(zip(ra + [None] * len(rb), rb + [None] * len(ra))):
            if x != y:
                return {"dif": [f"control fila {i + 1}: local={x} web={y}"], "cob": Counter()}
    return {"dif": [], "cob": Counter({"control_filas": len(ra)})}


# ---------------------------------------------------------------- cambios de Tati

def editar_local(checks, cantidades, prov_override, rng, df, extra=False):
    """Hace en la pantalla de la local lo que haria Tati: destilda, +/- cantidad y
    pasa a proveedor 2. Devuelve las ediciones para repetirlas en la web."""
    ed = {}
    if df is None or df.empty:
        return ed
    frac = dict(zip(df["CODIGO"], df["Es_Frac"]))
    alt_col = "ProveedorExtra2" if extra else "Proveedor2"
    alt = dict(zip(df["CODIGO"], df[alt_col].astype(str).str.strip()))
    for key, prods in checks.items():
        for cod, var in prods.items():
            e = {}
            if rng.random() < 0.15:
                var.set(False)
                e["off"] = True
            if rng.random() < 0.25:
                paso = 0.5 if frac.get(cod) else 1.0
                cv = cantidades[key][cod]
                v = cv.get()
                for _ in range(rng.randint(1, 3)):
                    v = max(0.0, round((v + rng.choice([-1, 1]) * paso) * 100) / 100)
                cv.set(v)
                e["qty"] = v
            if cod in prov_override and rng.random() < 0.4:
                prov_override[cod].set(alt[cod])
                e["prov"] = alt[cod]
            if e:
                ed[(key, cod)] = e
    return ed


def payload_web(review, ediciones, mode, location, week):
    """Lo mismo que manda la pantalla web al tocar Generar (orders.js), con las
    mismas ediciones aplicadas."""
    items = []
    for it in review["items"]:
        e = ediciones.get((it["supplier"], it["sku"]), {})
        if e.get("off"):
            continue
        qty = e.get("qty", it["final_qty"])
        if qty <= 0:
            continue
        items.append({"supplier": e.get("prov", it["supplier"]), "product": it["product"],
                      "stock_real": it["stock_real"], "es_frac": it["es_frac"], "qty": qty})
    return {"mode": mode, "location": location, "week": week, "items": items}


def cobertura(cob, df, archivos):
    if df is None or df.empty:
        return
    if archivos:
        cob["semanal_con_pedido"] += 1
    cob["filas_fraccionados"] += int(df["Es_Frac"].sum())
    cob["filas_ambos_proveedores"] += int((df["hab_p1"] & df["hab_p2"]).sum())
    cob["filas_solo_p2"] += int((~df["hab_p1"] & df["hab_p2"]).sum())
    cob["filas_codigo_repetido"] += int(df["CODIGO"].duplicated(keep=False).sum())


# ---------------------------------------------------------------- casos armados

def armar_caso(base: dict, rng: random.Random) -> dict:
    """Copia de la planilla con un subconjunto de productos y datos raros a
    proposito (bordes del umbral, comas, x100g, proveedores mal escritos...)."""
    g = copy.deepcopy(base)
    sr_h, st_h, pv_h = g[H_SR][0], g[H_ST][0], g[H_PV][0]
    st_rows = rng.sample(g[H_ST][1:], k=min(250, len(g[H_ST]) - 1))
    codigos = {r[st_h.index("CODIGO")].strip() for r in st_rows}
    sr_rows = [r for r in g[H_SR][1:] if r[1].strip() in codigos]
    pv_rows = g[H_PV][1:]
    provs = [r[0] for r in pv_rows if r[0].strip()]

    i_prod, i_isj, i_p1, i_p2, i_cod, i_iet = (st_h.index(c) for c in
        ["Producto", "Stock Ideal San Jorge", "Proveedor", "Proveedor 2", "CODIGO", "Stock Ideal El Trebol"])
    sr_por_cod = {r[1].strip(): r for r in sr_rows}

    for r in st_rows:
        x = rng.random()
        if x < 0.10:
            r[i_prod] = r[i_prod] + rng.choice([" x100g", " X 100 G", " X100GR", " x 100g"])
        for i_id in (i_isj, i_iet):
            if rng.random() < 0.25:
                r[i_id] = rng.choice(["1", "", "0", "2,5", "pide mela", "3.0", "10", "7", " 4 ", "15", "1.0"])
        if rng.random() < 0.08:
            r[i_p1] = rng.choice(["", "PROVEEDOR INEXISTENTE", r[i_p1].lower(), r[i_p1] + " S.A.",
                                  r[i_p1] + " SRL", r[i_p1].replace("A", "Á", 1), " " + r[i_p1] + " "])
        if rng.random() < 0.20:
            r[i_p2] = rng.choice(provs + [""])
        if rng.random() < 0.03:
            r[i_cod] = rng.choice([" " + r[i_cod] + " ", r[i_cod] + ".0"])
        if rng.random() < 0.03:
            r[i_cod] = rng.choice(st_rows)[i_cod]  # codigo repetido
        # stock real: bordes del umbral y valores raros
        s = sr_por_cod.get(r[i_cod].strip())
        if s is not None and rng.random() < 0.5:
            col = rng.choice([2, 3])
            ideal_txt = r[i_isj if col == 2 else i_iet].replace(",", ".").strip()
            try:
                ideal = float(ideal_txt)
            except ValueError:
                ideal = 5.0
            s[col] = rng.choice([
                "0", "-3", "", "abc", "2,5", "1.0",
                str(ideal * rng.choice([0.3, 0.5, 1.0, 0.25])),  # justo en el borde
                f"{rng.uniform(0, ideal * 12):.2f}", str(rng.randint(0, 40)),
            ])

    # productos que Dux ya no tiene (no estan en la hoja de stock real)
    sr_rows = [r for r in sr_rows if rng.random() > 0.05]

    for r in pv_rows:
        if rng.random() < 0.15:
            r[pv_h.index("semana")] = rng.choice(["1, 3", "0", "", "2,4", "1,2,3,4", "3 ", "1", "4", "2"])

    g[H_ST] = [st_h] + st_rows
    g[H_SR] = [sr_h] + sr_rows
    g[H_PV] = [pv_h] + pv_rows
    return g


def codigos_unicos(g: dict) -> dict:
    h = g[H_ST][0]
    i = h.index("CODIGO")
    vistos = Counter()
    for r in g[H_ST][1:]:
        c = r[i].strip()
        vistos[c] += 1
        if vistos[c] > 1:
            r[i] = f"{c}-rep{vistos[c]}"
    return g


# ---------------------------------------------------------------- main

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--casos", type=int, default=300)
    ap.add_argument("--semilla", type=int, default=20261205)
    ap.add_argument("--mutante", action="store_true")
    ap.add_argument("--sin-codigos-repetidos", action="store_true",
                    help="vuelve unicos los codigos repetidos de la hoja Stock")
    args = ap.parse_args()

    desk, app, errores, carpetas = cargar_local()
    so, sc, ox, osv = cargar_web()
    ctx = (desk, app, errores, carpetas, so, sc, ox, osv)

    if args.mutante:
        # rompe la web a proposito: "X100GR" en mayuscula deja de contar como fraccionado
        import re
        so.es_frac = lambda n: bool(re.search(r"x\s*100\s*g", str(n)))
        print("MUTANTE ACTIVO: la web tiene un error a proposito. El resultado DEBE dar diferencias.")

    base = json.loads(Path(ultima_copia()).read_text(encoding="utf-8"))
    if args.sin_codigos_repetidos:
        global armar_caso
        _armar = armar_caso
        armar_caso = lambda b, r: codigos_unicos(_armar(b, r))  # noqa: E731
        base = codigos_unicos(base)
    rng = random.Random(args.semilla)
    tareas = []
    for loc in SLUG:
        for sem in (1, 2, 3, 4):
            tareas.append(("planilla real", None, "semanal", loc, sem, 0.3, False))
            tareas.append(("planilla real", None, "extra", loc, sem, 0.3, False))
        for prov in desk.listar_proveedores_registrados():
            tareas.append(("planilla real", None, "puntual", loc, prov, 0.3, False))
        tareas.append(("planilla real", None, "control", loc, 8, None, False))
        tareas.append(("planilla real", None, "control", loc, 50, None, False))
    for n in range(args.casos):
        semilla = rng.randrange(10**9)
        loc = rng.choice(list(SLUG)); sem = rng.randint(1, 4)
        umbral = rng.choice([0.0, 0.25, 0.3, 0.3, 0.5, 1.0])
        editar = rng.random() < 0.5
        tareas.append((f"caso {n + 1}", semilla, "semanal", loc, sem, umbral, editar))
        tareas.append((f"caso {n + 1}", semilla, "extra", loc, sem, umbral, editar))
        tareas.append((f"caso {n + 1}", semilla, "control", loc, rng.choice([8, 20, 50]), None, False))
        tareas.append((f"caso {n + 1}", semilla, "puntual", loc, "?", umbral, editar))

    total = Counter()
    fallas = []
    t0 = time.time()
    grilla_actual = None
    for i, (nombre, semilla, tipo, loc, sem, umbral, editar) in enumerate(tareas, 1):
        if semilla != grilla_actual:
            GRILLAS.clear()
            GRILLAS.update(base if semilla is None else armar_caso(base, random.Random(semilla)))
            grilla_actual = semilla
        rng_ed = random.Random(f"{semilla}-{tipo}")
        try:
            if tipo == "semanal":
                r = correr_semanal(ctx, loc, sem, umbral, rng_ed, editar)
            elif tipo == "extra":
                r = correr_extra(ctx, loc, sem, umbral, rng_ed, editar)
            elif tipo == "puntual":
                if sem == "?":  # proveedor al azar de la planilla del caso
                    sem = random.Random(semilla).choice(desk.listar_proveedores_registrados())
                r = correr_puntual(ctx, loc, sem, umbral, rng_ed, editar)
            else:
                r = correr_control(ctx, loc, sem)
        except Exception:  # noqa: BLE001
            r = {"dif": ["el comparador se rompio: " + traceback.format_exc(limit=3)], "cob": Counter()}
        total.update(r["cob"])
        total[f"corridas_{tipo}"] += 1
        if editar:
            total["corridas_con_cambios_de_tati"] += 1
        if r["dif"]:
            fallas.append({"caso": nombre, "semilla": semilla, "tipo": tipo, "sucursal": loc,
                           "semana": sem, "umbral": umbral, "cambios": editar, "diferencias": r["dif"][:10]})
        if i % 50 == 0:
            print(f"  {i}/{len(tareas)}  ({time.time() - t0:.0f}s)  fallas: {len(fallas)}", flush=True)

    informe = {"copia": Path(ultima_copia()).name, "corridas": len(tareas), "fallas": len(fallas),
               "cobertura": dict(total), "detalle_fallas": fallas, "mutante": args.mutante}
    marca = "".join(x for x, on in (("_mutante", args.mutante), ("_sinrepetidos", args.sin_codigos_repetidos)) if on)
    salida = AQUI / "_datos" / f"informe_{time.strftime('%Y-%m-%d_%H%M%S')}{marca}.json"
    salida.write_text(json.dumps(informe, ensure_ascii=False, indent=1, default=str), encoding="utf-8")

    print(f"\nCorridas: {len(tareas)}  |  con diferencias: {len(fallas)}  |  {time.time() - t0:.0f}s")
    print("Cobertura:", dict(total))
    for f in fallas[:15]:
        print(f"- {f['caso']} {f['tipo']} {f['sucursal']} sem{f['semana']} umbral={f['umbral']} "
              f"cambios={f['cambios']}: {f['diferencias'][0][:300]}")
    print(salida)
    app.destroy()


if __name__ == "__main__":
    main()
