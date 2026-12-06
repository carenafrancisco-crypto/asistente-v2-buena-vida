"""Comparador del boton "Sincronizar con Dux": app web vs app local (v4.17).

Las dos apps corren su codigo real (bajada de Dux + procesar + escribir la planilla)
contra COPIAS: la planilla congelada (copiar_planilla.py) y una bajada de Dux
congelada (congelar_dux.py). Nada sale de la compu:
  - las llamadas a Dux devuelven las paginas congeladas (cualquier pedido real a
    internet tira error);
  - la "planilla" es un libro falso en memoria: se compara celda por celda lo que
    cada app le escribiria a cada hoja, y en que orden;
  - el backup de la web va a una carpeta temporal.

Casos: la bajada real + casos armados (productos nuevos y borrados en Dux, codigos
con espacios o ceros adelante, deshabilitados, costos y stocks raros, Dux que corta
la descarga o no informa el total).

Uso:
  python -I scripts/comparador/comparar_sync.py              # real + 200 casos
  python -I scripts/comparador/comparar_sync.py --casos 50 --mutante
"""
import argparse
import copy
import glob
import importlib.util
import json
import random
import sys
import tempfile
import time
import traceback
from collections import Counter
from pathlib import Path

import pandas as pd

AQUI = Path(__file__).resolve().parent
RAIZ_WEB = AQUI.parents[1]
LOCAL_PY = RAIZ_WEB.parent / "app local" / "app_buena_vida_v4_17.py"
sys.path.insert(0, str(RAIZ_WEB))

H_SR, H_ST = "Stock real y codigos de product", "Stock"

GRILLAS: dict = {}   # planilla del caso: {hoja: [[str]]}
PAGINAS: dict = {}   # Dux del caso: {offset: respuesta}
ESCRITO: list = []   # (hoja, valores, filas, columnas) en el orden en que se escribe

time.sleep = lambda s: None  # las esperas entre paginas de Dux no hacen falta aca


def _prohibido(*a, **k):
    raise RuntimeError("COMPARADOR: se intento salir a internet o escribir algo real")


# ---------------------------------------------------------------- planilla y Dux falsos

class HojaFalsa:
    def __init__(self, nombre):
        self.nombre = nombre
        self.valores = None

    def get_all_values(self):
        return copy.deepcopy(GRILLAS[self.nombre])

    def update(self, *a, **k):
        # local: update("A1", valores, ...) / web: update(values=..., range_name="A1", ...)
        self.valores = k["values"] if "values" in k else a[1]

    def resize(self, rows, cols):
        ESCRITO.append((self.nombre, self.valores, rows, cols))
        GRILLAS[self.nombre] = [list(f)[:cols] for f in self.valores[:rows]]


class LibroFalso:
    def worksheet(self, nombre):
        return HojaFalsa(nombre)


class ClienteFalso:
    def open_by_key(self, _key):
        return LibroFalso()


def dux_falso(endpoint, params):
    if endpoint != "items":
        _prohibido()
    return copy.deepcopy(PAGINAS[str((params or {}).get("offset", 0))])


# ---------------------------------------------------------------- las dos apps

def cargar_local():
    spec = importlib.util.spec_from_file_location("local_v417_sync", LOCAL_PY)
    desk = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(desk)
    desk._init_drive = lambda: True
    desk._drive_ok = True
    desk._spreadsheet = LibroFalso()
    desk.requests.get = _prohibido
    desk._drive_upload_file = _prohibido
    desk._get_drive_service = _prohibido
    desk._guardar_pedidos_en_drive = _prohibido
    desk.dux_get = lambda token, endpoint, params=None, cancelar_flag=None, intentos=5: dux_falso(endpoint, params)
    desk.webbrowser.open = lambda *a, **k: None
    desk.messagebox.showinfo = lambda *a, **k: None
    desk.messagebox.showwarning = lambda *a, **k: None
    desk.messagebox.showerror = lambda *a, **k: None
    desk.messagebox.askyesno = lambda *a, **k: False
    desk.App._avisar_si_algo_anda_mal = lambda self: None
    app = desk.App()
    app.withdraw()
    return desk, app


