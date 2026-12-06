"""Pantalla de pedidos de Buena Vida (asistente v2).

Una sola pagina: sucursal -> 4 semanas -> proveedores -> pedido -> carrito, con el chat de Claude.
No calcula nada propio y no reemplaza a nadie: usa lo que ya anda.

  - El pedido lo calcula la app web (`app web`, diff 0 contra la desktop) por HTTP.
  - Los Excel se guardan donde y como los guarda la desktop, asi el piloto y armar.js los encuentran.
  - El carrito lo arma `armar.js` del piloto, con todos sus frenos.
  - El estado se lee de los archivos que ya escriben las herramientas viejas.

Solo escucha en 127.0.0.1: el chat maneja la PC y no tiene que salir a la red.
"""
import glob
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import unicodedata
import urllib.error
import urllib.request
import uuid
import zipfile
from datetime import datetime, timedelta, timezone
from io import BytesIO
from pathlib import Path

import uvicorn
from fastapi import Body, FastAPI, HTTPException
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from openpyxl import Workbook

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parents[1]
ASIST = Path(os.environ.get("BV_ASISTENTE") or RAIZ / "asistente para carga de productos en paginas de proveedores")
PILOTO = ASIST / "piloto-pedido"
ESTADO = Path(os.environ.get("BV_ESTADO") or AQUI / "estado")
ESCRITORIO = Path(os.environ.get("BV_ESCRITORIO") or Path(os.environ.get("USERPROFILE") or Path.home()) / "Desktop")
APPWEB = os.environ.get("BV_APPWEB", "http://127.0.0.1:8000").rstrip("/")
# Para usar la app del servidor (erp.buenavidaonline.com): la llave del piloto, nunca en git.
APPWEB_TOKEN = os.environ.get("BV_APPWEB_TOKEN", "")
BACKEND = os.environ.get("BV_BACKEND", "http://127.0.0.1:8765").rstrip("/")
PUERTO = int(os.environ.get("BV_PUERTO_V2", "8770"))
PY = sys.executable
SHEET_ID = "1Isz4MZANJNHm_NUhZH2VTuyENli8LUXykWdSL_-oO0I"
UMBRAL = 0.3
MODELO_CHAT = os.environ.get("BV_MODELO_CHAT", "claude-opus-5-5")

SUCURSALES = {
    "el-trebol": {"nombre": "El Trebol", "mayus": "EL TREBOL", "puerto": 9222},
    "san-jorge": {"nombre": "San Jorge", "mayus": "SAN JORGE", "puerto": 9223},
}

ESTADO.mkdir(parents=True, exist_ok=True)
_lock = threading.RLock()


# ---------------------------------------------------------------- utilidades