def cargar_web():
    from app.core import google_sheets as gs
    from app.services import dux_sync_service as ds

    gs._get_read_client = lambda _p: ClienteFalso()
    gs.Credentials = type("C", (), {"from_service_account_file": staticmethod(lambda *a, **k: None)})
    gs.gspread = type("G", (), {"authorize": staticmethod(lambda _c: ClienteFalso())})
    ds.httpx.get = _prohibido
    ds._dux_get = lambda settings, endpoint, params, cancel_flag, intentos=5: dux_falso(endpoint, params)
    ds.BACKUP_ROOT = Path(tempfile.mkdtemp(prefix="cmp_sync_backup_"))
    if not ds.get_settings().dux_token:
        ds.get_settings().dux_token = "token-falso"
    return gs, ds


def correr_local(desk, app):
    ESCRITO.clear()
    errores = []
    app._sync_log_write = lambda t: None
    app._sync_error = lambda m: errores.append(m)
    try:
        df = desk.dux_importar_stock("token-falso", log_fn=lambda t: None)
    except Exception as e:  # noqa: BLE001
        return {"error": f"{type(e).__name__}: {e}", "escrito": list(ESCRITO)}
    app._sync_procesar(df)
    return {"error": errores[0] if errores else None, "escrito": list(ESCRITO)}


def correr_web(gs, ds):
    ESCRITO.clear()
    gs.invalidate_sheet_cache()
    try:
        ds.run_dux_sync()
        err = None
    except Exception as e:  # noqa: BLE001
        err = f"{type(e).__name__}: {e}"
    return {"error": err, "escrito": list(ESCRITO)}


def comparar(loc, web):
    dif = []
    if bool(loc["error"]) != bool(web["error"]):
        return [f"error solo en un lado: local={loc['error']} web={web['error']}"]
    if [(h, f, c) for h, _, f, c in loc["escrito"]] != [(h, f, c) for h, _, f, c in web["escrito"]]:
        dif.append("hojas escritas distintas: local=" + str([(h, f, c) for h, _, f, c in loc["escrito"]])
                   + " web=" + str([(h, f, c) for h, _, f, c in web["escrito"]]))
        return dif
    for (h, va, _, _), (_, vb, _, _) in zip(loc["escrito"], web["escrito"]):
        for i in range(max(len(va), len(vb))):
            ra = va[i] if i < len(va) else None
            rb = vb[i] if i < len(vb) else None
            if ra != rb:
                dif.append(f"{h} fila {i + 1}: local={ra} web={rb}")
                if len(dif) > 10:
                    return dif
    return dif


# ---------------------------------------------------------------- casos armados

def items_de(paginas):
    return [it for k in sorted(paginas, key=int) for it in paginas[k].get("results", [])]


def paginar(items, molde, limit, total=None):
    out = {}
    for n, off in enumerate(range(0, max(len(items), 1), limit)):
        pag = copy.deepcopy(molde)
        pag["results"] = items[off:off + limit]
        pag["paging"] = dict(molde.get("paging") or {}, total=len(items) if total is None else total)
        out[str(off)] = pag
    return out


def armar_caso(base_dux, base_planilla, rng):
    limit = base_dux["limit"]
    molde = {k: v for k, v in base_dux["paginas"]["0"].items() if k != "results"}
    items = copy.deepcopy(items_de(base_dux["paginas"]))
    planilla = copy.deepcopy(base_planilla)

    if rng.random() < 0.1:
        rng.shuffle(items)
    for _ in range(rng.randint(0, 15)):  # borrados en Dux
        if items:
            items.pop(rng.randrange(len(items)))
    for n in range(rng.randint(0, 12)):  # nuevos en Dux
        nuevo = copy.deepcopy(rng.choice(items))
        nuevo["cod_item"] = rng.choice([f"9{n}{rng.randint(100, 999)}", f"  77{n}  ", f"000{rng.randint(1, 99)}", f"N-{n}"])
        nuevo["item"] = rng.choice(["PRODUCTO NUEVO X100G", "  Nuevo con espacios  ", "Ñandu cafe 500g", ""])
        items.insert(rng.randrange(len(items) + 1), nuevo)
    for it in rng.sample(items, k=min(len(items), rng.randint(0, 40))):
        cambio = rng.randrange(9)
        if cambio == 0:
            it["habilitado"] = rng.choice(["N", "n", " s ", None, "S"])
        elif cambio == 1:
            it["costo"] = rng.choice([None, "", "12,5", "abc", "100.5", -3, 0])
        elif cambio == 2:
            it.pop("stock", None)
        elif cambio == 3:
            for d in it.get("stock") or []:
                d["stock_real"] = rng.choice([None, -4, "3,5", "7", 2.25, "x"])
        elif cambio == 4:
            it["proveedor"] = rng.choice([None, {}, {"proveedor": None}, {"proveedor": "  OTRO SA "}])
        elif cambio == 5:
            it["cod_item"] = " " + str(it.get("cod_item", "")) + " "
        elif cambio == 6:
            it.pop("cod_item", None)
        elif cambio == 7:
            it["stock"] = (it.get("stock") or []) + [{"id": 12755, "stock_real": 99}]
        else:
            it["item"] = None

    # planilla: filas de Stock que faltan (vuelven como nuevas) o con espacios en el codigo
    st = planilla[H_ST]
    i_cod = st[0].index("CODIGO")
    for _ in range(rng.randint(0, 10)):
        if len(st) > 2:
            st.pop(rng.randrange(1, len(st)))
    for f in rng.sample(st[1:], k=min(len(st) - 1, rng.randint(0, 5))):
        f[i_cod] = rng.choice([" " + f[i_cod], f[i_cod] + " ", f[i_cod].lstrip("0")])

    paginas = paginar(items, molde, limit)
    falla = rng.random()
    if falla < 0.05:  # Dux no informa el total
        for p in paginas.values():
            p["paging"].pop("total", None)
    elif falla < 0.10 and len(paginas) > 2:  # Dux corta una pagina del medio
        k = rng.choice(sorted(paginas, key=int)[:-1])
        paginas[k]["results"] = paginas[k]["results"][:rng.randint(0, limit - 1)]
    elif falla < 0.13:  # Dux dice que hay mas de los que entrega
        for p in paginas.values():
            p["paging"]["total"] = len(items) + rng.randint(1, 30)
    return paginas, planilla


def caso_sin_cambios(base_dux, base_planilla):
    """Dux y la hoja Stock con los mismos codigos: no hay nuevos ni borrados."""
    planilla = copy.deepcopy(base_planilla)
    st = planilla[H_ST]
    i_cod = st[0].index("CODIGO")
    en_stock = {f[i_cod].strip() for f in st[1:]}
    items = [it for it in items_de(base_dux["paginas"])
             if str(it.get("habilitado", "S")).strip().upper() == "S"
             and str(it.get("cod_item", "")).strip() in en_stock]
    en_dux = {str(it.get("cod_item", "")).strip() for it in items}
    planilla[H_ST] = [st[0]] + [f for f in st[1:] if f[i_cod].strip() in en_dux]
    molde = {k: v for k, v in base_dux["paginas"]["0"].items() if k != "results"}
    return paginar(items, molde, base_dux["limit"]), planilla