def normalizar_proveedor(nombre):
    """Igual que la desktop: asi se cruzan los nombres de la hoja Stock y de proveedores datos."""
    s = str(nombre or "").strip().upper()
    if not s:
        return ""
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode("ascii")
    s = re.sub(r"\([^)]*\)", " ", s)
    s = re.sub(r"[.,;:_/-]+", " ", s)
    s = re.sub(r"\bS\s*A\s*S\b", " ", s)
    s = re.sub(r"\bS\s*R\s*L\b", " ", s)
    s = re.sub(r"\bS\s*A\b", " ", s)
    s = re.sub(r"\bSOCIEDAD ANONIMA\b", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def nombre_archivo(proveedor):
    """Igual que generar_excel_pedido de la desktop."""
    return "PEDIDO - " + re.sub(r'[\\/*?:"<>|]', "_", str(proveedor)) + ".xlsx"


def semana_actual(hoy=None):
    """Igual que sem_actual de la desktop: del 29 al 31 es semana 4."""
    dia = (hoy or datetime.now()).day
    return min((dia - 1) // 7 + 1, 4)


def parse_semanas(valor):
    s = str(valor or "").strip()
    if s in ("", "0"):
        return []
    return sorted({int(x) for x in re.split(r"[,\s;/]+", s) if x.isdigit() and 1 <= int(x) <= 4})


def http(metodo, url, datos=None, timeout=60, crudo=False):
    cuerpo = None
    headers = {}
    if datos is not None:
        cuerpo = json.dumps(datos).encode("utf-8")
        headers["Content-Type"] = "application/json"
    if APPWEB_TOKEN and url.startswith(APPWEB):
        headers["X-BV-Token"] = APPWEB_TOKEN
    req = urllib.request.Request(url, data=cuerpo, method=metodo, headers=headers)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        contenido = r.read()
    return contenido if crudo else json.loads(contenido.decode("utf-8"))


def anda(url, timeout=2):
    try:
        urllib.request.urlopen(url, timeout=timeout).read()
        return True
    except Exception:
        return False


def leer_json(ruta, defecto):
    try:
        return json.loads(Path(ruta).read_text(encoding="utf-8"))
    except Exception:
        return defecto


def guardar_json(ruta, datos):
    ruta = Path(ruta)
    tmp = ruta.with_suffix(ruta.suffix + ".tmp")
    tmp.write_text(json.dumps(datos, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, ruta)


def suc(codigo):
    if codigo not in SUCURSALES:
        raise HTTPException(400, "Sucursal desconocida.")
    return SUCURSALES[codigo]


# ---------------------------------------------------------------- planilla

_cache_prov = {"t": 0, "datos": None}


def proveedores_hoja():
    """Hoja `proveedores datos`, leida cruda (sin convertir "1,2" en 12). Cache de 60 s."""
    with _lock:
        if _cache_prov["datos"] is not None and time.time() - _cache_prov["t"] < 60:
            return _cache_prov["datos"]
    import gspread
    from google.oauth2.service_account import Credentials

    creds = glob.glob(str(RAIZ / "app local" / "glass-setting-*.json"))
    if not creds:
        raise RuntimeError("No encuentro la llave de la planilla (app local/glass-setting-*.json).")
    gc = gspread.authorize(Credentials.from_service_account_file(
        creds[0], scopes=["https://www.googleapis.com/auth/spreadsheets.readonly"]))
    filas = gc.open_by_key(SHEET_ID).worksheet("proveedores datos").get_all_values()
    cab = [c.strip().lower() for c in filas[0]]

    def col(*nombres):
        for n in nombres:
            if n in cab:
                return cab.index(n)
        return None

    i_prov, i_sem, i_met, i_wsp = col("proveedor"), col("semana"), col("metodo de pedido"), col("whatsapp")
    datos = []
    for f in filas[1:]:
        nombre = f[i_prov].strip() if i_prov is not None and i_prov < len(f) else ""
        if not nombre:
            continue
        datos.append({
            "nombre": nombre,
            "clave": normalizar_proveedor(nombre),
            "semanas": parse_semanas(f[i_sem] if i_sem is not None and i_sem < len(f) else ""),
            "metodo": (f[i_met].strip().lower() if i_met is not None and i_met < len(f) else ""),
            "whatsapp": (f[i_wsp].strip() if i_wsp is not None and i_wsp < len(f) else ""),
        })
    with _lock:
        _cache_prov.update(t=time.time(), datos=datos)
    return datos


# ---------------------------------------------------------------- calculo (app web)

_cache_review = {}


def revision(sucursal, semana, fresco=False):
    """El pedido de la semana segun la app web. Cache de 60 s (la planilla tambien tiene 60 s)."""
    clave = (sucursal, semana)
    with _lock:
        c = _cache_review.get(clave)
        if c and not fresco and time.time() - c[0] < 60:
            return c[1]
    url = f"{APPWEB}/api/orders/review?mode=weekly&location={sucursal}&week={semana}&threshold={UMBRAL}"
    try:
        datos = http("GET", url, timeout=120)
    except Exception as exc:
        raise HTTPException(503, f"La calculadora de pedidos no responde ({exc}). Cerra y volve a abrir la pantalla.")
    with _lock:
        _cache_review[clave] = (time.time(), datos)
    return datos


def chequear_appweb():
    """Si la app web no esta leyendo la planilla real, calcula con datos de prueba: eso es un pedido falso."""
    try:
        h = http("GET", f"{APPWEB}/health", timeout=5)
    except Exception:
        return False, "La calculadora de pedidos esta apagada."
    if h.get("data_backend") != "sheets":
        return False, f"La calculadora no esta leyendo la planilla real (dice '{h.get('data_backend')}')."
    return True, ""


# ---------------------------------------------------------------- cambios de Tati (tildes y cantidades)

AJUSTES = ESTADO / "ajustes.json"


def ajustes_de(sucursal, semana):
    return leer_json(AJUSTES, {}).get(f"{sucursal}|{semana}", {})


def items_semana(sucursal, semana):
    """Productos de la semana con los cambios de Tati aplicados. Cada uno con su proveedor efectivo."""
    rev = revision(sucursal, semana)
    aj = ajustes_de(sucursal, semana)
    salida = []
    for it in rev.get("items", []):
        a = aj.get(it["sku"], {})
        prov = a.get("proveedor") or it["supplier"]
        qty = a.get("qty", it["final_qty"])
        salida.append({
            "sku": it["sku"],
            "producto": it["product"],
            "proveedor": prov,
            "proveedor_original": it["supplier"],
            "alternativo": it.get("alt_supplier") or "",
            "stock_real": it["stock_real"],
            "stock_real_txt": it.get("stock_real_str", ""),
            "stock_ideal": it["stock_ideal"],
            "es_frac": it.get("es_frac", False),
            "paso": it.get("step", 1.0),
            "qty": qty,
            "qty_original": it["final_qty"],
            "incluir": a.get("incluir", True),
            "costo": it.get("unit_cost", 0) or 0,
            "cambiado": bool(a),
        })
    return salida


# ---------------------------------------------------------------- carritos y estado

def carritos():
    return leer_json(PILOTO / "carritos.json", {}).get("carritos", {})


def motor_de(nombre_prov, sucursal):
    """La entrada de carritos.json para este proveedor y sucursal, si tiene carga automatica."""
    mayus = SUCURSALES[sucursal]["mayus"]
    clave_prov = normalizar_proveedor(nombre_prov)
    for clave, c in carritos().items():
        excel = str(c.get("excel") or "")
        if c.get("sucursal") == mayus and normalizar_proveedor(excel[len("PEDIDO - "):-len(".xlsx")]) == clave_prov:
            return clave, c
    return None, None


RE_CARPETA = re.compile(r"^Pedido (semanal|extraordinario) - Semana (\S+) - (\d{4})-(\d{2})-(\d{2}) (\d{2})\.(\d{2})$")


def pedidos_en_escritorio(sucursal, dias=10):
    """{(semana, nombre de archivo): {ruta, fecha, carpeta}} con lo generado en los ultimos `dias`."""
    mayus = SUCURSALES[sucursal]["mayus"]
    limite = datetime.now() - timedelta(days=dias)
    hallados = {}
    for tipo in ("PEDIDOS GENERADOS", "PEDIDOS EXTRAORDINARIOS"):
        raiz = ESCRITORIO / f"{tipo} {mayus}"
        if not raiz.is_dir():
            continue
        for sub in raiz.iterdir():
            m = RE_CARPETA.match(sub.name)
            if not m or not sub.is_dir():
                continue
            fecha = datetime(*map(int, m.group(3, 4, 5, 6, 7)))
            if fecha < limite:
                continue
            semana = m.group(2)
            for x in sub.glob("PEDIDO - *.xlsx"):
                k = (semana, x.name)
                if k not in hallados or fecha > hallados[k]["fecha"]:
                    hallados[k] = {"ruta": str(x), "fecha": fecha, "carpeta": str(sub),
                                   "extra": m.group(1) == "extraordinario"}
    return hallados


def comprados():
    ruta = ASIST / "datos" / "pedidos_comprados.jsonl"
    salida = []
    if ruta.exists():
        for linea in ruta.read_text(encoding="utf-8").splitlines():
            try:
                salida.append(json.loads(linea))
            except json.JSONDecodeError:
                pass
    return salida


def estado_proveedor(nombre, sucursal, semana, escritorio, compras):
    mayus = SUCURSALES[sucursal]["mayus"]
    clave, c = motor_de(nombre, sucursal)
    gen = escritorio.get((str(semana), nombre_archivo(nombre)))
    est = {"generado": None, "armado": False, "comprado": None}
    if gen:
        est["generado"] = {"ruta": gen["ruta"], "fecha": gen["fecha"].strftime("%d/%m %H:%M"), "carpeta": gen["carpeta"]}
        if clave:
            marca = PILOTO / "listas" / f"{clave}.hecho"
            if marca.exists() and marca.read_text(encoding="utf-8").strip() == gen["ruta"]:
                est["armado"] = True
        desde = gen["fecha"].astimezone(timezone.utc)
        for r in compras:
            try:
                ts = datetime.fromisoformat(str(r.get("ts")).replace("Z", "+00:00"))
            except ValueError:
                continue
            mismo = (clave and r.get("clave") == clave) or (
                normalizar_proveedor(r.get("proveedor")) == normalizar_proveedor(nombre)
                and str(r.get("sucursal") or "").upper() == mayus)
            if mismo and ts >= desde:
                est["comprado"] = ts.astimezone().strftime("%d/%m %H:%M")
    return clave, c, est


def tipo_pedido(metodo, clave):
    if clave:
        return "auto"
    if "web" in metodo or "pagina" in metodo:
        return "web"
    if "excel" in metodo:
        return "excel"
    if "wsp" in metodo or "whats" in metodo:
        return "wsp"
    return "otro"


# ---------------------------------------------------------------- Excel (igual que la desktop)

def nota_de_control(alertas, localidad, fecha, semana, carpeta):
    """Port de generar_nota_control de la desktop v4.17."""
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
    ruta = Path(carpeta) / "NOTA DE CONTROL.xlsx"
    wb.save(ruta)
    return str(ruta)


def generar(sucursal, semana, proveedores):
    s = suc(sucursal)
    elegidos = {normalizar_proveedor(p) for p in proveedores}
    items = [it for it in items_semana(sucursal, semana)
             if normalizar_proveedor(it["proveedor"]) in elegidos and it["incluir"] and float(it["qty"] or 0) > 0]
    if not items:
        raise HTTPException(400, "No hay productos tildados para generar.")
    payload = {
        "location": sucursal, "mode": "weekly", "week": semana,
        "items": [{"supplier": it["proveedor"], "product": it["producto"], "stock_real": it["stock_real"],
                   "es_frac": it["es_frac"], "qty": it["qty"]} for it in items],
    }
    try:
        zbytes = http("POST", f"{APPWEB}/orders/export", payload, timeout=120, crudo=True)
    except Exception as exc:
        raise HTTPException(503, f"La calculadora no pudo armar los Excel ({exc}).")
    ahora = datetime.now()
    carpeta = ESCRITORIO / f"PEDIDOS GENERADOS {s['mayus']}" / f"Pedido semanal - Semana {semana} - {ahora:%Y-%m-%d %H.%M}"
    carpeta.mkdir(parents=True, exist_ok=True)
    archivos = []
    with zipfile.ZipFile(BytesIO(zbytes)) as z:
        for n in z.namelist():
            destino = carpeta / Path(n).name
            destino.write_bytes(z.read(n))
            archivos.append(str(destino))
    alertas = revision(sucursal, semana).get("alertas") or {}
    nota = nota_de_control(alertas, s["nombre"], ahora.strftime("%d/%m/%Y"), semana, carpeta)
    # Lo generado arranca de cero la proxima vez, como en la desktop.
    with _lock:
        todos = leer_json(AJUSTES, {})
        aj = todos.get(f"{sucursal}|{semana}", {})
        for it in items:
            aj.pop(it["sku"], None)
        todos[f"{sucursal}|{semana}"] = aj
        guardar_json(AJUSTES, todos)
    return {"carpeta": str(carpeta), "archivos": archivos, "nota": nota}


# ---------------------------------------------------------------- trabajos (armar carritos)

TRABAJOS = {}
_fila = []
_fila_evento = threading.Event()


def _traducir(lineas, codigo):
    """Lo que dijo armar.js, en una linea para Tati."""
    texto = "\n".join(lineas)
    if "FRENO:" in texto:
        frenos = [l.split("FRENO:", 1)[1].strip() for l in lineas if "FRENO:" in l]
        return "frenado", frenos[0]
    m = re.search(r"->\s+\d+ segundos\s+\((.+)\)", texto)
    if m:
        motivo = m.group(1)
        if "sesion vencida" in motivo:
            motivo += ". Entra a la pagina del proveedor en el navegador de pedidos, inicia sesion y volve a apretar."
        if "no pude subir" in motivo:
            motivo += ". El asistente no respondio."
        return "error", motivo
    if "El carrito dice exactamente lo que dice la lista" in texto or "Entraron todos los productos" in texto:
        return "listo", "Carrito armado. Revisalo y compra vos."
    if "OJO:" in texto:
        return "revisar", "Se armo, pero no entro todo. Revisa el recuadro del carrito antes de comprar."
    if codigo != 0:
        return "error", "Se corto antes de terminar. Mira el detalle."
    return "listo", "Termino."


def _correr_trabajo(t):
    t["estado"] = "corriendo"
    t["inicio"] = time.time()
    env = dict(os.environ)
    env["BV_BACKEND"] = BACKEND
    if os.environ.get("BV_ESCRITORIO"):
        env["USERPROFILE"] = str(ESCRITORIO.parent)
    try:
        p = subprocess.Popen(["node", "armar.js", t["clave"]], cwd=PILOTO, env=env,
                             stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                             creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        t["pid"] = p.pid
        for crudo in p.stdout:
            t["log"].append(crudo.decode("utf-8", "replace").rstrip())
        p.wait()
        t["estado"], t["resumen"] = _traducir(t["log"], p.returncode)
    except Exception as exc:
        t["estado"], t["resumen"] = "error", f"No pude arrancar el armado: {exc}"
    t["fin"] = time.time()


def _trabajador():
    while True:
        _fila_evento.wait()
        while True:
            with _lock:
                t = _fila.pop(0) if _fila else None
                if not _fila:
                    _fila_evento.clear()
            if t is None:
                break
            _correr_trabajo(t)


threading.Thread(target=_trabajador, daemon=True).start()


def prender_backend():
    if anda(f"{BACKEND}/api/health"):
        return True
    if os.environ.get("BV_NO_PRENDER"):
        return False
    subprocess.Popen([PY, str(ASIST / "app_local" / "server.py")], cwd=ASIST,
                     creationflags=getattr(subprocess, "CREATE_NEW_CONSOLE", 0) | 0x00000200)
    for _ in range(20):
        time.sleep(1)
        if anda(f"{BACKEND}/api/health"):
            return True
    return False


def prender_chrome(sucursal):
    s = SUCURSALES[sucursal]
    if anda(f"http://127.0.0.1:{s['puerto']}/json/version"):
        return True
    if os.environ.get("BV_NO_PRENDER"):
        return False
    candidatos = [Path(os.environ.get(v, "")) / "Google" / "Chrome" / "Application" / "chrome.exe"
                  for v in ("ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA")]
    chrome = next((c for c in candidatos if c.exists()), None)
    if not chrome:
        return False
    perfil = Path(os.environ["LOCALAPPDATA"]) / "BuenaVidaChromePedidos" / sucursal
    subprocess.Popen([str(chrome), f"--remote-debugging-port={s['puerto']}", f"--user-data-dir={perfil}",
                      "--no-first-run", "--no-default-browser-check", "about:blank"])
    for _ in range(15):
        time.sleep(1)
        if anda(f"http://127.0.0.1:{s['puerto']}/json/version"):
            # El recuadro del carrito: Chrome lo borra al cerrarse, se instala cada vez.
            subprocess.run(["node", "cargar-extension.js", str(s["puerto"])], cwd=PILOTO,
                           capture_output=True, timeout=60)
            return True
    return False


# ---------------------------------------------------------------- chat con Claude

CHAT = ESTADO / "chat.json"
PANTALLA = ESTADO / "pantalla.json"
INSTRUCCIONES = AQUI / "instrucciones_chat.md"
_chat = {"proc": None, "vivo": "", "actividad": [], "corriendo": False}


def chat_guardado():
    return leer_json(CHAT, {"sesion": None, "mensajes": []})


def contexto_pantalla():
    p = leer_json(PANTALLA, {})
    sucursal = p.get("sucursal") if p.get("sucursal") in SUCURSALES else "san-jorge"
    semana = p.get("semana") or semana_actual()
    lineas = [
        "[PANTALLA - lo que Tati tiene abierto ahora, armado por el servidor]",
        f"Fecha: {datetime.now():%d/%m/%Y %H:%M}. Semana del mes: {semana_actual()}.",
        f"Sucursal elegida: {SUCURSALES[sucursal]['nombre']} (codigo {sucursal}). Mirando la semana {semana}.",
    ]
    prov = p.get("proveedor")
    if prov:
        clave, _ = motor_de(prov, sucursal)
        lineas.append(f"Proveedor abierto: {prov}" + (f" (carrito automatico: {clave})" if clave else " (sin carga automatica)"))
        try:
            its = [it for it in items_semana(sucursal, int(semana)) if normalizar_proveedor(it["proveedor"]) == normalizar_proveedor(prov)]
            lineas.append(f"Productos en pantalla ({len(its)}): sku | producto | stock | ideal | a pedir | tildado | cambiado por Tati")
            for it in its[:120]:
                lineas.append(f"  {it['sku']} | {it['producto']} | {it['stock_real_txt']} | {it['stock_ideal']:g} | {it['qty']:g} | "
                              f"{'si' if it['incluir'] else 'NO'} | {'si' if it['cambiado'] else ''}")
        except HTTPException as exc:
            lineas.append(f"(No pude leer el pedido: {exc.detail})")
    ult = sorted(TRABAJOS.values(), key=lambda t: t["creado"])[-3:]
    for t in ult:
        lineas.append(f"Armado de carrito {t['clave']}: {t['estado']} - {t.get('resumen') or ''}")
    lineas.append("[FIN PANTALLA]")
    return "\n".join(lineas)


def _correr_chat(mensaje):
    datos = chat_guardado()
    nueva = not datos.get("sesion")
    if nueva:
        datos["sesion"] = str(uuid.uuid4())
    sesion = datos["sesion"]
    claude = shutil.which("claude")
    if not claude:
        _chat_fin("No encuentro Claude Code instalado en esta PC.")
        return
    cmd = [claude, "-p", "--output-format", "stream-json", "--verbose", "--include-partial-messages",
           "--model", MODELO_CHAT, "--permission-mode", "bypassPermissions",
           "--append-system-prompt-file", str(INSTRUCCIONES)]
    cmd += ["--session-id", sesion] if nueva else ["--resume", sesion]
    prompt = contexto_pantalla() + "\n\nTati escribe:\n" + mensaje
    env = dict(os.environ)
    env.update({"BV_PANTALLA": f"http://127.0.0.1:{PUERTO}", "BV_SUCURSAL": leer_json(PANTALLA, {}).get("sucursal", "")})
    try:
        p = subprocess.Popen(cmd, cwd=PILOTO, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                             stderr=subprocess.PIPE, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except Exception as exc:
        _chat_fin(f"No pude hablar con Claude: {exc}")
        return
    _chat["proc"] = p
    p.stdin.write(prompt.encode("utf-8"))
    p.stdin.close()
    hubo_delta = False
    error = None
    for crudo in p.stdout:
        try:
            ev = json.loads(crudo.decode("utf-8", "replace"))
        except json.JSONDecodeError:
            continue
        tipo = ev.get("type")
        if tipo == "stream_event":
            e = ev.get("event") or {}
            if e.get("type") == "content_block_delta" and (e.get("delta") or {}).get("type") == "text_delta":
                _chat["vivo"] += e["delta"].get("text", "")
                hubo_delta = True
            elif e.get("type") == "message_start" and _chat["vivo"] and not _chat["vivo"].endswith("\n\n"):
                _chat["vivo"] += "\n\n"
        elif tipo == "assistant":
            for b in (ev.get("message") or {}).get("content") or []:
                if b.get("type") == "tool_use":
                    _chat["actividad"].append(_describir_herramienta(b.get("name"), b.get("input") or {}))
                elif b.get("type") == "text" and not hubo_delta:
                    _chat["vivo"] += b.get("text", "")
            hubo_delta = False
        elif tipo == "result":
            if ev.get("is_error"):
                error = str(ev.get("result") or "Claude devolvio un error.")
    p.wait()
    err = p.stderr.read().decode("utf-8", "replace").strip()
    if p.returncode not in (0, None) and not _chat["vivo"].strip():
        error = error or err[-400:] or "Claude se corto."
        if not nueva and "session" in (err + (error or "")).lower():
            datos["sesion"] = None  # la charla vieja no se pudo retomar: la proxima arranca de cero
    with _lock:
        datos = {**chat_guardado(), "sesion": datos["sesion"]}
        if _chat["vivo"].strip():
            datos["mensajes"].append({"rol": "claude", "texto": _chat["vivo"].strip(),
                                      "actividad": _chat["actividad"][-30:], "ts": time.time()})
        if error:
            datos["mensajes"].append({"rol": "error", "texto": error, "ts": time.time()})
        guardar_json(CHAT, datos)
    _chat.update(proc=None, vivo="", actividad=[], corriendo=False)


def _chat_fin(texto):
    with _lock:
        datos = chat_guardado()
        datos["mensajes"].append({"rol": "error", "texto": texto, "ts": time.time()})
        guardar_json(CHAT, datos)
    _chat.update(proc=None, vivo="", actividad=[], corriendo=False)


def _describir_herramienta(nombre, entrada):
    if nombre in ("Read", "Glob", "Grep"):
        objetivo = entrada.get("file_path") or entrada.get("pattern") or ""
        return f"Mirando {Path(str(objetivo)).name or objetivo}"
    if nombre in ("Bash", "PowerShell"):
        return "Ejecutando: " + str(entrada.get("description") or entrada.get("command") or "")[:90]
    if nombre in ("Edit", "Write"):
        return f"Escribiendo {Path(str(entrada.get('file_path') or '')).name}"
    if nombre and nombre.startswith("mcp__"):
        return "Usando el navegador"
    return f"Usando {nombre}"


# ---------------------------------------------------------------- API

app = FastAPI(title="Buena Vida - Pedidos")


@app.get("/")
def inicio():
    return FileResponse(AQUI / "static" / "index.html")


app.mount("/static", StaticFiles(directory=AQUI / "static"), name="static")


@app.get("/api/estado")
def api_estado():
    ok_web, msg_web = chequear_appweb()
    return {
        "semana_actual": semana_actual(),
        "hoy": datetime.now().strftime("%d/%m/%Y"),
        "calculadora": {"ok": ok_web, "mensaje": msg_web},
        "asistente": anda(f"{BACKEND}/api/health"),
        "navegadores": {k: anda(f"http://127.0.0.1:{v['puerto']}/json/version", 1) for k, v in SUCURSALES.items()},
        "escritorio": str(ESCRITORIO),
    }


@app.get("/api/tablero")
def api_tablero(sucursal: str, fresco: bool = False):
    suc(sucursal)
    ok, msg = chequear_appweb()
    if not ok:
        raise HTTPException(503, msg)
    try:
        hoja = proveedores_hoja()
    except Exception as exc:
        raise HTTPException(503, f"No pude leer la planilla de proveedores ({exc}).")
    escritorio = pedidos_en_escritorio(sucursal)
    compras = comprados()
    semanas = []
    resultados = {}

    def calcular(w):
        try:
            resultados[w] = items_semana(sucursal, w) if not fresco else (revision(sucursal, w, True) and items_semana(sucursal, w))
        except HTTPException as exc:
            resultados[w] = exc

    hilos = [threading.Thread(target=calcular, args=(w,)) for w in (1, 2, 3, 4)]
    for h in hilos:
        h.start()
    for h in hilos:
        h.join()
    for w in (1, 2, 3, 4):
        if isinstance(resultados[w], HTTPException):
            raise resultados[w]
        por_prov = {}
        for it in resultados[w]:
            k = normalizar_proveedor(it["proveedor"])
            d = por_prov.setdefault(k, {"nombre": it["proveedor"], "n": 0, "monto": 0.0})
            if it["incluir"] and float(it["qty"] or 0) > 0:
                d["n"] += 1
                d["monto"] += float(it["qty"]) * float(it["costo"])
        tarjetas = []
        vistos = set()
        for pr in hoja:
            if w not in pr["semanas"]:
                continue
            vistos.add(pr["clave"])
            tarjetas.append(_tarjeta(pr["nombre"], pr["metodo"], por_prov.get(pr["clave"]), sucursal, w, escritorio, compras))
        # Productos movidos a un proveedor que no es de esta semana: igual se muestran.
        for k, d in por_prov.items():
            if k not in vistos and d["n"]:
                metodo = next((pr["metodo"] for pr in hoja if pr["clave"] == k), "")
                tarjetas.append(_tarjeta(d["nombre"], metodo, d, sucursal, w, escritorio, compras))
        tarjetas.sort(key=lambda t: (-t["n"] if t["n"] else 1, t["nombre"]))
        semanas.append({"semana": w, "proveedores": tarjetas})
    return {"sucursal": sucursal, "semana_actual": semana_actual(), "semanas": semanas}


def _tarjeta(nombre, metodo, cuenta, sucursal, semana, escritorio, compras):
    clave, c, est = estado_proveedor(nombre, sucursal, semana, escritorio, compras)
    return {
        "nombre": nombre,
        "metodo": metodo,
        "tipo": tipo_pedido(metodo, clave),
        "clave": clave,
        "compartida": bool(c and c.get("cuenta_compartida")),
        "n": (cuenta or {}).get("n", 0),
        "monto": round((cuenta or {}).get("monto", 0)),
        "estado": est,
        "trabajo": _ultimo_trabajo(clave),
    }


def _ultimo_trabajo(clave):
    if not clave:
        return None
    ts = [t for t in TRABAJOS.values() if t["clave"] == clave]
    if not ts:
        return None
    t = max(ts, key=lambda x: x["creado"])
    return {"id": t["id"], "estado": t["estado"], "resumen": t.get("resumen")}


@app.get("/api/pedido")
def api_pedido(sucursal: str, semana: int, proveedor: str):
    suc(sucursal)
    its = [it for it in items_semana(sucursal, semana) if normalizar_proveedor(it["proveedor"]) == normalizar_proveedor(proveedor)]
    hoja = proveedores_hoja()
    pr = next((p for p in hoja if p["clave"] == normalizar_proveedor(proveedor)), None)
    clave, c, est = estado_proveedor(proveedor, sucursal, semana, pedidos_en_escritorio(sucursal), comprados())
    return {
        "proveedor": proveedor,
        "semana": semana,
        "metodo": pr["metodo"] if pr else "",
        "whatsapp": pr["whatsapp"] if pr else "",
        "tipo": tipo_pedido(pr["metodo"] if pr else "", clave),
        "clave": clave,
        "compartida": bool(c and c.get("cuenta_compartida")),
        "estado": est,
        "trabajo": _ultimo_trabajo(clave),
        "items": its,
    }


@app.post("/api/ajuste")
def api_ajuste(d: dict = Body(...)):
    """Un cambio de Tati (o de Claude) sobre un producto: cantidad, tilde o proveedor."""
    sucursal, semana, sku = d.get("sucursal"), int(d.get("semana") or 0), str(d.get("sku") or "")
    suc(sucursal)
    original = next((it for it in revision(sucursal, semana).get("items", []) if it["sku"] == sku), None)
    if not original:
        raise HTTPException(404, "Ese producto no esta en el pedido de esa semana.")
    with _lock:
        todos = leer_json(AJUSTES, {})
        aj = todos.setdefault(f"{sucursal}|{semana}", {})
        a = aj.get(sku, {})
        if "qty" in d:
            q = max(0.0, float(d["qty"]))
            a["qty"] = q
        if "incluir" in d:
            a["incluir"] = bool(d["incluir"])
        if "proveedor" in d:
            nuevo = str(d["proveedor"] or "").strip()
            permitidos = {original["supplier"], original.get("alt_supplier") or ""}
            if nuevo and nuevo not in permitidos:
                raise HTTPException(400, "Ese producto solo se puede pedir a su proveedor 1 o 2.")
            a["proveedor"] = nuevo if nuevo != original["supplier"] else None
            if not a["proveedor"]:
                a.pop("proveedor")
        # Volver al valor del generador borra el cambio.
        if a.get("qty") == original["final_qty"]:
            a.pop("qty", None)
        if a.get("incluir") is True:
            a.pop("incluir", None)
        if a:
            aj[sku] = a
        else:
            aj.pop(sku, None)
        guardar_json(AJUSTES, todos)
    return {"ok": True}


@app.post("/api/deshacer")
def api_deshacer(d: dict = Body(...)):
    sucursal, semana, proveedor = d.get("sucursal"), int(d.get("semana") or 0), d.get("proveedor", "")
    suc(sucursal)
    skus = {it["sku"] for it in items_semana(sucursal, semana)
            if normalizar_proveedor(it["proveedor"]) == normalizar_proveedor(proveedor)
            or normalizar_proveedor(it["proveedor_original"]) == normalizar_proveedor(proveedor)}
    with _lock:
        todos = leer_json(AJUSTES, {})
        aj = todos.get(f"{sucursal}|{semana}", {})
        for s in skus:
            aj.pop(s, None)
        guardar_json(AJUSTES, todos)
    return {"ok": True}


@app.post("/api/generar")
def api_generar(d: dict = Body(...)):
    return generar(d.get("sucursal"), int(d.get("semana") or 0), d.get("proveedores") or [])


@app.post("/api/armar")
def api_armar(d: dict = Body(...)):
    clave = str(d.get("clave") or "")
    c = carritos().get(clave)
    if not c:
        raise HTTPException(400, "Ese proveedor no tiene carga automatica.")
    sucursal = next(k for k, v in SUCURSALES.items() if v["mayus"] == c.get("sucursal"))
    with _lock:
        for t in TRABAJOS.values():
            if t["clave"] == clave and t["estado"] in ("en fila", "corriendo"):
                raise HTTPException(409, "Ese carrito ya se esta armando.")
    if not prender_backend():
        raise HTTPException(503, "No pude prender el asistente. Cerra la pantalla y volve a abrirla.")
    if not prender_chrome(sucursal):
        raise HTTPException(503, f"No pude abrir el navegador de pedidos de {SUCURSALES[sucursal]['nombre']}. "
                                 "Si hay uno abierto colgado, cerralo y volve a apretar.")
    t = {"id": uuid.uuid4().hex[:10], "clave": clave, "nombre": c.get("nombre"), "estado": "en fila",
         "log": [], "resumen": None, "creado": time.time()}
    with _lock:
        TRABAJOS[t["id"]] = t
        _fila.append(t)
        _fila_evento.set()
    return {"id": t["id"]}


@app.get("/api/trabajo/{tid}")
def api_trabajo(tid: str):
    t = TRABAJOS.get(tid)
    if not t:
        raise HTTPException(404, "No encuentro ese trabajo.")
    en_fila = [x["nombre"] for x in _fila]
    return {**{k: v for k, v in t.items() if k != "pid"}, "fila": en_fila}


@app.post("/api/comprado")
def api_comprado(d: dict = Body(...)):
    sucursal, proveedor = d.get("sucursal"), str(d.get("proveedor") or "")
    s = suc(sucursal)
    clave, _ = motor_de(proveedor, sucursal)
    if not prender_backend():
        raise HTTPException(503, "El asistente esta apagado y no pude prenderlo.")
    registro = {"clave": clave or "", "proveedor": proveedor, "sucursal": s["mayus"],
                "comprado_en": datetime.now(timezone.utc).isoformat(timespec="seconds"), "origen": "pantalla v2"}
    try:
        return http("POST", f"{BACKEND}/api/pedidos/comprado", registro, timeout=15)
    except Exception as exc:
        raise HTTPException(503, f"No pude anotarlo ({exc}).")


@app.post("/api/abrir")
def api_abrir(d: dict = Body(...)):
    """Abre un Excel o una carpeta de pedidos generados. Solo dentro de esas carpetas."""
    ruta = Path(str(d.get("ruta") or "")).resolve()
    permitido = any(str(ruta).startswith(str((ESCRITORIO / f"{t} {s['mayus']}").resolve()))
                    for t in ("PEDIDOS GENERADOS", "PEDIDOS EXTRAORDINARIOS") for s in SUCURSALES.values())
    if not permitido or not ruta.exists():
        raise HTTPException(400, "Eso no es un pedido generado.")
    if not os.environ.get("BV_NO_PRENDER"):
        os.startfile(str(ruta))
    return {"ok": True}


@app.post("/api/pantalla")
def api_pantalla(d: dict = Body(...)):
    """Lo que Tati tiene abierto. El chat lo manda como contexto en cada mensaje."""
    actual = leer_json(PANTALLA, {})
    for k in ("sucursal", "semana", "proveedor"):
        if k in d:
            actual[k] = d[k]
    guardar_json(PANTALLA, actual)
    return {"ok": True}


@app.get("/api/pantalla")
def api_pantalla_ver():
    return leer_json(PANTALLA, {})


@app.get("/api/chat")
def api_chat():
    datos = chat_guardado()
    return {"mensajes": datos["mensajes"][-80:], "corriendo": _chat["corriendo"],
            "vivo": _chat["vivo"], "actividad": _chat["actividad"][-8:]}


@app.post("/api/chat")
def api_chat_mandar(d: dict = Body(...)):
    mensaje = str(d.get("mensaje") or "").strip()
    if not mensaje:
        raise HTTPException(400, "Mensaje vacio.")
    with _lock:
        if _chat["corriendo"]:
            raise HTTPException(409, "Claude todavia esta contestando.")
        _chat.update(corriendo=True, vivo="", actividad=[])
        datos = chat_guardado()
        datos["mensajes"].append({"rol": "tati", "texto": mensaje, "ts": time.time()})
        guardar_json(CHAT, datos)
    threading.Thread(target=_correr_chat, args=(mensaje,), daemon=True).start()
    return {"ok": True}


@app.post("/api/chat/parar")
def api_chat_parar():
    p = _chat.get("proc")
    if p and p.poll() is None:
        subprocess.run(["taskkill", "/PID", str(p.pid), "/T", "/F"], capture_output=True)
    return {"ok": True}


@app.post("/api/chat/nueva")
def api_chat_nueva():
    if _chat["corriendo"]:
        raise HTTPException(409, "Espera que Claude termine de contestar.")
    guardar_json(CHAT, {"sesion": None, "mensajes": []})
    return {"ok": True}


@app.exception_handler(HTTPException)
def _errores(_, exc):
    return JSONResponse({"error": exc.detail}, status_code=exc.status_code)


if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=PUERTO, log_level="warning")