def ultima(patron):
    copias = sorted(glob.glob(str(AQUI / "_datos" / patron)))
    if not copias:
        sys.exit(f"Falta {patron} en _datos: correr copiar_planilla.py y congelar_dux.py")
    return copias[-1]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--casos", type=int, default=200)
    ap.add_argument("--semilla", type=int, default=20261206)
    ap.add_argument("--mutante", action="store_true")
    args = ap.parse_args()

    base_planilla = json.loads(Path(ultima("planilla_*.json")).read_text(encoding="utf-8"))
    base_dux = json.loads(Path(ultima("dux_*.json")).read_text(encoding="utf-8"))
    GRILLAS.update(copy.deepcopy(base_planilla))
    desk, app = cargar_local()
    gs, ds = cargar_web()

    if args.mutante:
        # rompe la web a proposito: el stock negativo deja de pasar a 0. DEBE dar diferencias.
        original = ds._dux_importar_stock

        def _roto(settings, log, cancel_flag):
            df = original(settings, log, cancel_flag)
            df["Stock Real San Jorge"] = df["Stock Real San Jorge"] + 0.5
            return df
        ds._dux_importar_stock = _roto
        print("MUTANTE ACTIVO: la web tiene un error a proposito. El resultado DEBE dar diferencias.")

    rng = random.Random(args.semilla)
    casos = [("dux y planilla reales", None), ("sin cambios en el catalogo", "igual")]
    casos += [(f"caso {n + 1}", rng.randrange(10**9)) for n in range(args.casos)]
    fallas, cob = [], Counter()
    t0 = time.time()
    for i, (nombre, semilla) in enumerate(casos, 1):
        if semilla is None:
            paginas, planilla = base_dux["paginas"], base_planilla
        elif semilla == "igual":
            paginas, planilla = caso_sin_cambios(base_dux, base_planilla)
        else:
            paginas, planilla = armar_caso(base_dux, base_planilla, random.Random(semilla))
        try:
            PAGINAS.clear(); PAGINAS.update(copy.deepcopy(paginas))
            GRILLAS.clear(); GRILLAS.update(copy.deepcopy(planilla))
            loc = correr_local(desk, app)
            PAGINAS.clear(); PAGINAS.update(copy.deepcopy(paginas))
            GRILLAS.clear(); GRILLAS.update(copy.deepcopy(planilla))
            web = correr_web(gs, ds)
            dif = comparar(loc, web)
        except Exception:  # noqa: BLE001
            dif = ["el comparador se rompio: " + traceback.format_exc(limit=4)]
            loc = {"error": None, "escrito": []}
        cob["con_error_en_ambos" if loc["error"] else "escribio"] += 1
        cob["escribio_hoja_Stock"] += any(h == H_ST for h, *_ in loc["escrito"])
        if semilla == "igual" and not loc["error"]:
            cob["sin_cambios_no_toco_Stock"] += not any(h == H_ST for h, *_ in loc["escrito"])
        if dif:
            fallas.append({"caso": nombre, "semilla": semilla, "diferencias": dif[:10]})
        if i % 25 == 0:
            print(f"  {i}/{len(casos)}  ({time.time() - t0:.0f}s)  fallas: {len(fallas)}", flush=True)

    informe = {"planilla": Path(ultima("planilla_*.json")).name, "dux": Path(ultima("dux_*.json")).name,
               "casos": len(casos), "fallas": len(fallas), "cobertura": dict(cob),
               "detalle_fallas": fallas, "mutante": args.mutante}
    salida = AQUI / "_datos" / f"informe_sync_{time.strftime('%Y-%m-%d_%H%M%S')}{'_mutante' if args.mutante else ''}.json"
    salida.write_text(json.dumps(informe, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    print(f"\nCasos: {len(casos)}  |  con diferencias: {len(fallas)}  |  {time.time() - t0:.0f}s")
    print("Cobertura:", dict(cob))
    for f in fallas[:10]:
        print(f"- {f['caso']}: {f['diferencias'][0][:300]}")
    print(salida)
    app.destroy()


if __name__ == "__main__":
    main()
