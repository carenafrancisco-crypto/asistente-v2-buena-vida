# ============================================================
# SISTEMA DE PEDIDOS - BUENA VIDA v4.17
# Interfaz unificada Â· FranciSoluciones
# â”€â”€ Novedades v3.1 â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
# Â· Stock real por localidad (San Jorge / El TrÃ©bol)
# Â· BotÃ³n cancelar importaciÃ³n en Tab 3
# Â· Tab 4: criterio corregido â€” solo vacÃ­os, no ceros
# Â· Tab 4: Proveedor 2 agregado
# Â· Costo de Dux guardado en Sheet al importar
# Â· Resumen de pedido antes de generar (dinero, productos, proveedores)
# ============================================================

import tkinter as tk
from tkinter import ttk, messagebox, scrolledtext, filedialog
import pandas as pd
from datetime import datetime
import os, re, webbrowser, json, time, threading, unicodedata, tempfile, shutil
from pathlib import Path
from collections import Counter
import math
import requests
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side

# â”€â”€ Constantes â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
ARCHIVO_EXCEL     = "stock_v3.xlsx"
DRIVE_FILE_ID     = "1Isz4MZANJNHm_NUhZH2VTuyENli8LUXykWdSL_-oO0I"
CREDENCIALES_JSON = "glass-setting-490410-q4-e3bf92bb93bb.json"
DRIVE_PEDIDOS_ROOT = "PEDIDOS GENERADOS"
SCOPES = [
    "https://www.googleapis.com/auth/spreadsheets",
    "https://www.googleapis.com/auth/drive",
]

DUX_DEPOSITO_SAN_JORGE = 10752
DUX_DEPOSITO_EL_TREBOL = 10754
DUX_DEPOSITO_DISTRIB   = 12755
DUX_BASE_URL           = "https://erp.duxsoftware.com.ar/WSERP/rest/services"
CARPETA_BASE_HISTORICA = "BASE DE DATOS DE VENTAS HISTORICAS Y CLIENTES"

# â”€â”€ ConexiÃ³n a Google Drive â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
_gc          = None
_spreadsheet = None
_drive_ok    = False
_drive_service = None
_drive_parent_id = None
_drive_base_meta = None

def _drive_creds():
    from google.oauth2.service_account import Credentials
    creds_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), CREDENCIALES_JSON)
    if not os.path.exists(creds_path):
        raise FileNotFoundError(f"No existe el archivo de credenciales: {creds_path}")
    return Credentials.from_service_account_file(creds_path, scopes=SCOPES)

def _init_drive():
    global _gc, _spreadsheet, _drive_ok
    try:
        import gspread
        creds        = _drive_creds()
        _gc          = gspread.authorize(creds)
        _spreadsheet = _gc.open_by_key(DRIVE_FILE_ID)
        _drive_ok    = True
        return True
    except Exception:
        _drive_ok = False
        return False

def _leer_hoja_drive(nombre_hoja):
    ws   = _spreadsheet.worksheet(nombre_hoja)
    data = ws.get_all_values()
    if not data:
        return pd.DataFrame()
    return pd.DataFrame(data[1:], columns=data[0])

def _escribir_hoja_drive(nombre_hoja, df):
    ws      = _spreadsheet.worksheet(nombre_hoja)
    valores = [df.columns.tolist()] + df.fillna("").astype(str).values.tolist()
    filas    = max(len(valores), 1)
    columnas = max(len(valores[0]) if valores else 0, 1)

    # Escribimos primero y recortamos despuÃ©s para no dejar la hoja vacÃ­a si falla el update.
    ws.update("A1", valores, value_input_option="RAW")
    ws.resize(rows=filas, cols=columnas)

def _get_drive_service():
    global _drive_service
    if _drive_service is None:
        from googleapiclient.discovery import build
        _drive_service = build("drive", "v3", credentials=_drive_creds(), cache_discovery=False)
    return _drive_service

def _get_drive_base_meta():
    global _drive_base_meta
    if _drive_base_meta is None:
        svc = _get_drive_service()
        _drive_base_meta = svc.files().get(
            fileId=DRIVE_FILE_ID,
            fields="id,name,parents,owners(emailAddress)",
            supportsAllDrives=True,
        ).execute()
    return _drive_base_meta

def _get_drive_parent_id():
    global _drive_parent_id
    if _drive_parent_id:
        return _drive_parent_id
    meta = _get_drive_base_meta()
    padres = meta.get("parents") or []
    _drive_parent_id = padres[0] if padres else "root"
    return _drive_parent_id

def _drive_owner_emails():
    meta = _get_drive_base_meta()
    correos = []
    for owner in meta.get("owners", []) or []:
        email = str(owner.get("emailAddress", "")).strip()
        if email:
            correos.append(email)
    return correos

def _drive_share_with_owners(file_id):
    svc = _get_drive_service()
    for email in _drive_owner_emails():
        try:
            svc.permissions().create(
                fileId=file_id,
                body={"type": "user", "role": "writer", "emailAddress": email},
                sendNotificationEmail=False,
                supportsAllDrives=True,
            ).execute()
        except Exception:
            pass

def _drive_escape_q(texto):
    return str(texto).replace("\\", "\\\\").replace("'", "\\'")

def _drive_find_folder(nombre, parent_id):
    svc = _get_drive_service()
    q = (
        "mimeType='application/vnd.google-apps.folder' and "
        f"name='{_drive_escape_q(nombre)}' and "
        f"'{parent_id}' in parents and trashed=false"
    )
    data = svc.files().list(
        q=q,
        fields="files(id,name,webViewLink)",
        pageSize=10,
        includeItemsFromAllDrives=True,
        supportsAllDrives=True,
    ).execute()
    files = data.get("files", [])
    return files[0] if files else None

def _drive_ensure_folder(nombre, parent_id):
    existente = _drive_find_folder(nombre, parent_id)
    if existente:
        _drive_share_with_owners(existente["id"])
        return existente
    svc = _get_drive_service()
    body = {
        "name": nombre,
        "mimeType": "application/vnd.google-apps.folder",
        "parents": [parent_id],
    }
    carpeta = svc.files().create(
        body=body,
        fields="id,name,webViewLink",
        supportsAllDrives=True,
    ).execute()
    _drive_share_with_owners(carpeta["id"])
    return carpeta

def _drive_upload_file(ruta_local, parent_id):
    from googleapiclient.http import MediaFileUpload
    svc = _get_drive_service()
    body = {
        "name": os.path.basename(ruta_local),
        "parents": [parent_id],
    }
    media = MediaFileUpload(
        ruta_local,
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        resumable=False,
    )
    return svc.files().create(
        body=body,
        media_body=media,
        fields="id,name,webViewLink",
        supportsAllDrives=True,
    ).execute()

def _nombre_carpeta_localidad(localidad, es_extra):
    localidad = str(localidad or "").strip().upper()
    if es_extra:
        return f"PEDIDOS EXTRAORDINARIOS {localidad}"
    return f"PEDIDOS GENERADOS {localidad}"

def _nombre_carpeta_corrida(semana, fecha_dt, es_extra):
    sello = fecha_dt.strftime("%Y-%m-%d %H.%M")
    if es_extra:
        return f"Pedido extraordinario - Semana {semana} - {sello}"
    return f"Pedido semanal - Semana {semana} - {sello}"

def _crear_carpeta_local_pedidos(localidad, semana, es_extra, fecha_dt):
    carpeta = os.path.join(
        os.path.expanduser("~"),
        "Desktop",
        _nombre_carpeta_localidad(localidad, es_extra),
        _nombre_carpeta_corrida(semana, fecha_dt, es_extra),
    )
    os.makedirs(carpeta, exist_ok=True)
    return carpeta

def _copiar_archivos_a_carpeta(rutas, destino):
    os.makedirs(destino, exist_ok=True)
    nuevas = []
    for ruta in rutas:
        nuevo = os.path.join(destino, os.path.basename(ruta))
        shutil.copy2(ruta, nuevo)
        nuevas.append(nuevo)
    return nuevas

def _guardar_pedidos_en_drive(rutas, localidad, semana, es_extra, fecha_dt):
    parent_id = _get_drive_parent_id()
    root = _drive_ensure_folder(DRIVE_PEDIDOS_ROOT, parent_id)
    carpeta_localidad = _drive_ensure_folder(_nombre_carpeta_localidad(localidad, es_extra), root["id"])
    carpeta_corrida = _drive_ensure_folder(_nombre_carpeta_corrida(semana, fecha_dt, es_extra), carpeta_localidad["id"])
    subidos = []
    for ruta in rutas:
        subidos.append(_drive_upload_file(ruta, carpeta_corrida["id"]))
    return {
        "root": root,
        "localidad": carpeta_localidad,
        "corrida": carpeta_corrida,
        "archivos": subidos,
        "url": carpeta_corrida.get("webViewLink") or f"https://drive.google.com/drive/folders/{carpeta_corrida['id']}",
    }

def leer_excel(sheet_name, dtype=None):
    global _drive_ok
    dtype = dtype or {}
    if sheet_name == "Stock real y codigos de product":
        dtype["CÃ³digo Producto"] = str
    if sheet_name == "Stock":
        dtype["CÃ“DIGO"] = str
    if _drive_ok:
        try:
            df = _leer_hoja_drive(sheet_name)
            if dtype:
                for col, t in dtype.items():
                    if col in df.columns:
                        df[col] = df[col].astype(t)
            return df
        except Exception:
            pass
    return pd.read_excel(ARCHIVO_EXCEL, sheet_name=sheet_name, dtype=dtype or {})

def escribir_hoja(sheet_name, df):
    global _drive_ok
    if _drive_ok:
        _escribir_hoja_drive(sheet_name, df)
    else:
        raise RuntimeError("No hay conexiÃ³n a Drive.")

def modo_conexion():
    return "Google Drive" if _drive_ok else "SIN CONEXION A GOOGLE"


def revisar_salud():
    """Dice si la app puede trabajar bien, y que hacer si no.

    Devuelve dos listas: problemas y avisos. Cada uno es (que pasa, que hacer).

    Existe porque si Google Drive falla, leer_excel() se cae SIN AVISAR a un Excel
    del disco (stock_v3.xlsx) que puede estar viejo o no existir. El pedido sale con
    datos de otra fecha y nadie se entera. El 2026-10-09, probando la app en una
    carpeta recien bajada, fallo exactamente asi: el unico aviso era un cartelito
    de 8 puntos que decia "Archivo local", que no suena a problema.
    """
    aqui = os.path.dirname(os.path.abspath(__file__))
    problemas, avisos = [], []

    if not _drive_ok:
        if os.path.exists(os.path.join(aqui, CREDENCIALES_JSON)):
            problemas.append((
                "No me puedo conectar a la planilla de Google.",
                "Fijate que haya internet y volve a abrir la app. Si sigue igual, "
                "avisale a Francisco antes de hacer ningun pedido."))
        else:
            problemas.append((
                "Falta el archivo de la llave de Google (%s)." % CREDENCIALES_JSON,
                "Copialo con un pendrive a esta misma carpeta y volve a abrir la app."))
        if os.path.exists(os.path.join(aqui, ARCHIVO_EXCEL)):
            problemas.append((
                "Va a usar una copia vieja que quedo en esta computadora (%s)." % ARCHIVO_EXCEL,
                "NO generes pedidos asi: las cantidades pueden estar desactualizadas."))
        else:
            problemas.append((
                "Tampoco hay una copia de los datos en esta computadora.",
                "Sin conexion a Google la app no puede armar ningun pedido."))

    if not leer_token_dux():
        avisos.append((
            "No esta el token de Dux (el archivo .env).",
            "Los pedidos se hacen igual. Lo unico que no vas a poder es traer el "
            "stock desde Dux con el boton de importar."))

    return problemas, avisos

def _canon_col(nombre):
    s = str(nombre or "").strip().upper()
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode("ascii")
    s = re.sub(r"[^A-Z0-9]+", " ", s)
    return re.sub(r"\s+", " ", s).strip()

def _buscar_columna(df, opciones):
    objetivos = {_canon_col(x) for x in opciones}
    for col in df.columns:
        if _canon_col(col) in objetivos:
            return col
    return None

def _parece_columna_codigo(nombre):
    raw = str(nombre or "").strip()
    canon = _canon_col(raw)
    canon_compacto = canon.replace(" ", "")
    raw_lower = raw.lower()
    if canon_compacto == "CODIGO":
        return True
    if canon_compacto in {"CODIGOPRODUCTO", "CODIGODEPRODUCTO"}:
        return True
    if "CODIGO" in canon_compacto:
        return True
    if ("DIGO" in canon and "PRODUCTO" in canon) or ("DIGO" in canon_compacto and "PRODUCTO" in canon_compacto):
        return True
    if "codigo" in raw_lower or "código" in raw_lower:
        return True
    if "digo producto" in raw_lower:
        return True
    return False

def _asegurar_columna_codigo(df, candidatos=None, requerida=True):
    candidatos = candidatos or ["CODIGO", "Codigo", "Codigo Producto", "CÓDIGO", "Código Producto"]
    col = _buscar_columna(df, candidatos)
    if not col:
        for actual in df.columns:
            if _parece_columna_codigo(actual):
                col = actual
                break
    if not col:
        if requerida:
            raise KeyError("CODIGO")
        return df
    if col != "CODIGO":
        df = df.rename(columns={col: "CODIGO"})
    return df

# â”€â”€ Token de Dux â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
def leer_token_dux():
    env_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env")
    if not os.path.exists(env_path):
        return None
    with open(env_path) as f:
        for linea in f:
            linea = linea.strip()
            if linea.startswith("DUX_TOKEN="):
                token = linea.split("=", 1)[1].strip()
                if token:
                    return token
    return None

# â”€â”€ API Dux â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
def dux_get(token, endpoint, params=None, cancelar_flag=None, intentos=5):
    """cancelar_flag: threading.Event - si esta seteado, aborta."""
    url     = f"{DUX_BASE_URL}/{endpoint}"
    headers = {"Authorization": token, "Content-Type": "application/json"}
    ultimo  = "HTTP 429"
    for intento in range(intentos):
        if cancelar_flag and cancelar_flag.is_set():
            raise InterruptedError("Importacion cancelada por el usuario.")
        try:
            resp = requests.get(url, headers=headers, params=params or {}, timeout=20)
        except requests.RequestException as ex:
            ultimo = f"{type(ex).__name__}: {ex}"
            time.sleep(6 * (intento + 1))
            continue
        if resp.status_code == 429 or resp.status_code >= 500:
            ultimo = f"HTTP {resp.status_code}"
            time.sleep(6 * (intento + 1))
            continue
        resp.raise_for_status()
        return resp.json()
    raise RuntimeError(f"Dux no respondio tras {intentos} intentos en '{endpoint}' ({ultimo}).")

def dux_importar_stock(token, log_fn=None, cancelar_flag=None):
    """
    Trae todos los productos de Dux con stock y costo.
    cancelar_flag: threading.Event para poder cancelar.
    """
    def log(txt):
        if log_fn:
            log_fn(txt)

    todos  = []
    offset = 0
    limit  = 50
    total  = None

    log("Conectando con Dux...")

    while True:
        if cancelar_flag and cancelar_flag.is_set():
            raise InterruptedError("Importacion cancelada por el usuario.")

        # Dux a veces devuelve una pagina corta o vacia en medio de la descarga.
        # Eso no es fin de catalogo: se reintenta el mismo offset antes de aceptarlo.
        for intento in range(3):
            data    = dux_get(token, "items", {"offset": offset, "limit": limit}, cancelar_flag)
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
        if cancelar_flag and cancelar_flag.is_set():
            raise InterruptedError("ImportaciÃ³n cancelada por el usuario.")

        cod      = str(item.get("cod_item", "")).strip()
        nombre   = str(item.get("item", "")).strip()
        proveedor = ""
        prov_obj = item.get("proveedor")
        if prov_obj and prov_obj.get("proveedor"):
            proveedor = str(prov_obj["proveedor"]).strip()

        # â”€â”€ FIX: guardar costo â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
        try:
            costo = float(item.get("costo") or 0)
        except Exception:
            costo = 0.0

        stock_sj = 0.0
        stock_et = 0.0
        for dep in item.get("stock", []):
            dep_id = dep.get("id")
            val    = dep.get("stock_real")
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
            "Producto":             nombre,
            "CODIGO":               cod,
            "Proveedor_Dux":        proveedor,
            "Stock Real San Jorge": stock_sj,
            "Stock Real El Trebol": stock_et,
            "Costo Dux":            costo,   # â† nuevo
        })

    return pd.DataFrame(rows)


# â”€â”€ Colores y fuentes â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
C_BG     = "#f5f5f0"
C_HEADER = "#2d6a4f"
C_BTN    = "#40916c"
C_WARN   = "#e76f51"
C_TEXT   = "#1a1a1a"
C_SUB    = "#52796f"
C_DUX    = "#1565c0"
C_WARN_BG = "#fff3cd"
C_WHITE   = "#ffffff"
C_ROW_ALT = "#f0f4f0"

F_TITLE = ("Segoe UI", 15, "bold")
F_SUB   = ("Segoe UI", 11, "bold")
F_BODY  = ("Segoe UI", 10)
F_SMALL = ("Segoe UI", 9)
F_MONO  = ("Consolas", 9)


# â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•
# LÃ“GICA DE NEGOCIO
# â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•

def norm_cod(s):
    return s.astype(str).str.strip()

# Dicen "x100g" pero son paquetes: se piden por unidad, no por kilo (Francisco, 2026-12-06).
PAQUETES_X100G = ("LENNYS CRACKERS", "ALMADRE CRACKERS", "RISKY DIT GALLETAS",
                  "SHIVA CRACKERS", "MADOVIC GALLETAS", "KONY STEVIA")


def es_frac(nombre):
    if any(p in str(nombre).upper() for p in PAQUETES_X100G):
        return False
    return bool(re.search(r"x\s*100\s*g", str(nombre), re.IGNORECASE))

def limpiar(nombre):
    return re.sub(r"x\s*100\s*g", "", str(nombre), flags=re.IGNORECASE).strip()

def sem_actual(dia):
    return min((dia - 1) // 7 + 1, 4)

def parse_semanas(s):
    if pd.isna(s) or str(s).strip() in ("0", ""):
        return []
    return [int(x.strip()) for x in str(s).split(",") if x.strip().isdigit()]


def normalizar_proveedor(nombre):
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
    s = re.sub(r"\s+", " ", s).strip()
    return s


def unificar_proveedores(df, prov):
    """Mismo proveedor escrito distinto (mayusculas, espacios, S.A.) -> el nombre de
    'proveedores datos'. Si no, cada variante armaba un Excel aparte con el mismo
    nombre de archivo y en Windows uno pisaba al otro (2026-12-05)."""
    canon = {}
    for p in prov["Proveedor"].dropna().astype(str):
        if p.strip():
            canon.setdefault(normalizar_proveedor(p), p.strip())
    for col in ("Proveedor", "Proveedor 2"):
        if col in df.columns:
            df[col] = df[col].map(lambda p: canon.get(normalizar_proveedor(p), p) if str(p).strip() else p)
    return df


def campo_vacio(serie):
    return serie.isna() | (serie.astype(str).str.strip() == "")


def campo_invalido_numerico(serie):
    raw = serie.astype(str).str.strip()
    num = pd.to_numeric(raw.str.replace(",", ".", regex=False), errors="coerce")
    return (raw != "") & num.isna()


def motivos_producto_incompleto(row, proveedores_validos=None, localidad=None):
    proveedores_validos = proveedores_validos or set()
    motivos = []

    proveedor = str(row.get("Proveedor", "")).strip()
    if proveedor == "":
        motivos.append("Sin proveedor")
    elif proveedores_validos and normalizar_proveedor(proveedor) not in proveedores_validos:
        motivos.append("Proveedor no registrado")

    cols_ideal = []
    if localidad:
        cols_ideal.append(f"Stock Ideal {localidad}")
    else:
        cols_ideal = ["Stock Ideal San Jorge", "Stock Ideal El Trebol"]

    for col in cols_ideal:
        if col not in row.index:
            continue
        raw = str(row.get(col, "")).strip()
        if raw == "":
            motivos.append(f"{col} vacio")
            continue
        num = pd.to_numeric(pd.Series([raw]).str.replace(",", ".", regex=False), errors="coerce").iloc[0]
        if pd.isna(num):
            motivos.append(f"{col} invalido")

    return motivos


def mask_productos_incompletos(si, proveedores_validos=None, localidad=None):
    proveedores_validos = proveedores_validos or set()
    return si.apply(
        lambda row: len(motivos_producto_incompleto(row, proveedores_validos, localidad)) > 0,
        axis=1
    )

def redondear_kg(kg):
    if kg < 0.5:
        return None
    return round(kg * 2) / 2

def fmt_cant(cant, frac):
    if frac:
        r = redondear_kg(cant)
        if r is None:
            return None, ""
        s = f"{r:.1f}".rstrip("0").rstrip(".")
        return r, f"{s} kg"
    else:
        s = f"{cant:.2f}".rstrip("0").rstrip(".")
        return float(cant), s


def cargar_datos(localidad, semana, umbral=0.3):
    sr   = leer_excel("Stock real y codigos de product")
    si   = leer_excel("Stock")
    prov = leer_excel("proveedores datos", dtype={"Whatsapp": str})

    sr = _asegurar_columna_codigo(sr)
    si = _asegurar_columna_codigo(si)
    sr["CODIGO"] = norm_cod(sr["CODIGO"])
    si["CODIGO"] = norm_cod(si["CODIGO"])

    # â”€â”€ FIX: leer stock real por localidad â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
    col_sr = f"Stock Real {localidad}"
    if col_sr not in sr.columns:
        # fallback a columna genÃ©rica si no existe la de localidad
        col_sr = "Stock Real" if "Stock Real" in sr.columns else sr.columns[2] if len(sr.columns) > 2 else None
        if col_sr is None:
            raise ValueError("No se encontrÃ³ columna de Stock Real en la hoja.")

    sr[col_sr] = pd.to_numeric(
        sr[col_sr].astype(str).str.replace(",", ".", regex=False),
        errors="coerce"
    ).fillna(0).clip(lower=0)
    stock_real = sr[["CODIGO", col_sr]].rename(columns={col_sr: "Stock Real"}).copy()

    # â”€â”€ Costo (para resumen) â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
    col_costo = "Costo Dux"
    mapa_costo = {}
    if col_costo in sr.columns:
        sr[col_costo] = pd.to_numeric(sr[col_costo].astype(str).str.replace(",", ".", regex=False), errors="coerce").fillna(0)
        mapa_costo = dict(zip(sr["CODIGO"], sr[col_costo]))

    col_ideal = f"Stock Ideal {localidad}"
    if col_ideal not in si.columns:
        raise ValueError(f"No existe la columna '{col_ideal}' en la hoja Stock.")

    cols = ["Producto", "CODIGO", "Proveedor"]
    if "Proveedor 2" in si.columns:
        cols.append("Proveedor 2")
    cols.append(col_ideal)

    pv_validos = set(
        prov["Proveedor"]
        .dropna()
        .astype(str)
        .map(normalizar_proveedor)
    )

    col_ideal_raw = si[col_ideal].astype(str).str.strip()
    col_ideal_num = pd.to_numeric(col_ideal_raw.str.replace(",", ".", regex=False), errors="coerce")
    prov_norm = si["Proveedor"].fillna("").astype(str).map(normalizar_proveedor)
    alertas = {
        "sin_proveedor":   si[si["Proveedor"].isna() | (si["Proveedor"].astype(str).str.strip() == "")]["Producto"].dropna().tolist(),
        "prov_no_reg":     si[
            si["Proveedor"].notna()
            & (si["Proveedor"].astype(str).str.strip() != "")
            & (~prov_norm.isin(pv_validos))
        ][["Producto", "Proveedor"]].dropna().values.tolist(),
        "sin_stock_ideal": si[
            si[col_ideal].isna() |
            (col_ideal_raw == "") |
            ((col_ideal_raw != "") & col_ideal_num.isna())
        ]["Producto"].dropna().tolist(),
    }

    df = si[cols].copy()
    df = unificar_proveedores(df, prov)
    df.rename(columns={col_ideal: "Stock Ideal"}, inplace=True)
    df["Stock Ideal"] = pd.to_numeric(df["Stock Ideal"], errors="coerce").fillna(0)
    # Si el codigo no esta en Dux, el producto se borro: no se pide (Tati, 2026-11-11).
    df = pd.merge(df, stock_real, on="CODIGO", how="inner")
    df["Stock Real"] = df["Stock Real"].fillna(0)

    df["Es_Frac"] = df["Producto"].apply(es_frac)
    df["Stock Real"]  = df["Stock Real"].astype(float)
    df["Stock Ideal"] = df["Stock Ideal"].astype(float)
    df.loc[df["Es_Frac"], "Stock Real"]  = df.loc[df["Es_Frac"], "Stock Real"]  / 10
    df.loc[df["Es_Frac"], "Stock Ideal"] = df.loc[df["Es_Frac"], "Stock Ideal"] / 10

    df = df[(df["Stock Ideal"] > 0) &
            ((df["Stock Ideal"] == 1) | (df["Stock Real"] <= df["Stock Ideal"] * umbral))].copy()
    df["Diferencia"] = df["Stock Ideal"] - df["Stock Real"]
    df = df[df["Diferencia"] > 0].copy()

    # Agregar costo para resumen
    df["Costo"] = df["CODIGO"].map(mapa_costo).fillna(0)

    prov_clave = prov["Proveedor"].fillna("").astype(str).map(normalizar_proveedor)
    mapa_sem = dict(zip(prov_clave, prov["semana"].apply(parse_semanas)))
    mapa_met = dict(zip(prov_clave, prov["metodo de pedido"].fillna("")))
    mapa_tel = dict(zip(prov_clave, prov["Whatsapp"].fillna("").astype(str)))

    p2 = "Proveedor 2" if "Proveedor 2" in df.columns else None
    df["Proveedor2"] = df[p2].fillna("").astype(str) if p2 else ""

    df["sem_p1"] = df["Proveedor"].apply(lambda p: mapa_sem.get(normalizar_proveedor(p), []))
    df["sem_p2"] = df["Proveedor2"].apply(lambda p: mapa_sem.get(normalizar_proveedor(p), []))
    df["hab_p1"] = df["sem_p1"].apply(lambda s: semana in s)
    df["hab_p2"] = df["sem_p2"].apply(lambda s: semana in s)
    df["met_p1"] = df["Proveedor"].apply(lambda p: mapa_met.get(normalizar_proveedor(p), ""))
    df["met_p2"] = df["Proveedor2"].apply(lambda p: mapa_met.get(normalizar_proveedor(p), "") if p else "")
    df["tel_p1"] = df["Proveedor"].apply(lambda p: mapa_tel.get(normalizar_proveedor(p), ""))
    df["tel_p2"] = df["Proveedor2"].apply(lambda p: mapa_tel.get(normalizar_proveedor(p), "") if p else "")

    df = df[df["hab_p1"] | df["hab_p2"]].copy()
    return df, alertas, mapa_sem, prov


def cargar_pedido_extraordinario(localidad, semana, umbral=0.3):
    sr   = leer_excel("Stock real y codigos de product")
    si   = leer_excel("Stock")
    prov = leer_excel("proveedores datos", dtype={"Whatsapp": str})

    sr = _asegurar_columna_codigo(sr)
    si = _asegurar_columna_codigo(si)
    sr["CODIGO"] = norm_cod(sr["CODIGO"])
    si["CODIGO"] = norm_cod(si["CODIGO"])

    col_sr = f"Stock Real {localidad}"
    if col_sr not in sr.columns:
        col_sr = "Stock Real" if "Stock Real" in sr.columns else sr.columns[2] if len(sr.columns) > 2 else None
        if col_sr is None:
            raise ValueError("No se encontrÃƒÂ³ columna de Stock Real en la hoja.")

    sr[col_sr] = pd.to_numeric(
        sr[col_sr].astype(str).str.replace(",", ".", regex=False),
        errors="coerce"
    ).fillna(0).clip(lower=0)
    stock_real = sr[["CODIGO", col_sr]].rename(columns={col_sr: "Stock Real"}).copy()

    col_costo = "Costo Dux"
    mapa_costo = {}
    if col_costo in sr.columns:
        sr[col_costo] = pd.to_numeric(sr[col_costo].astype(str).str.replace(",", ".", regex=False), errors="coerce").fillna(0)
        mapa_costo = dict(zip(sr["CODIGO"], sr[col_costo]))

    col_ideal = f"Stock Ideal {localidad}"
    if col_ideal not in si.columns:
        raise ValueError(f"No existe la columna '{col_ideal}' en la hoja Stock.")

    pv_validos = set(prov["Proveedor"].dropna().astype(str).map(normalizar_proveedor))
    col_ideal_raw = si[col_ideal].astype(str).str.strip()
    col_ideal_num = pd.to_numeric(col_ideal_raw.str.replace(",", ".", regex=False), errors="coerce")
    prov_norm = si["Proveedor"].fillna("").astype(str).map(normalizar_proveedor)

    mask_completo = (
        (si["Proveedor"].fillna("").astype(str).str.strip() != "")
        & prov_norm.isin(pv_validos)
        & (col_ideal_raw != "")
        & col_ideal_num.notna()
        & (col_ideal_num > 0)
    )

    cols = ["Producto", "CODIGO", "Proveedor"]
    if "Proveedor 2" in si.columns:
        cols.append("Proveedor 2")
    cols.append(col_ideal)

    df = si.loc[mask_completo, cols].copy()
    df.rename(columns={col_ideal: "Stock Ideal"}, inplace=True)
    df["Stock Ideal"] = pd.to_numeric(df["Stock Ideal"], errors="coerce").fillna(0)
    # Si el codigo no esta en Dux, el producto se borro: no se pide (Tati, 2026-11-11).
    df = pd.merge(df, stock_real, on="CODIGO", how="inner")
    df["Stock Real"] = df["Stock Real"].fillna(0)

    df["Es_Frac"] = df["Producto"].apply(es_frac)
    df["Stock Real"]  = df["Stock Real"].astype(float)
    df["Stock Ideal"] = df["Stock Ideal"].astype(float)
    df.loc[df["Es_Frac"], "Stock Real"]  = df.loc[df["Es_Frac"], "Stock Real"] / 10
    df.loc[df["Es_Frac"], "Stock Ideal"] = df.loc[df["Es_Frac"], "Stock Ideal"] / 10

    df = df[(df["Stock Ideal"] > 0) &
            ((df["Stock Ideal"] == 1) | (df["Stock Real"] <= df["Stock Ideal"] * umbral))].copy()
    df["Diferencia"] = df["Stock Ideal"] - df["Stock Real"]
    df = df[df["Diferencia"] > 0].copy()
    df["Costo"] = df["CODIGO"].map(mapa_costo).fillna(0)

    prov_clave = prov["Proveedor"].fillna("").astype(str).map(normalizar_proveedor)
    mapa_sem = dict(zip(prov_clave, prov["semana"].apply(parse_semanas)))
    mapa_met = dict(zip(prov_clave, prov["metodo de pedido"].fillna("")))
    mapa_tel = dict(zip(prov_clave, prov["Whatsapp"].fillna("").astype(str)))

    p2 = "Proveedor 2" if "Proveedor 2" in df.columns else None
    df["Proveedor2"] = df[p2].fillna("").astype(str) if p2 else ""
    df["p1_norm"] = df["Proveedor"].map(normalizar_proveedor)
    df["p2_norm"] = df["Proveedor2"].map(normalizar_proveedor)
    df["sem_p1"] = df["p1_norm"].apply(lambda p: mapa_sem.get(p, []))
    df["sem_p2"] = df["p2_norm"].apply(lambda p: mapa_sem.get(p, []))
    df["hab_p1"] = df["sem_p1"].apply(lambda s: semana in s)
    df["hab_p2"] = df["sem_p2"].apply(lambda s: semana in s)
    df["met_p1"] = df["p1_norm"].apply(lambda p: mapa_met.get(p, ""))
    df["met_p2"] = df["p2_norm"].apply(lambda p: mapa_met.get(p, ""))
    df["tel_p1"] = df["p1_norm"].apply(lambda p: mapa_tel.get(p, ""))
    df["tel_p2"] = df["p2_norm"].apply(lambda p: mapa_tel.get(p, ""))

    # Solo urgencias que quedaron fuera del semanal de esta semana.
    df = df[~(df["hab_p1"] | df["hab_p2"])].copy()
    if df.empty:
        return df, prov

    df["ProveedorExtra"] = df["Proveedor"]
    ambos = (df["Proveedor2"].astype(str).str.strip() != "") & (df["p2_norm"].isin(pv_validos))
    df["ProveedorExtra2"] = ""
    df.loc[ambos, "ProveedorExtra2"] = df.loc[ambos, "Proveedor2"]
    return df, prov


def cargar_pedido_extraordinario_v2(localidad, semana, umbral=0.3):
    sr = leer_excel("Stock real y codigos de product")
    si = leer_excel("Stock")
    prov = leer_excel("proveedores datos", dtype={"Whatsapp": str})

    sr.rename(columns={"CÃ³digo Producto": "CODIGO", "CÃƒÂ³digo Producto": "CODIGO"}, inplace=True)
    si.rename(columns={"CÃ“DIGO": "CODIGO", "CÃƒâ€œDIGO": "CODIGO"}, inplace=True)

    sr.rename(columns={"CÃ³digo Producto": "CODIGO", "Codigo Producto": "CODIGO"}, inplace=True)
    si.rename(columns={"CÃ“DIGO": "CODIGO", "Codigo": "CODIGO"}, inplace=True)

    if "CODIGO" not in sr.columns:
        raise ValueError("Falta la columna de cÃ³digo en 'Stock real y codigos de product'.")
    if "CODIGO" not in si.columns:
        raise ValueError("Falta la columna de cÃ³digo en 'Stock'.")

    sr["CODIGO"] = norm_cod(sr["CODIGO"])
    si["CODIGO"] = norm_cod(si["CODIGO"])

    col_sr = f"Stock Real {localidad}"
    if col_sr not in sr.columns:
        if "Stock Real" in sr.columns:
            col_sr = "Stock Real"
        elif len(sr.columns) > 2:
            col_sr = sr.columns[2]
        else:
            raise ValueError("No se encontrÃ³ columna de stock real en la hoja tÃ©cnica.")

    sr[col_sr] = pd.to_numeric(
        sr[col_sr].astype(str).str.replace(",", ".", regex=False),
        errors="coerce"
    ).fillna(0).clip(lower=0)
    stock_real = sr[["CODIGO", col_sr]].rename(columns={col_sr: "Stock Real"}).copy()

    mapa_costo = {}
    if "Costo Dux" in sr.columns:
        sr["Costo Dux"] = pd.to_numeric(
            sr["Costo Dux"].astype(str).str.replace(",", ".", regex=False),
            errors="coerce"
        ).fillna(0)
        mapa_costo = dict(zip(sr["CODIGO"], sr["Costo Dux"]))

    col_ideal = f"Stock Ideal {localidad}"
    if col_ideal not in si.columns:
        raise ValueError(f"No existe la columna '{col_ideal}' en la hoja Stock.")

    pv_validos = set(prov["Proveedor"].dropna().astype(str).map(normalizar_proveedor))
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
    df = unificar_proveedores(df, prov)
    df.rename(columns={col_ideal: "Stock Ideal"}, inplace=True)
    df["Stock Ideal"] = pd.to_numeric(
        df["Stock Ideal"].astype(str).str.replace(",", ".", regex=False),
        errors="coerce"
    ).fillna(0)
    # Si el codigo no esta en Dux, el producto se borro: no se pide (Tati, 2026-11-11).
    df = pd.merge(df, stock_real, on="CODIGO", how="inner")
    df["Stock Real"] = df["Stock Real"].fillna(0)

    df["Es_Frac"] = df["Producto"].apply(es_frac)
    df["Stock Real"] = df["Stock Real"].astype(float)
    df["Stock Ideal"] = df["Stock Ideal"].astype(float)
    df.loc[df["Es_Frac"], "Stock Real"] = df.loc[df["Es_Frac"], "Stock Real"] / 10
    df.loc[df["Es_Frac"], "Stock Ideal"] = df.loc[df["Es_Frac"], "Stock Ideal"] / 10

    df = df[(df["Stock Ideal"] > 0) &
            ((df["Stock Ideal"] == 1) | (df["Stock Real"] <= df["Stock Ideal"] * umbral))].copy()
    df["Diferencia"] = df["Stock Ideal"] - df["Stock Real"]
    df = df[df["Diferencia"] > 0].copy()
    df["Costo"] = df["CODIGO"].map(mapa_costo).fillna(0)

    prov_clave = prov["Proveedor"].fillna("").astype(str).map(normalizar_proveedor)
    mapa_sem = dict(zip(prov_clave, prov["semana"].apply(parse_semanas)))
    mapa_met = dict(zip(prov_clave, prov["metodo de pedido"].fillna("")))
    mapa_tel = dict(zip(prov_clave, prov["Whatsapp"].fillna("").astype(str)))

    p2 = "Proveedor 2" if "Proveedor 2" in df.columns else None
    df["Proveedor2"] = df[p2].fillna("").astype(str) if p2 else ""
    df["p1_norm"] = df["Proveedor"].map(normalizar_proveedor)
    df["p2_norm"] = df["Proveedor2"].map(normalizar_proveedor)
    df["sem_p1"] = df["p1_norm"].apply(lambda p: mapa_sem.get(p, []))
    df["sem_p2"] = df["p2_norm"].apply(lambda p: mapa_sem.get(p, []))
    df["hab_p1"] = df["sem_p1"].apply(lambda s: semana in s)
    df["hab_p2"] = df["sem_p2"].apply(lambda s: semana in s)

    df = df[~(df["hab_p1"] | df["hab_p2"])].copy()
    if df.empty:
        return df, prov

    df["ProveedorExtra"] = df["Proveedor"]
    ambos = (df["Proveedor2"].astype(str).str.strip() != "") & (df["p2_norm"].isin(pv_validos))
    df["ProveedorExtra2"] = ""
    df.loc[ambos, "ProveedorExtra2"] = df.loc[ambos, "Proveedor2"]
    return df, prov


def listar_proveedores_registrados():
    prov = leer_excel("proveedores datos", dtype={"Whatsapp": str})
    return sorted(prov["Proveedor"].dropna().astype(str).str.strip().unique().tolist())


def cargar_pedido_por_proveedor(localidad, proveedor_elegido, umbral=0.3):
    """Igual a cargar_datos, pero sin filtrar por semana: trae TODO lo que
    esta bajo de stock para el proveedor elegido, sin importar que semana
    tenga asignada."""
    sr = leer_excel("Stock real y codigos de product")
    si = leer_excel("Stock")

    sr = _asegurar_columna_codigo(sr)
    si = _asegurar_columna_codigo(si)
    sr["CODIGO"] = norm_cod(sr["CODIGO"])
    si["CODIGO"] = norm_cod(si["CODIGO"])

    col_sr = f"Stock Real {localidad}"
    if col_sr not in sr.columns:
        col_sr = "Stock Real" if "Stock Real" in sr.columns else sr.columns[2] if len(sr.columns) > 2 else None
        if col_sr is None:
            raise ValueError("No se encontrÃ³ columna de Stock Real en la hoja.")
    sr[col_sr] = pd.to_numeric(
        sr[col_sr].astype(str).str.replace(",", ".", regex=False), errors="coerce"
    ).fillna(0).clip(lower=0)
    stock_real = sr[["CODIGO", col_sr]].rename(columns={col_sr: "Stock Real"}).copy()

    mapa_costo = {}
    if "Costo Dux" in sr.columns:
        sr["Costo Dux"] = pd.to_numeric(sr["Costo Dux"].astype(str).str.replace(",", ".", regex=False), errors="coerce").fillna(0)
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
    df["Stock Ideal"] = pd.to_numeric(df["Stock Ideal"].astype(str).str.replace(",", ".", regex=False), errors="coerce").fillna(0)
    # Si el codigo no esta en Dux, el producto se borro: no se pide (Tati, 2026-11-11).
    df = pd.merge(df, stock_real, on="CODIGO", how="inner")
    df["Stock Real"] = df["Stock Real"].fillna(0)

    df["Es_Frac"] = df["Producto"].apply(es_frac)
    df["Stock Real"]  = df["Stock Real"].astype(float)
    df["Stock Ideal"] = df["Stock Ideal"].astype(float)
    df.loc[df["Es_Frac"], "Stock Real"]  = df.loc[df["Es_Frac"], "Stock Real"]  / 10
    df.loc[df["Es_Frac"], "Stock Ideal"] = df.loc[df["Es_Frac"], "Stock Ideal"] / 10

    df = df[(df["Stock Ideal"] > 0) &
            ((df["Stock Ideal"] == 1) | (df["Stock Real"] <= df["Stock Ideal"] * umbral))].copy()
    df["Diferencia"] = df["Stock Ideal"] - df["Stock Real"]
    df = df[df["Diferencia"] > 0].copy()
    df["Costo"] = df["CODIGO"].map(mapa_costo).fillna(0)

    p2 = "Proveedor 2" if "Proveedor 2" in df.columns else None
    df["Proveedor2"] = df[p2].fillna("").astype(str) if p2 else ""

    clave = normalizar_proveedor(proveedor_elegido)
    es_p1 = df["Proveedor"].apply(lambda p: normalizar_proveedor(p) == clave)
    es_p2 = df["Proveedor2"].apply(lambda p: normalizar_proveedor(p) == clave)
    df = df[es_p1 | es_p2].copy()

    return df


def sincronizar_stock(df_dux, df_stock):
    codigos_dux   = set(df_dux["CODIGO"].astype(str).str.strip())
    codigos_stock = set(df_stock["CODIGO"].astype(str).str.strip())
    nuevos        = codigos_dux - codigos_stock
    eliminados    = codigos_stock - codigos_dux

    nuevos_df = df_dux[df_dux["CODIGO"].astype(str).str.strip().isin(nuevos)][["Producto", "CODIGO"]].copy()
    nuevos_df["Proveedor"]             = ""
    nuevos_df["Proveedor 2"]           = ""
    nuevos_df["Stock Ideal San Jorge"] = 0
    nuevos_df["Stock Ideal El Trebol"] = 0

    # No eliminamos filas automÃ¡ticamente: pueden tener configuraciÃ³n manual valiosa.
    df_actualizado = df_stock.copy()
    df_actualizado = pd.concat([df_actualizado, nuevos_df], ignore_index=True)

    return list(nuevos), list(eliminados), df_actualizado


def generar_excel_pedido(proveedor, productos_df, localidad, fecha, carpeta, con_stock=False):
    wb = Workbook()
    ws = wb.active
    ws.title = "Pedido"

    verde_osc = "2D6A4F"; verde_med = "40916C"; amarillo = "FFF9C4"
    hdr_font  = Font(name="Arial", bold=True, color="FFFFFF", size=11)
    hdr_fill  = PatternFill("solid", fgColor=verde_osc)
    body_font = Font(name="Arial", size=10)
    center    = Alignment(horizontal="center", vertical="center")
    left      = Alignment(horizontal="left",   vertical="center", wrap_text=True)
    thin      = Side(style="thin", color="CCCCCC")
    border    = Border(left=thin, right=thin, top=thin, bottom=thin)

    def cel(row, col, valor="", font=None, fill=None, align=None):
        c = ws.cell(row=row, column=col, value=valor)
        if font:  c.font  = font
        if fill:  c.fill  = fill
        if align: c.alignment = align
        c.border = border
        return c

    ult = "E" if con_stock else "D"  # sin stock real el Excel tiene 4 columnas
    ws.merge_cells(f"A1:{ult}1")
    c = ws["A1"]
    c.value     = f"ORDEN DE COMPRA - BUENA VIDA {localidad.upper()}"
    c.font      = Font(name="Arial", bold=True, size=13, color="FFFFFF")
    c.fill      = PatternFill("solid", fgColor=verde_osc)
    c.alignment = center

    ws.merge_cells(f"A2:{ult}2")
    c = ws["A2"]
    c.value     = f"Proveedor: {proveedor}     |     Fecha: {fecha}     |     Contacto Tati: 3406457748"
    c.font      = Font(name="Arial", size=10, color="FFFFFF")
    c.fill      = PatternFill("solid", fgColor=verde_med)
    c.alignment = center

    ws.merge_cells(f"A3:{ult}3")
    c = ws["A3"]
    c.value     = "Por favor confirmar recepcion. Enviar la menor cantidad de bultos posible."
    c.font      = Font(name="Arial", italic=True, size=9, color="555555")
    c.fill      = PatternFill("solid", fgColor="F0F4F0")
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
    for _, row in productos_df.iterrows():
        cant_val, cant_str = fmt_cant(row["Diferencia"], row["Es_Frac"])
        if cant_val is None:
            continue
        n += 1
        display  = limpiar(row["Producto"]) if row["Es_Frac"] else row["Producto"]
        real_str = f"{row['Stock Real']:.1f} kg" if row["Es_Frac"] else f"{row['Stock Real']:.0f}"
        bg = PatternFill("solid", fgColor="FFFFFF" if n % 2 == 0 else "F0F7F0")
        cel(fila, 1, n,        font=body_font, fill=bg, align=center)
        cel(fila, 2, display,  font=body_font, fill=bg, align=left)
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
    c.font      = Font(name="Arial", italic=True, size=9, color="666666")
    c.alignment = Alignment(horizontal="left", wrap_text=True)
    ws.row_dimensions[fila].height = 28
    ws.freeze_panes = "A5"

    nombre_archivo = re.sub(r'[\\/*?:"<>|]', "_", proveedor)
    ruta = os.path.join(carpeta, f"PEDIDO - {nombre_archivo}.xlsx")
    wb.save(ruta)
    return ruta


def generar_nota_control(alertas, localidad, fecha, semana, carpeta):
    sin_p  = alertas["sin_proveedor"]
    pnr    = alertas["prov_no_reg"]
    sin_si = alertas["sin_stock_ideal"]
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

    ruta = os.path.join(carpeta, "NOTA DE CONTROL.xlsx")
    wb.save(ruta)
    return ruta


# â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•
# INTERFAZ GRÃFICA
# â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•

class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("BUENA VIDA v4.17 - Sistema de Pedidos")
        self.geometry("980x740")
        self.minsize(860, 600)
        self.configure(bg=C_BG)

        _init_drive()
        self.dux_token     = leer_token_dux()
        self._cancelar_imp = threading.Event()  # para cancelar importaciÃ³n

        self.df_global      = None
        self.alertas_global = None
        self.prov_raw       = None
        self.semana_var     = tk.IntVar(value=sem_actual(datetime.now().day))
        self.loc_var        = tk.StringVar(value="San Jorge")
        self.umbral_var     = tk.DoubleVar(value=0.3)
        self.checks         = {}
        self.cantidades     = {}
        self.cant_original  = {}
        self.prov_sel       = {}
        self.prov_override  = {}
        self.prov_original  = {}
        self.df_dux_cache   = None
        self.config_vars    = {}
        self.extra_df_global = None
        self.extra_prov_raw = None
        self.extra_checks = {}
        self.extra_cantidades = {}
        self.extra_cant_original = {}
        self.extra_prov_override = {}
        self.extra_prov_original = {}
        self.extra_recal_vars = {}
        self.extra_recal_window = None
        self.puntual_df_global = None
        self.puntual_checks = {}
        self.puntual_cantidades = {}
        self.puntual_cant_original = {}
        self.loc_puntual_var = tk.StringVar(value="San Jorge")
        self.umbral_puntual_var = tk.DoubleVar(value=0.3)
        self.proveedor_puntual_var = tk.StringVar()
        self.ctrl_stock_df = None
        self.ctrl_stock_vars = {}
        self.ctrl_stock_ok = {}
        self.ctrl_stock_loc_var = tk.StringVar(value="San Jorge")
        self.ctrl_stock_cant_var = tk.IntVar(value=8)
        self.base_hist_folder = Path(os.path.dirname(os.path.abspath(__file__))) / CARPETA_BASE_HISTORICA
        self.hist_cache = None
        self.hist_suggest_window = None
        self.hist_provider_window = None
        self.hist_ideal_vars = {}
        self.hist_provider_vars = {}

        self._ui()
        self._avisar_si_algo_anda_mal()

    def _avisar_si_algo_anda_mal(self):
        """Un cartel al abrir, ademas de la franja, cuando hay algo que impide trabajar."""
        if not getattr(self, "problemas_salud", None):
            return
        texto = "\n\n".join("%s\n\nQue hacer: %s" % (q, h) for q, h in self.problemas_salud)
        messagebox.showerror("Revisar antes de hacer un pedido", texto)

    # â”€â”€ Header y tabs â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

    def _ui(self):
        h = tk.Frame(self, bg=C_HEADER, pady=10)
        h.pack(fill="x")
        tk.Label(h, text="BUENA VIDA v4.17 - Sistema de Pedidos",
                 font=F_TITLE, fg="white", bg=C_HEADER).pack()
        tk.Label(h, text="FranciSoluciones", font=F_SMALL, fg="#a8dadc", bg=C_HEADER).pack()

        bar = tk.Frame(h, bg=C_HEADER)
        bar.pack(pady=(4, 0))
        modo_bg = "#1b4332" if _drive_ok else "#7f4f24"
        tk.Label(bar, text=f"  {modo_conexion()}  ", font=("Segoe UI", 8, "bold"),
                 fg="white", bg=modo_bg, padx=6, pady=2).pack(side="left", padx=4)
        dux_bg  = "#1565c0" if self.dux_token else "#7f4f24"
        dux_txt = "  Dux API conectada  " if self.dux_token else "  Sin token Dux  "
        tk.Label(bar, text=dux_txt, font=("Segoe UI", 8, "bold"),
                 fg="white", bg=dux_bg, padx=6, pady=2).pack(side="left", padx=4)

        # Franja de salud, siempre a la vista. Si algo esta mal tiene que saltar a los
        # ojos y decir QUE HACER, no quedar en un cartelito que se pasa por alto.
        self.problemas_salud, self.avisos_salud = revisar_salud()
        if self.problemas_salud or self.avisos_salud:
            rojo = bool(self.problemas_salud)
            fondo = "#c1121f" if rojo else C_WARN_BG
            letra = "white" if rojo else C_TEXT
            franja = tk.Frame(self, bg=fondo, pady=6)
            franja.pack(fill="x")
            tk.Label(franja,
                     text=("REVISAR ESTO ANTES DE HACER UN PEDIDO" if rojo else "Para tener en cuenta"),
                     font=("Segoe UI", 10, "bold"), fg=letra, bg=fondo,
                     anchor="w").pack(fill="x", padx=12)
            for que, hacer in (self.problemas_salud + self.avisos_salud):
                tk.Label(franja, text="- " + que, font=("Segoe UI", 9, "bold"),
                         fg=letra, bg=fondo, anchor="w", justify="left",
                         wraplength=930).pack(fill="x", padx=24)
                tk.Label(franja, text="Que hacer: " + hacer, font=("Segoe UI", 9),
                         fg=letra, bg=fondo, anchor="w", justify="left",
                         wraplength=930).pack(fill="x", padx=36, pady=(0, 4))

        style = ttk.Style()
        style.theme_use("clam")
        style.configure("TNotebook",     background=C_BG, borderwidth=0)
        style.configure("TNotebook.Tab", font=("Segoe UI", 10, "bold"),
                        padding=[14, 6], background="#d0ead0", foreground=C_TEXT)
        style.map("TNotebook.Tab",
                  background=[("selected", C_HEADER)],
                  foreground=[("selected", "white")])

        self.var_stock_excel = tk.BooleanVar(value=False)  # "Incluir stock real en el Excel"
        self.nb = ttk.Notebook(self)
        self.nb.pack(fill="both", expand=True)

        self.tab_pedidos  = tk.Frame(self.nb, bg=C_BG)
        self.tab_faltante = tk.Frame(self.nb, bg=C_BG)
        self.tab_extra    = tk.Frame(self.nb, bg=C_BG)
        self.tab_sync     = tk.Frame(self.nb, bg=C_BG)
        self.tab_config   = tk.Frame(self.nb, bg=C_BG)
        self.tab_hist     = tk.Frame(self.nb, bg=C_BG)

        self.nb.add(self.tab_pedidos,  text="  Generar pedidos  ")
        self.nb.add(self.tab_faltante, text="  Control rapido stock  ")
        self.nb.add(self.tab_extra,    text="  Pedido extraordinario  ")
        self.nb.add(self.tab_sync,     text="  Sincronizar con Dux  ")
        self.nb.add(self.tab_config,   text="  Productos sin datos  ")
        self.nb.add(self.tab_hist,     text="  Base historica  ")

        self._ui_pedidos()
        self._ui_faltante()
        self._ui_extra()
        self._ui_sync()
        self._ui_config()
        self._ui_hist()

    # â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•
    # TAB 1 â€” GENERAR PEDIDOS
    # â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•

    def _ui_pedidos(self):
        p   = self.tab_pedidos
        cfg = tk.Frame(p, bg=C_BG, padx=16, pady=10)
        cfg.pack(fill="x")

        tk.Label(cfg, text="Localidad:", font=F_SUB, bg=C_BG).grid(row=0, column=0, sticky="w", padx=(0, 6))
        for i, loc in enumerate(["San Jorge", "El Trebol"]):
            tk.Radiobutton(cfg, text=loc, variable=self.loc_var, value=loc,
                           font=F_BODY, bg=C_BG, activebackground=C_BG).grid(row=0, column=i+1, padx=4, sticky="w")

        tk.Label(cfg, text="Semana:", font=F_SUB, bg=C_BG).grid(row=0, column=4, sticky="w", padx=(20, 6))
        for i, s in enumerate([1, 2, 3, 4]):
            tk.Radiobutton(cfg, text=str(s), variable=self.semana_var, value=s,
                           font=F_BODY, bg=C_BG, activebackground=C_BG).grid(row=0, column=5+i, padx=2, sticky="w")

        tk.Label(cfg, text="Pedir si stock â‰¤:", font=F_SUB, bg=C_BG).grid(row=0, column=10, sticky="w", padx=(20, 6))
        for i, (lbl, val) in enumerate([("0%", 0.0), ("10%", 0.1), ("20%", 0.2), ("30%", 0.3), ("40%", 0.4), ("50%", 0.5)]):
            tk.Radiobutton(cfg, text=lbl, variable=self.umbral_var, value=val,
                           font=F_BODY, bg=C_BG, activebackground=C_BG).grid(row=0, column=11+i, padx=2, sticky="w")

        self.btn_cargar = self._btn(cfg, "  Cargar productos  ", self._cargar, C_BTN)
        self.btn_cargar.grid(row=0, column=10, padx=(20, 0))

        ttk.Separator(p).pack(fill="x")

        self.canvas = tk.Canvas(p, bg=C_BG, highlightthickness=0)
        sc = ttk.Scrollbar(p, orient="vertical", command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=sc.set)
        sc.pack(side="right", fill="y")
        self.canvas.pack(side="left", fill="both", expand=True)
        self.canvas.bind("<Configure>",
                         lambda e: self.canvas.itemconfig(self._cwin, width=e.width))
        self.canvas.bind("<Enter>",
                         lambda e: self.canvas.bind_all("<MouseWheel>",
                             lambda ev: self.canvas.yview_scroll(int(-1*(ev.delta/120)), "units")))
        self.canvas.bind("<Leave>",
                         lambda e: self.canvas.unbind_all("<MouseWheel>"))

        self.inner = tk.Frame(self.canvas, bg=C_BG)
        self._cwin = self.canvas.create_window((0, 0), window=self.inner, anchor="nw")
        self.inner.bind("<Configure>",
                        lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))

        ft = tk.Frame(p, bg="#e8e8e0", pady=8)
        ft.pack(fill="x", side="bottom")
        self.btn_gen = self._btn(ft, "Generar pedidos en Excel", self._confirmar_y_generar,
                                 C_BTN, size=11, state="disabled")
        self.btn_gen.pack(side="left", padx=16)
        tk.Checkbutton(ft, text="Incluir stock real en el Excel", variable=self.var_stock_excel,
                       font=F_SMALL, bg="#e8e8e0", activebackground="#e8e8e0").pack(side="left")
        tk.Label(ft, text="Quitar productos o cambiar cantidades no cambia el stock ideal.",
                 font=F_SMALL, bg="#e8e8e0", fg=C_SUB).pack(side="right", padx=16)
        self.lbl_est = tk.Label(ft, text="", font=F_SMALL, bg="#e8e8e0", fg=C_SUB)
        self.lbl_est.pack(side="left", padx=8)

    def _cargar(self):
        for w in self.inner.winfo_children():
            w.destroy()
        self.checks.clear(); self.prov_sel.clear()
        self.cantidades.clear(); self.cant_original.clear()
        self.prov_override.clear(); self.prov_original.clear()
        self.btn_gen.config(state="disabled")
        self.lbl_est.config(text="Cargando...")
        self.update()

        loc = self.loc_var.get(); sem = self.semana_var.get(); umbral = self.umbral_var.get()
        try:
            df, alertas, mapa_sem, prov_raw = cargar_datos(loc, sem, umbral)
        except Exception as ex:
            messagebox.showerror("Error al cargar", str(ex))
            self.lbl_est.config(text="")
            return

        self.df_global = df; self.alertas_global = alertas
        self.prov_raw  = prov_raw
        self.loc_act   = loc; self.sem_act = sem

        if df.empty:
            tk.Label(self.inner, text="No hay productos para pedir esta semana.",
                     font=F_SUB, bg=C_BG, fg=C_SUB, pady=30).pack()
        else:
            self._panel_proveedores_rich(df, mapa_sem, sem)

        self._panel_alertas(alertas, loc)

        if not df.empty:
            self.btn_gen.config(state="normal")
        n = df["Proveedor"].nunique() if not df.empty else 0
        self.lbl_est.config(text=f"Semana {sem} | {loc} | {n} proveedor(es)")

    def _panel_proveedores(self, df, mapa_sem, sem):
        vistos = set()
        for _, row in df.iterrows():
            p1  = str(row["Proveedor"]).strip()
            h1  = row["hab_p1"]
            key = p1 if h1 else str(row.get("Proveedor2", "")).strip()
            if key in vistos:
                continue
            vistos.add(key)
            sub = df[df["Proveedor"].astype(str).str.strip() == p1].copy()
            if sub.empty:
                sub = df[df.get("Proveedor2", pd.Series(dtype=str)).astype(str).str.strip() == key].copy()
            self._card_proveedor(key, sub, h1, row)

    def _card_proveedor(self, prov_key, sub, es_p1, row_ref):
        card = tk.LabelFrame(self.inner, text=f"  {prov_key}  ",
                             font=F_SUB, bg=C_BG, fg=C_HEADER,
                             padx=10, pady=8, relief="groove")
        card.pack(fill="x", padx=16, pady=6)

        met = row_ref["met_p1"] if es_p1 else row_ref["met_p2"]
        tel = row_ref["tel_p1"] if es_p1 else row_ref["tel_p2"]
        tk.Label(card, text=f"Metodo: {met or '-'}   |   Tel: {tel or '-'}",
                 font=F_SMALL, bg=C_BG, fg=C_SUB).pack(anchor="w")

        self.checks[prov_key]        = {}
        self.cantidades[prov_key]    = {}
        self.cant_original[prov_key] = {}

        for _, r in sub.iterrows():
            cod  = str(r["CODIGO"]).strip()
            frac = r["Es_Frac"]
            cant_val, cant_str = fmt_cant(r["Diferencia"], frac)
            if cant_val is None:
                continue

            fila = tk.Frame(card, bg=C_BG)
            fila.pack(fill="x", pady=1)

            var = tk.BooleanVar(value=True)
            self.checks[prov_key][cod] = var
            tk.Checkbutton(fila, variable=var, bg=C_BG, activebackground=C_BG).pack(side="left")

            nombre_disp = limpiar(r["Producto"]) if frac else r["Producto"]
            real_str    = f"{r['Stock Real']:.1f} kg" if frac else f"{r['Stock Real']:.0f}"
            tk.Label(fila, text=nombre_disp, font=F_BODY, bg=C_BG, fg=C_TEXT,
                     width=45, anchor="w").pack(side="left")
            tk.Label(fila, text=f"Stock: {real_str}", font=F_SMALL, bg=C_BG,
                     fg=C_SUB, width=14).pack(side="left")

            cant_var = tk.DoubleVar(value=cant_val)
            self.cantidades[prov_key][cod]    = cant_var
            self.cant_original[prov_key][cod] = cant_val
            tk.Entry(fila, textvariable=cant_var, width=8,
                     font=F_BODY, justify="center").pack(side="left", padx=4)
            tk.Label(fila, text="kg" if frac else "u",
                     font=F_SMALL, bg=C_BG, fg=C_SUB).pack(side="left")

    def _panel_proveedores_rich(self, df, mapa_sem, sem):
        claves = df.apply(
            lambda r: str(r["Proveedor"]).strip() if r["hab_p1"] else str(r.get("Proveedor2", "")).strip(),
            axis=1,
        )
        vistos = set()
        for idx, row in df.iterrows():
            key = claves.loc[idx]
            if key in vistos:
                continue
            vistos.add(key)
            p1 = str(row["Proveedor"]).strip()
            p2 = str(row.get("Proveedor2", "")).strip()
            h1 = row["hab_p1"]
            h2 = row["hab_p2"]
            mask = claves == key
            self._card_rich(key, p1, p2, h1, h2, df[mask], mapa_sem, sem)

    def _card_rich(self, key, p1, p2, h1, h2, grupo, mapa_sem, sem):
        frame = tk.Frame(self.inner, bg=C_WHITE, highlightbackground="#c8d8c8",
                         highlightthickness=1)
        frame.pack(fill="x", padx=14, pady=(8, 0))

        hdr = tk.Frame(frame, bg=C_HEADER, padx=12, pady=6, cursor="hand2")
        hdr.pack(fill="x")
        metodo = grupo["met_p1"].iloc[0] or grupo["met_p2"].iloc[0]

        var_prov = tk.BooleanVar(value=True)

        def _marcar_prov(v=var_prov, k=key):
            self._marcar(k, v.get())

        tk.Checkbutton(hdr, variable=var_prov, bg=C_HEADER, activebackground=C_HEADER,
                       selectcolor=C_HEADER, command=_marcar_prov, cursor="hand2").pack(side="left", padx=(0, 4))

        lbl_flecha = tk.Label(hdr, text="[+]", font=F_SUB, fg="white", bg=C_HEADER, width=3)
        lbl_flecha.pack(side="left")
        lbl_key = tk.Label(hdr, text=key, font=F_SUB, fg="white", bg=C_HEADER)
        lbl_key.pack(side="left")
        lbl_metodo = tk.Label(hdr, text=f"[{metodo.upper()}]", font=F_SMALL, fg="#a8dadc", bg=C_HEADER)
        lbl_metodo.pack(side="left", padx=8)
        tk.Label(hdr, text=f"{len(grupo)} productos", font=F_SMALL, fg="#a8dadc", bg=C_HEADER).pack(side="right")

        body = tk.Frame(frame, bg=C_WHITE)

        def _toggle_body(event=None):
            if body.winfo_ismapped():
                body.pack_forget()
                lbl_flecha.config(text="[+]")
            else:
                body.pack(fill="x")
                lbl_flecha.config(text="[-]")

        for w in (hdr, lbl_flecha, lbl_key, lbl_metodo):
            w.bind("<Button-1>", _toggle_body)

        hay_alguno_con_ambos = any(
            row["hab_p1"] and row["hab_p2"] and str(row.get("Proveedor 2", row.get("Proveedor2", ""))).strip() not in ("", "nan")
            for _, row in grupo.iterrows()
        )
        if not hay_alguno_con_ambos and not grupo["hab_p1"].iloc[0] and grupo["hab_p2"].iloc[0]:
            p2_first = str(grupo.iloc[0].get("Proveedor2", "")).strip()
            if p2_first not in ("", "nan"):
                av = tk.Frame(body, bg="#e3f2fd", padx=10, pady=4)
                av.pack(fill="x")
                ss1 = ",".join(map(str, mapa_sem.get(p1, [])))
                tk.Label(av, text=f"'{p1}' corresponde a sem. {ss1}. Esta semana se pide a '{p2}'.",
                         font=F_SMALL, bg="#e3f2fd", fg="#0d47a1").pack(anchor="w")
        elif hay_alguno_con_ambos:
            av = tk.Frame(body, bg="#e8f5e9", padx=10, pady=4)
            av.pack(fill="x")
            tk.Label(av, text="Algunos productos tienen ambos proveedores disponibles; podÃ©s cambiar con el botÃ³n.",
                     font=F_SMALL, bg="#e8f5e9", fg="#1b5e20").pack(anchor="w")

        tbl = tk.Frame(body, bg=C_WHITE, padx=10, pady=4)
        tbl.pack(fill="x")
        cols_hdr = [("OK", 3, "center"), ("Producto", 36, "w"),
                    ("Stock real", 11, "center"), ("A pedir", 12, "center"),
                    ("Ajustar", 14, "center")]
        if hay_alguno_con_ambos:
            cols_hdr.append(("Proveedor", 20, "center"))
        for ci, (h, w, anc) in enumerate(cols_hdr):
            tk.Label(tbl, text=h, font=("Segoe UI", 9, "bold"), bg="#d8ead8",
                     fg=C_HEADER, width=w, anchor=anc, pady=3, padx=3).grid(
                row=0, column=ci, padx=1, pady=0, sticky="ew"
            )
        ttk.Separator(tbl, orient="horizontal").grid(
            row=1, column=0, columnspan=len(cols_hdr), sticky="ew", pady=1
        )

        self.checks[key] = {}
        self.cantidades[key] = {}
        self.cant_original[key] = {}

        for i, (_, row) in enumerate(grupo.iterrows(), 2):
            nombre = row["Producto"]
            codigo = row["CODIGO"]
            frac = row["Es_Frac"]
            p2_row = str(row.get("Proveedor 2", row.get("Proveedor2", ""))).strip()
            cant_v, _ = fmt_cant(row["Diferencia"], frac)
            if cant_v is None:
                continue

            disp = limpiar(nombre) if frac else nombre
            real_s = f"{row['Stock Real']:.1f}{'kg' if frac else ''}"
            bg = C_WHITE if i % 2 == 0 else C_ROW_ALT
            paso = 0.5 if frac else 1.0

            var = tk.BooleanVar(value=True)
            cant_var = tk.DoubleVar(value=cant_v)
            self.checks[key][codigo] = var
            self.cantidades[key][codigo] = cant_var
            self.cant_original[key][codigo] = cant_v

            tk.Checkbutton(tbl, variable=var, bg=bg, activebackground=bg).grid(row=i, column=0, pady=1)
            tk.Label(tbl, text=disp, font=F_SMALL, bg=bg, anchor="w", width=40, wraplength=300).grid(
                row=i, column=1, sticky="w", padx=2
            )
            tk.Label(tbl, text=real_s, font=F_SMALL, bg=bg, fg="#999").grid(row=i, column=2)

            def _fmt(v, f=frac):
                if f:
                    s = f"{v:.1f}".rstrip("0").rstrip(".")
                    return f"{s} kg"
                s = f"{v:.2f}".rstrip("0").rstrip(".")
                return s

            lbl_cant = tk.Label(tbl, text=_fmt(cant_v), font=("Segoe UI", 11, "bold"),
                                bg=bg, fg=C_HEADER, relief="flat", padx=4, width=8)
            lbl_cant.grid(row=i, column=3, sticky="ew")

            adj = tk.Frame(tbl, bg=bg)
            adj.grid(row=i, column=4, padx=2)

            def _menos(cv=cant_var, lbl=lbl_cant, p=paso, f=frac, cod=codigo, k=key):
                nuevo = max(0.0, round((cv.get() - p) * 100) / 100)
                cv.set(nuevo)
                lbl.config(text=_fmt(nuevo, f))
                orig = self.cant_original[k][cod]
                lbl.config(fg="#e76f51" if abs(nuevo - orig) > 0.01 else C_HEADER)

            def _mas(cv=cant_var, lbl=lbl_cant, p=paso, f=frac, cod=codigo, k=key):
                nuevo = round((cv.get() + p) * 100) / 100
                cv.set(nuevo)
                lbl.config(text=_fmt(nuevo, f))
                orig = self.cant_original[k][cod]
                lbl.config(fg="#e76f51" if abs(nuevo - orig) > 0.01 else C_HEADER)

            tk.Button(adj, text="-", command=_menos, font=("Segoe UI", 9, "bold"),
                      bg="#fce4e4", fg=C_WARN, relief="flat", width=2, cursor="hand2").pack(side="left", padx=1)
            tk.Button(adj, text="+", command=_mas, font=("Segoe UI", 9, "bold"),
                      bg="#e8f5e9", fg=C_BTN, relief="flat", width=2, cursor="hand2").pack(side="left", padx=1)

            fila_ambos_disp = row["hab_p1"] and row["hab_p2"] and p2_row not in ("", "nan")
            if hay_alguno_con_ambos:
                if fila_ambos_disp:
                    # El proveedor 1 de ESTE producto, no el del primero de la tarjeta:
                    # con p1 los productos iban al proveedor equivocado (2026-12-05).
                    p1_row = str(row["Proveedor"]).strip()
                    prov_var = tk.StringVar(value=p1_row)
                    self.prov_override[codigo] = prov_var
                    self.prov_original[codigo] = p1_row

                    pf = tk.Frame(tbl, bg=bg)
                    pf.grid(row=i, column=5, padx=4)
                    lbl_prov = tk.Label(pf, text=p1_row, font=("Segoe UI", 8, "bold"),
                                        bg=bg, fg=C_HEADER, width=18, anchor="w")
                    lbl_prov.pack(side="left")
                    alt = p2_row

                    def _toggle(pv=prov_var, lp=lbl_prov, pr1=p1_row, pr2=alt):
                        actual = pv.get()
                        nuevo = pr2 if actual == pr1 else pr1
                        pv.set(nuevo)
                        lp.config(text=nuevo, fg="#e76f51" if nuevo != pr1 else C_HEADER)

                    tk.Button(pf, text=f"> {alt[:12]}", command=_toggle,
                              font=("Segoe UI", 7), bg="#fff3cd", fg="#7d5a00",
                              relief="flat", cursor="hand2", padx=3).pack(side="left", padx=2)
                else:
                    tk.Label(tbl, text="", bg=bg).grid(row=i, column=5)

        ctrl = tk.Frame(body, bg=C_WHITE, padx=10, pady=3)
        ctrl.pack(fill="x")
        self._btn(ctrl, "Marcar todos", lambda k=key: self._marcar(k, True), "#e8f5e9", fg=C_BTN, size=9).pack(side="left", padx=2)
        self._btn(ctrl, "Desmarcar todos", lambda k=key: self._marcar(k, False), "#fce4e4", fg=C_WARN, size=9).pack(side="left", padx=2)

    def _marcar(self, key, val):
        for v in self.checks[key].values():
            v.set(val)

    def _panel_alertas(self, alertas, loc):
        sin_p  = alertas["sin_proveedor"]
        pnr    = alertas["prov_no_reg"]
        sin_si = alertas["sin_stock_ideal"]
        if not sin_p and not pnr and not sin_si:
            return
        frame = tk.LabelFrame(self.inner, text="  Alertas  ",
                              font=F_SUB, bg="#fff3cd", fg=C_WARN,
                              padx=10, pady=8, relief="groove")
        frame.pack(fill="x", padx=16, pady=6)
        total = len(set(sin_p) | set([x[0] for x in pnr]) | set(sin_si))
        tk.Label(frame,
                 text=f"{total} producto(s) con datos incompletos - no aparecen en los pedidos.\n"
                      "Completalos en la tab 'Productos sin datos'.",
                 font=F_SMALL, bg="#fff3cd", fg=C_WARN, justify="left").pack(anchor="w")

    def _confirmar_y_generar(self):
        """FIX: muestra resumen de costo antes de generar."""
        if self.df_global is None or self.df_global.empty:
            return

        total_productos = 0
        total_costo = 0.0
        detalle_prov = {}
        grupos_prov = {}

        for key, prod_vars in self.checks.items():
            for cod, v in prod_vars.items():
                if not v.get():
                    continue
                total_productos += 1
                prov_final = self.prov_override[cod].get() if cod in self.prov_override else key
                grupos_prov.setdefault(prov_final, []).append(cod)
                row = self.df_global[self.df_global["CODIGO"].astype(str).str.strip() == str(cod).strip()]
                if row.empty:
                    continue
                cant = self.cantidades[key].get(cod, tk.DoubleVar(value=0)).get()
                costo_prod = float(row.iloc[0].get("Costo", 0) or 0) * cant
                total_costo += costo_prod
                detalle_prov[prov_final] = detalle_prov.get(prov_final, 0.0) + costo_prod

        n_prov = len(grupos_prov)

        # Armar top 5 proveedores por costo
        top5 = sorted(detalle_prov.items(), key=lambda x: x[1], reverse=True)[:5]
        top5_txt = "\n".join([f"  - {p}: ${c:,.0f}" for p, c in top5])

        costo_txt = f"${total_costo:,.0f}" if total_costo > 0 else "Sin datos de costo"

        msg = (
            f"RESUMEN DEL PEDIDO\n"
            f"{'-'*35}\n"
            f"Proveedores:    {n_prov}\n"
            f"Productos:      {total_productos}\n"
            f"Costo estimado: {costo_txt}\n"
        )
        if top5:
            msg += f"\nTop proveedores por costo:\n{top5_txt}\n"

        msg += f"\n{'-'*35}\nConfirmas la generacion de los pedidos?"

        if messagebox.askyesno("Confirmar pedido", msg):
            self._generar()

    def _generar(self):
        if self.df_global is None or self.df_global.empty:
            return
        fecha_dt = datetime.now()
        fecha = fecha_dt.strftime("%d/%m/%Y")
        carpeta = _crear_carpeta_local_pedidos(self.loc_act, self.sem_act, False, fecha_dt)

        generados = []
        pedidos_generados = 0
        df = self.df_global.copy()
        for key, prod_vars in self.checks.items():
            for cod, v in prod_vars.items():
                if not v.get():
                    continue
                nueva = self.cantidades[key].get(cod, tk.DoubleVar()).get()
                df.loc[df["CODIGO"] == cod, "Diferencia"] = nueva

        grupos_prov = {}
        for key, prod_vars in self.checks.items():
            for cod, v in prod_vars.items():
                if not v.get():
                    continue
                prov_final = self.prov_override[cod].get() if cod in self.prov_override else key
                grupos_prov.setdefault(prov_final, []).append(cod)

        for prov_elegido, cods in grupos_prov.items():
            sub = df[df["CODIGO"].isin(cods) & (df["Diferencia"] > 0)].copy()
            if sub.empty:
                continue
            ruta = generar_excel_pedido(prov_elegido, sub, self.loc_act, fecha, carpeta,
                                        con_stock=self.var_stock_excel.get())
            if ruta:
                generados.append(ruta)
                pedidos_generados += 1

        nota = generar_nota_control(self.alertas_global or {"sin_proveedor": [], "prov_no_reg": [], "sin_stock_ideal": []},
                                    self.loc_act, fecha, self.sem_act, carpeta)
        if nota:
            generados.append(nota)

        if generados:
            messagebox.showinfo(
                "Pedidos generados",
                f"Se generaron {pedidos_generados} pedido(s) en:\n{carpeta}"
            )
            webbrowser.open(carpeta)
        else:
            messagebox.showinfo("Sin pedidos", "No se genero ningun pedido.")

    # â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•
    # TAB 2 â€” FALTANTE DE PROVEEDOR
    # â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•

    def _obtener_control_stock_df(self, localidad, cantidad=8):
        sr = leer_excel("Stock real y codigos de product")
        si = leer_excel("Stock")

        def canon_col(nombre):
            s = str(nombre or "").strip().upper()
            s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode("ascii")
            s = re.sub(r"[^A-Z0-9]+", " ", s)
            return re.sub(r"\s+", " ", s).strip()

        def buscar_col(df, opciones):
            objetivos = {canon_col(x) for x in opciones}
            for col in df.columns:
                if canon_col(col) in objetivos:
                    return col
            return None

        col_cod_sr = buscar_col(sr, ["CODIGO", "Codigo Producto", "Codigo"])
        col_cod_si = buscar_col(si, ["CODIGO", "Codigo Producto", "Codigo"])
        col_prod = buscar_col(si, ["Producto"])
        col_prov = buscar_col(si, ["Proveedor"])
        col_sr = buscar_col(sr, [f"Stock Real {localidad}", "Stock Real"])
        col_ideal = buscar_col(si, [f"Stock Ideal {localidad}"])

        if not col_cod_sr or not col_cod_si:
            raise ValueError("Falta la columna de codigo para hacer el control rapido.")
        if not col_prod or not col_prov:
            raise ValueError("La hoja Stock no tiene Producto o Proveedor.")
        if not col_sr:
            raise ValueError(f"No existe la columna de stock real para {localidad}.")
        if not col_ideal:
            raise ValueError(f"No existe la columna de stock ideal para {localidad}.")

        def limpiar_cod_serie(serie):
            return serie.astype(str).str.strip()

        base = si[[col_prod, col_cod_si, col_prov, col_ideal]].copy()
        base.columns = ["Producto", "CODIGO", "Proveedor", "Stock Ideal"]
        base["CODIGO"] = limpiar_cod_serie(base["CODIGO"])
        base["Proveedor"] = base["Proveedor"].fillna("").astype(str).str.strip()
        base["Stock Ideal"] = pd.to_numeric(
            base["Stock Ideal"].astype(str).str.replace(",", ".", regex=False),
            errors="coerce"
        ).fillna(0)
        base = base[(base["Proveedor"] != "") & (base["Stock Ideal"] > 0)].copy()

        real = sr[[col_cod_sr, col_sr]].copy()
        real.columns = ["CODIGO", "Stock Sistema"]
        real["CODIGO"] = limpiar_cod_serie(real["CODIGO"])
        real["Stock Sistema"] = pd.to_numeric(
            real["Stock Sistema"].astype(str).str.replace(",", ".", regex=False),
            errors="coerce"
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
            ascending=[True, True, False, True]
        ).head(int(cantidad)).reset_index(drop=True)
        return df[["CODIGO", "Producto", "Proveedor", "Stock Sistema", "Stock Ideal", "Prioridad"]]

    def _ui_faltante(self):
        p = self.tab_faltante

        intro = tk.Frame(p, bg="#e8f5e9", padx=16, pady=12)
        intro.pack(fill="x")
        tk.Label(intro, text="Control rapido de stock - muestreo",
                 font=F_SUB, bg="#e8f5e9", fg="#2d6a4f").pack(anchor="w")
        tk.Label(
            intro,
            text="Genera una lista corta de productos prioritarios para revisar fisicamente en gondola o deposito.\n"
                 "No cambia nada en Drive: solo ayuda a detectar diferencias rapido.",
            font=F_BODY, bg="#e8f5e9", fg="#355070"
        ).pack(anchor="w", pady=4)

        cfg = tk.Frame(p, bg=C_BG, padx=16, pady=10)
        cfg.pack(fill="x")

        tk.Label(cfg, text="Localidad:", font=F_SUB, bg=C_BG).grid(row=0, column=0, sticky="w", padx=(0, 6))
        for i, loc in enumerate(["San Jorge", "El Trebol"]):
            tk.Radiobutton(cfg, text=loc, variable=self.ctrl_stock_loc_var, value=loc,
                           font=F_BODY, bg=C_BG, activebackground=C_BG).grid(row=0, column=i + 1, padx=4, sticky="w")

        tk.Label(cfg, text="Muestra:", font=F_SUB, bg=C_BG).grid(row=0, column=4, sticky="w", padx=(20, 6))
        for i, cant in enumerate([5, 8, 12]):
            tk.Radiobutton(cfg, text=str(cant), variable=self.ctrl_stock_cant_var, value=cant,
                           font=F_BODY, bg=C_BG, activebackground=C_BG).grid(row=0, column=5 + i, padx=3, sticky="w")

        self._btn(cfg, "Generar control rapido", self._cargar_control_stock, "#4d7c0f", size=11).grid(
            row=0, column=9, padx=(20, 0), sticky="w"
        )

        self.ctrl_stock_status = tk.Label(
            p,
            text="Elegi sucursal y cantidad de productos. El sistema prioriza criticos y atencion.",
            font=F_SMALL, bg=C_BG, fg=C_SUB
        )
        self.ctrl_stock_status.pack(anchor="w", padx=20, pady=(0, 6))

        body = tk.Frame(p, bg=C_BG)
        body.pack(fill="both", expand=True)
        self.ctrl_stock_canvas = tk.Canvas(body, bg=C_BG, highlightthickness=0)
        sc = ttk.Scrollbar(body, orient="vertical", command=self.ctrl_stock_canvas.yview)
        self.ctrl_stock_canvas.configure(yscrollcommand=sc.set)
        sc.pack(side="right", fill="y")
        self.ctrl_stock_canvas.pack(side="left", fill="both", expand=True)

        self.ctrl_stock_inner = tk.Frame(self.ctrl_stock_canvas, bg=C_BG)
        self._cwin_ctrl = self.ctrl_stock_canvas.create_window((0, 0), window=self.ctrl_stock_inner, anchor="nw")
        self.ctrl_stock_inner.bind(
            "<Configure>",
            lambda e: self.ctrl_stock_canvas.configure(scrollregion=self.ctrl_stock_canvas.bbox("all"))
        )
        self.ctrl_stock_canvas.bind(
            "<Configure>",
            lambda e: self.ctrl_stock_canvas.itemconfigure(self._cwin_ctrl, width=e.width)
        )

        ft = tk.Frame(p, bg=C_BG, padx=16, pady=10)
        ft.pack(fill="x")
        self._btn(ft, "Marcar todos OK", lambda: self._marcar_control_stock(True), "#e9f5db", fg="#2d6a4f", size=9).pack(
            side="left", padx=4
        )
        self._btn(
            ft, "Desmarcar todos OK", lambda: self._marcar_control_stock(False), "#fce4e4", fg=C_WARN, size=9
        ).pack(side="left", padx=4)
        self._btn(ft, "Revisar diferencias", self._resumen_control_stock, "#2a9d8f", size=10).pack(
            side="right", padx=4
        )

    def _cargar_control_stock(self):
        try:
            for w in self.ctrl_stock_inner.winfo_children():
                w.destroy()
            self.ctrl_stock_df = self._obtener_control_stock_df(
                self.ctrl_stock_loc_var.get(),
                self.ctrl_stock_cant_var.get()
            )
            self.ctrl_stock_vars = {}
            self.ctrl_stock_ok = {}

            if self.ctrl_stock_df.empty:
                self.ctrl_stock_status.config(text="No se encontraron productos para revisar con ese criterio.")
                return

            self.ctrl_stock_status.config(
                text=f"Control generado para {self.ctrl_stock_loc_var.get()}: {len(self.ctrl_stock_df)} producto(s)."
            )

            headers = ["OK", "Codigo", "Producto", "Proveedor", "Sistema", "Ideal", "Fisico", "Prioridad"]
            widths = [5, 10, 33, 18, 8, 8, 8, 12]
            for j, (txt, width) in enumerate(zip(headers, widths)):
                tk.Label(
                    self.ctrl_stock_inner, text=txt, font=("Segoe UI", 9, "bold"),
                    bg="#d0ead0", fg=C_HEADER, width=width, anchor="w"
                ).grid(row=0, column=j, sticky="ew", padx=1, pady=1)

            for i, row in self.ctrl_stock_df.iterrows():
                key = str(i)
                ok_var = tk.BooleanVar(value=False)
                fis_var = tk.StringVar(value="")
                self.ctrl_stock_ok[key] = ok_var
                self.ctrl_stock_vars[key] = fis_var

                prioridad = str(row["Prioridad"])
                color = {"Critico": "#d62828", "Atencion": "#f77f00", "Control": "#2a9d8f"}.get(prioridad, C_SUB)

                tk.Checkbutton(self.ctrl_stock_inner, variable=ok_var, bg=C_BG, activebackground=C_BG).grid(
                    row=i + 1, column=0, padx=4
                )
                tk.Label(self.ctrl_stock_inner, text=str(row["CODIGO"]), font=F_BODY, bg=C_BG, anchor="w", width=10).grid(
                    row=i + 1, column=1, sticky="w", padx=1, pady=1
                )
                tk.Label(self.ctrl_stock_inner, text=str(row["Producto"])[:40], font=F_BODY, bg=C_BG, anchor="w", width=33).grid(
                    row=i + 1, column=2, sticky="w", padx=1, pady=1
                )
                tk.Label(self.ctrl_stock_inner, text=str(row["Proveedor"])[:24], font=F_SMALL, bg=C_BG, anchor="w", width=18).grid(
                    row=i + 1, column=3, sticky="w", padx=1, pady=1
                )
                tk.Label(self.ctrl_stock_inner, text=str(row["Stock Sistema"]), font=F_BODY, bg=C_BG, anchor="center", width=8).grid(
                    row=i + 1, column=4, padx=1, pady=1
                )
                tk.Label(self.ctrl_stock_inner, text=str(row["Stock Ideal"]), font=F_BODY, bg=C_BG, anchor="center", width=8).grid(
                    row=i + 1, column=5, padx=1, pady=1
                )
                tk.Entry(self.ctrl_stock_inner, textvariable=fis_var, width=8, justify="center").grid(
                    row=i + 1, column=6, padx=1, pady=1
                )
                tk.Label(
                    self.ctrl_stock_inner, text=prioridad, font=("Segoe UI", 9, "bold"),
                    bg=C_BG, fg=color, anchor="w", width=12
                ).grid(row=i + 1, column=7, sticky="w", padx=1, pady=1)

        except Exception as ex:
            messagebox.showerror("Error", str(ex))

    def _marcar_control_stock(self, valor):
        for var in self.ctrl_stock_ok.values():
            var.set(valor)

    def _resumen_control_stock(self):
        if self.ctrl_stock_df is None or self.ctrl_stock_df.empty:
            messagebox.showinfo("Sin control", "Primero genera un control rapido.")
            return

        diferencias = []
        pendientes = 0
        ok_count = 0

        for i, row in self.ctrl_stock_df.iterrows():
            key = str(i)
            marcado_ok = self.ctrl_stock_ok[key].get()
            raw = str(self.ctrl_stock_vars[key].get()).strip()

            if marcado_ok:
                ok_count += 1
                continue

            if raw == "":
                pendientes += 1
                continue

            fisico = pd.to_numeric(pd.Series([raw]).str.replace(",", ".", regex=False), errors="coerce").iloc[0]
            if pd.isna(fisico):
                pendientes += 1
                continue

            sistema = float(row["Stock Sistema"])
            if float(fisico) != sistema:
                diferencias.append(
                    f"{row['CODIGO']} - {row['Producto']}: sistema {sistema} / fisico {float(fisico)}"
                )
            else:
                ok_count += 1

        if not diferencias and pendientes == 0:
            messagebox.showinfo(
                "Control rapido",
                f"Control terminado.\n\nOK: {ok_count}\nSin diferencias cargadas."
            )
            return

        texto = [
            f"OK: {ok_count}",
            f"Diferencias: {len(diferencias)}",
            f"Pendientes: {pendientes}",
            "",
        ]
        if diferencias:
            texto.append("Productos con diferencia:")
            texto.extend(diferencias[:15])
            if len(diferencias) > 15:
                texto.append(f"... y {len(diferencias) - 15} mas")

        messagebox.showinfo("Resumen del control", "\n".join(texto))

    # â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•
    # TAB 3 â€” SINCRONIZAR CON DUX
    # â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•

    def _ui_extra(self):
        p = self.tab_extra

        intro = tk.Frame(p, bg="#fdecc8", padx=16, pady=12)
        intro.pack(fill="x")
        tk.Label(intro, text="Pedido extraordinario - faltantes urgentes fuera de semana",
                 font=F_SUB, bg="#fdecc8", fg="#a04a00").pack(anchor="w")
        tk.Label(intro,
                 text="Busca productos con stock bajo para el local elegido, pero que no entran en el pedido semanal de esta semana.\n"
                      "Sirve para resolver urgencias reales sin mezclar todo con el pedido normal.",
                 font=F_BODY, bg="#fdecc8", fg="#7f4f24").pack(anchor="w", pady=4)

        ttk.Separator(p).pack(fill="x", pady=8)

        cfg = tk.Frame(p, bg=C_BG, padx=16, pady=10)
        cfg.pack(fill="x")

        tk.Label(cfg, text="Localidad:", font=F_SUB, bg=C_BG).grid(row=0, column=0, sticky="w", padx=(0, 6))
        for i, loc in enumerate(["San Jorge", "El Trebol"]):
            tk.Radiobutton(cfg, text=loc, variable=self.loc_var, value=loc,
                           font=F_BODY, bg=C_BG, activebackground=C_BG).grid(row=0, column=i+1, padx=4, sticky="w")

        tk.Label(cfg, text="Semana:", font=F_SUB, bg=C_BG).grid(row=0, column=4, sticky="w", padx=(20, 6))
        for i, s in enumerate([1, 2, 3, 4]):
            tk.Radiobutton(cfg, text=str(s), variable=self.semana_var, value=s,
                           font=F_BODY, bg=C_BG, activebackground=C_BG).grid(row=0, column=5+i, padx=2, sticky="w")

        tk.Label(cfg, text="Pedir si stock <=:", font=F_SUB, bg=C_BG).grid(row=0, column=10, sticky="w", padx=(20, 6))
        for i, (lbl, val) in enumerate([("0%", 0.0), ("10%", 0.1), ("20%", 0.2), ("30%", 0.3), ("40%", 0.4), ("50%", 0.5)]):
            tk.Radiobutton(cfg, text=lbl, variable=self.umbral_var, value=val,
                           font=F_BODY, bg=C_BG, activebackground=C_BG).grid(row=0, column=11+i, padx=2, sticky="w")

        self._btn(cfg, "Buscar sugerencias extraordinarias",
                  self._cargar_extra, "#c46b00").grid(row=0, column=18, padx=(20, 0), sticky="e")

        tk.Label(cfg,
                 text="Elegi aca mismo la sucursal, semana y umbral del extraordinario. No hace falta volver a la pestana 1.",
                 font=F_SMALL, bg=C_BG, fg=C_SUB).grid(row=1, column=0, columnspan=19, sticky="w", pady=(8, 0))

        self.lbl_extra_estado = tk.Label(p, text="", font=F_SMALL, bg=C_BG, fg=C_SUB)
        self.lbl_extra_estado.pack(anchor="w", padx=16)

        self.extra_canvas = tk.Canvas(p, bg=C_BG, highlightthickness=0)
        sc = ttk.Scrollbar(p, orient="vertical", command=self.extra_canvas.yview)
        self.extra_canvas.configure(yscrollcommand=sc.set)
        sc.pack(side="right", fill="y")
        self.extra_canvas.pack(side="left", fill="both", expand=True)
        self.extra_canvas.bind("<Configure>",
                               lambda e: self.extra_canvas.itemconfig(self._cwin_extra, width=e.width))
        self.extra_canvas.bind("<Enter>",
                               lambda e: self.extra_canvas.bind_all("<MouseWheel>",
                                   lambda ev: self.extra_canvas.yview_scroll(int(-1*(ev.delta/120)), "units")))
        self.extra_canvas.bind("<Leave>",
                               lambda e: self.extra_canvas.unbind_all("<MouseWheel>"))

        self.extra_inner = tk.Frame(self.extra_canvas, bg=C_BG)
        self._cwin_extra = self.extra_canvas.create_window((0, 0), window=self.extra_inner, anchor="nw")
        self.extra_inner.bind("<Configure>",
                              lambda e: self.extra_canvas.configure(scrollregion=self.extra_canvas.bbox("all")))

        ft = tk.Frame(p, bg="#e8e8e0", pady=8)
        ft.pack(fill="x", side="bottom")
        self.btn_gen_extra = self._btn(ft, "Generar pedido extraordinario en Excel",
                                       self._confirmar_y_generar_extra, "#c46b00",
                                       size=11, state="disabled")
        self.btn_gen_extra.pack(side="left", padx=16)
        tk.Checkbutton(ft, text="Incluir stock real en el Excel", variable=self.var_stock_excel,
                       font=F_SMALL, bg="#e8e8e0", activebackground="#e8e8e0").pack(side="left")
        tk.Label(ft, text="Quitar productos o cambiar cantidades no cambia el stock ideal.",
                 font=F_SMALL, bg="#e8e8e0", fg=C_SUB).pack(side="right", padx=16)
        self.lbl_extra_resumen = tk.Label(ft, text="", font=F_SMALL, bg="#e8e8e0", fg=C_SUB)
        self.lbl_extra_resumen.pack(side="left", padx=8)

        ttk.Separator(p).pack(fill="x", side="bottom", pady=4)

        punt = tk.LabelFrame(p, text="  Pedido a proveedor puntual (ignora semana asignada)  ",
                             font=F_SUB, bg="#eef6ff", fg="#0d47a1", padx=12, pady=10, relief="groove")
        punt.pack(fill="x", side="bottom", padx=16, pady=(4, 8))

        fila1 = tk.Frame(punt, bg="#eef6ff")
        fila1.pack(fill="x")
        tk.Label(fila1, text="Proveedor:", font=F_SUB, bg="#eef6ff").pack(side="left", padx=(0, 6))
        self.cb_proveedor_puntual = ttk.Combobox(fila1, textvariable=self.proveedor_puntual_var,
                                                 values=[], state="readonly", width=32)
        self.cb_proveedor_puntual.pack(side="left", padx=(0, 16))

        tk.Label(fila1, text="Localidad:", font=F_SUB, bg="#eef6ff").pack(side="left", padx=(0, 6))
        for loc in ["San Jorge", "El Trebol"]:
            tk.Radiobutton(fila1, text=loc, variable=self.loc_puntual_var, value=loc,
                          font=F_BODY, bg="#eef6ff", activebackground="#eef6ff").pack(side="left", padx=2)

        tk.Label(fila1, text="Umbral:", font=F_SUB, bg="#eef6ff").pack(side="left", padx=(16, 6))
        for lbl, val in [("0%", 0.0), ("10%", 0.1), ("20%", 0.2), ("30%", 0.3), ("40%", 0.4), ("50%", 0.5)]:
            tk.Radiobutton(fila1, text=lbl, variable=self.umbral_puntual_var, value=val,
                          font=F_BODY, bg="#eef6ff", activebackground="#eef6ff").pack(side="left", padx=2)

        self._btn(fila1, "Buscar", self._cargar_puntual, "#0d47a1").pack(side="left", padx=(16, 0))

        self.lbl_puntual_estado = tk.Label(punt, text="", font=F_SMALL, bg="#eef6ff", fg=C_SUB)
        self.lbl_puntual_estado.pack(anchor="w", pady=(6, 0))

        punt_list_wrap = tk.Frame(punt, bg="#eef6ff")
        punt_list_wrap.pack(fill="both", expand=True)

        self.puntual_canvas = tk.Canvas(punt_list_wrap, bg="#eef6ff", highlightthickness=0, height=320)
        sc_p = ttk.Scrollbar(punt_list_wrap, orient="vertical", command=self.puntual_canvas.yview)
        self.puntual_canvas.configure(yscrollcommand=sc_p.set)
        sc_p.pack(side="right", fill="y")
        self.puntual_canvas.pack(side="left", fill="both", expand=True)
        self.puntual_canvas.bind("<Enter>",
                                 lambda e: self.puntual_canvas.bind_all("<MouseWheel>",
                                     lambda ev: self.puntual_canvas.yview_scroll(int(-1*(ev.delta/120)), "units")))
        self.puntual_canvas.bind("<Leave>",
                                 lambda e: self.puntual_canvas.unbind_all("<MouseWheel>"))

        self.puntual_inner = tk.Frame(self.puntual_canvas, bg="#eef6ff")
        self._cwin_puntual = self.puntual_canvas.create_window((0, 0), window=self.puntual_inner, anchor="nw")
        self.puntual_canvas.bind("<Configure>",
                                 lambda e: self.puntual_canvas.itemconfig(self._cwin_puntual, width=e.width))
        self.puntual_inner.bind("<Configure>",
                                lambda e: self.puntual_canvas.configure(scrollregion=self.puntual_canvas.bbox("all")))

        self.btn_gen_puntual = self._btn(punt, "Generar pedido de este proveedor en Excel",
                                        self._confirmar_y_generar_puntual, "#0d47a1", state="disabled")
        self.btn_gen_puntual.pack(anchor="w", pady=(8, 0))
        tk.Checkbutton(punt, text="Incluir stock real en el Excel", variable=self.var_stock_excel,
                       font=F_SMALL, bg=punt.cget("bg"), activebackground=punt.cget("bg")).pack(anchor="w")

        try:
            self.cb_proveedor_puntual["values"] = listar_proveedores_registrados()
        except Exception:
            pass

    def _cargar_puntual(self):
        for w in self.puntual_inner.winfo_children():
            w.destroy()
        self.puntual_checks.clear()
        self.puntual_cantidades.clear()
        self.puntual_cant_original.clear()
        self.btn_gen_puntual.config(state="disabled")
        self.lbl_puntual_estado.config(text="Buscando...")
        self.update()

        proveedor = self.proveedor_puntual_var.get().strip()
        if not proveedor:
            self.lbl_puntual_estado.config(text="Elegi un proveedor de la lista.")
            return

        loc = self.loc_puntual_var.get()
        umbral = self.umbral_puntual_var.get()

        try:
            df = cargar_pedido_por_proveedor(loc, proveedor, umbral)
        except Exception as ex:
            messagebox.showerror("Error", str(ex))
            self.lbl_puntual_estado.config(text="Error al buscar productos")
            return

        self.puntual_df_global = df

        if df.empty:
            tk.Label(self.puntual_inner,
                    text="Este proveedor no tiene productos bajo el umbral elegido.",
                    font=F_BODY, bg="#eef6ff", fg=C_SUB, pady=16).pack()
            self.lbl_puntual_estado.config(text=f"Sin productos para {proveedor} en {loc}")
            return

        self._card_puntual(proveedor, df)
        self.btn_gen_puntual.config(state="normal")
        self.lbl_puntual_estado.config(text=f"{len(df)} producto(s) | {proveedor} | {loc}")

    def _card_puntual(self, proveedor, grupo):
        frame = tk.Frame(self.puntual_inner, bg=C_WHITE, highlightbackground="#9dc3e6",
                         highlightthickness=1)
        frame.pack(fill="x", pady=(6, 0))

        hdr = tk.Frame(frame, bg="#0d47a1", padx=12, pady=6)
        hdr.pack(fill="x")
        tk.Label(hdr, text=proveedor, font=F_SUB, fg="white", bg="#0d47a1").pack(side="left")
        tk.Label(hdr, text=f"{len(grupo)} productos", font=F_SMALL, fg="#bcd7f5", bg="#0d47a1").pack(side="right")

        tbl = tk.Frame(frame, bg=C_WHITE, padx=10, pady=4)
        tbl.pack(fill="x")
        cols_hdr = [("OK", 3, "center"), ("Producto", 40, "w"),
                   ("Stock real", 11, "center"), ("A pedir", 12, "center"), ("Ajustar", 14, "center")]
        for ci, (h, w, anc) in enumerate(cols_hdr):
            tk.Label(tbl, text=h, font=("Segoe UI", 9, "bold"), bg="#d6e4f5",
                    fg="#0d47a1", width=w, anchor=anc, pady=3, padx=3).grid(
                row=0, column=ci, padx=1, pady=0, sticky="ew"
            )
        ttk.Separator(tbl, orient="horizontal").grid(
            row=1, column=0, columnspan=len(cols_hdr), sticky="ew", pady=1
        )

        self.puntual_checks[proveedor] = {}
        self.puntual_cantidades[proveedor] = {}
        self.puntual_cant_original[proveedor] = {}

        for i, (_, row) in enumerate(grupo.iterrows(), 2):
            nombre = row["Producto"]
            codigo = row["CODIGO"]
            frac = row["Es_Frac"]
            cant_v, _ = fmt_cant(row["Diferencia"], frac)
            if cant_v is None:
                continue

            disp = limpiar(nombre) if frac else nombre
            real_s = f"{row['Stock Real']:.1f}{'kg' if frac else ''}"
            bg = C_WHITE if i % 2 == 0 else C_ROW_ALT
            paso = 0.5 if frac else 1.0

            var = tk.BooleanVar(value=True)
            cant_var = tk.DoubleVar(value=cant_v)
            self.puntual_checks[proveedor][codigo] = var
            self.puntual_cantidades[proveedor][codigo] = cant_var
            self.puntual_cant_original[proveedor][codigo] = cant_v

            tk.Checkbutton(tbl, variable=var, bg=bg, activebackground=bg).grid(row=i, column=0, pady=1)
            tk.Label(tbl, text=disp, font=F_SMALL, bg=bg, anchor="w", width=40, wraplength=320).grid(
                row=i, column=1, sticky="w", padx=2
            )
            tk.Label(tbl, text=real_s, font=F_SMALL, bg=bg, fg="#999").grid(row=i, column=2)

            def _fmt(v, f=frac):
                if f:
                    s = f"{v:.1f}".rstrip("0").rstrip(".")
                    return f"{s} kg"
                s = f"{v:.2f}".rstrip("0").rstrip(".")
                return s

            lbl_cant = tk.Label(tbl, text=_fmt(cant_v), font=("Segoe UI", 11, "bold"),
                               bg=bg, fg="#0d47a1", relief="flat", padx=4, width=8)
            lbl_cant.grid(row=i, column=3, sticky="ew")

            adj = tk.Frame(tbl, bg=bg)
            adj.grid(row=i, column=4, padx=2)

            def _menos(cv=cant_var, lbl=lbl_cant, p=paso, f=frac, cod=codigo, k=proveedor):
                nuevo = max(0.0, round((cv.get() - p) * 100) / 100)
                cv.set(nuevo)
                lbl.config(text=_fmt(nuevo, f))
                orig = self.puntual_cant_original[k][cod]
                lbl.config(fg="#e76f51" if abs(nuevo - orig) > 0.01 else "#0d47a1")

            def _mas(cv=cant_var, lbl=lbl_cant, p=paso, f=frac, cod=codigo, k=proveedor):
                nuevo = round((cv.get() + p) * 100) / 100
                cv.set(nuevo)
                lbl.config(text=_fmt(nuevo, f))
                orig = self.puntual_cant_original[k][cod]
                lbl.config(fg="#e76f51" if abs(nuevo - orig) > 0.01 else "#0d47a1")

            tk.Button(adj, text="-", command=_menos, font=("Segoe UI", 9, "bold"),
                     bg="#fce4e4", fg=C_WARN, relief="flat", width=2, cursor="hand2").pack(side="left", padx=1)
            tk.Button(adj, text="+", command=_mas, font=("Segoe UI", 9, "bold"),
                     bg="#e8f5e9", fg=C_BTN, relief="flat", width=2, cursor="hand2").pack(side="left", padx=1)

        ctrl = tk.Frame(frame, bg=C_WHITE, padx=10, pady=3)
        ctrl.pack(fill="x")
        self._btn(ctrl, "Marcar todos", lambda k=proveedor: self._marcar_puntual(k, True), "#e8f5e9", fg=C_BTN, size=9).pack(side="left", padx=2)
        self._btn(ctrl, "Desmarcar todos", lambda k=proveedor: self._marcar_puntual(k, False), "#fce4e4", fg=C_WARN, size=9).pack(side="left", padx=2)

    def _marcar_puntual(self, proveedor, val):
        for v in self.puntual_checks[proveedor].values():
            v.set(val)

    def _confirmar_y_generar_puntual(self):
        if self.puntual_df_global is None or self.puntual_df_global.empty:
            return

        proveedor = self.proveedor_puntual_var.get().strip()
        df = self.puntual_df_global.copy()
        checks = self.puntual_checks.get(proveedor, {})
        cants = self.puntual_cantidades.get(proveedor, {})

        cods_marcados = [cod for cod, v in checks.items() if v.get()]
        if not cods_marcados:
            messagebox.showinfo("Sin productos", "No hay productos marcados.")
            return

        for cod in cods_marcados:
            nueva = cants.get(cod, tk.DoubleVar()).get()
            df.loc[df["CODIGO"] == cod, "Diferencia"] = nueva

        sub = df[df["CODIGO"].isin(cods_marcados) & (df["Diferencia"] > 0)].copy()
        total_costo = float((sub["Costo"] * sub["Diferencia"]).sum())

        msg = (
            f"RESUMEN DEL PEDIDO PUNTUAL\n{'-'*35}\n"
            f"Proveedor:      {proveedor}\n"
            f"Productos:      {len(sub)}\n"
            f"Costo estimado: ${total_costo:,.0f}\n"
            f"\n{'-'*35}\nConfirmas la generacion de este pedido?"
        )
        if not messagebox.askyesno("Confirmar pedido puntual", msg):
            return

        loc = self.loc_puntual_var.get()
        fecha_dt = datetime.now()
        fecha = fecha_dt.strftime("%d/%m/%Y")
        carpeta = _crear_carpeta_local_pedidos(loc, f"Puntual-{proveedor}", True, fecha_dt)

        ruta = generar_excel_pedido(proveedor, sub, loc, fecha, carpeta,
                                    con_stock=self.var_stock_excel.get())
        if ruta:
            messagebox.showinfo("Pedido generado", f"Se genero el pedido de '{proveedor}' en:\n{carpeta}")
            webbrowser.open(carpeta)
        else:
            messagebox.showinfo("Sin pedido", "No se genero ningun pedido.")

    def _cargar_extra(self):
        for w in self.extra_inner.winfo_children():
            w.destroy()
        self.extra_checks.clear()
        self.extra_cantidades.clear()
        self.extra_cant_original.clear()
        self.extra_prov_override.clear()
        self.extra_prov_original.clear()
        self.btn_gen_extra.config(state="disabled")
        self.lbl_extra_estado.config(text="Buscando sugerencias...")
        self.lbl_extra_resumen.config(text="")
        self.update()

        loc = self.loc_var.get()
        sem = self.semana_var.get()
        umbral = self.umbral_var.get()

        try:
            df, prov_raw = cargar_pedido_extraordinario_v2(loc, sem, umbral)
        except Exception as ex:
            messagebox.showerror("Error", str(ex))
            self.lbl_extra_estado.config(text="Error al buscar sugerencias")
            return

        self.extra_df_global = df
        self.extra_prov_raw = prov_raw

        if df.empty:
            tk.Label(self.extra_inner,
                     text="No hay sugerencias extraordinarias para este local con ese umbral.",
                     font=F_SUB, bg=C_BG, fg=C_SUB, pady=30).pack()
            self.lbl_extra_estado.config(text="Sin sugerencias extraordinarias")
            return

        vistos = set()
        for _, row in df.iterrows():
            key = str(row["ProveedorExtra"]).strip()
            if key in vistos:
                continue
            vistos.add(key)
            grupo = df[df["ProveedorExtra"].astype(str).str.strip() == key].copy()
            self._card_extra(key, grupo)

        self.btn_gen_extra.config(state="normal")
        self.lbl_extra_estado.config(
            text=f"{len(df)} producto(s) urgentes fuera del ciclo semanal para {loc}"
        )
        self.lbl_extra_resumen.config(text=f"Semana {sem} | {loc} | {len(vistos)} proveedor(es)")

    def _card_extra(self, key, grupo):
        frame = tk.Frame(self.extra_inner, bg=C_WHITE, highlightbackground="#e6c79c",
                         highlightthickness=1)
        frame.pack(fill="x", padx=14, pady=(8, 0))

        hdr = tk.Frame(frame, bg="#a04a00", padx=12, pady=6)
        hdr.pack(fill="x")
        tk.Label(hdr, text=key, font=F_SUB, fg="white", bg="#a04a00").pack(side="left")
        tk.Label(hdr, text=f"{len(grupo)} sugerencia(s)", font=F_SMALL, fg="#fdecc8",
                 bg="#a04a00").pack(side="right")

        av = tk.Frame(frame, bg="#fff3cd", padx=10, pady=4)
        av.pack(fill="x")
        tk.Label(av,
                 text="Estos productos estan bajos, pero sus proveedores no tocan esta semana. Podes generar un pedido aparte.",
                 font=F_SMALL, bg="#fff3cd", fg="#7f4f24").pack(anchor="w")

        tbl = tk.Frame(frame, bg=C_WHITE, padx=10, pady=4)
        tbl.pack(fill="x")
        cols_hdr = [("OK", 3, "center"), ("Producto", 36, "w"),
                    ("Stock real", 11, "center"), ("A pedir", 12, "center"),
                    ("Ajustar", 14, "center"), ("Proveedor", 20, "center")]
        for ci, (h, w, anc) in enumerate(cols_hdr):
            tk.Label(tbl, text=h, font=("Segoe UI", 9, "bold"), bg="#f4dfc1",
                     fg="#7f4f24", width=w, anchor=anc, pady=3, padx=3).grid(
                row=0, column=ci, padx=1, pady=0, sticky="ew"
            )
        ttk.Separator(tbl, orient="horizontal").grid(
            row=1, column=0, columnspan=len(cols_hdr), sticky="ew", pady=1
        )

        self.extra_checks[key] = {}
        self.extra_cantidades[key] = {}
        self.extra_cant_original[key] = {}

        for i, (_, row) in enumerate(grupo.iterrows(), 2):
            nombre = row["Producto"]
            codigo = row["CODIGO"]
            frac = row["Es_Frac"]
            p1 = str(row["ProveedorExtra"]).strip()
            p2 = str(row.get("ProveedorExtra2", "")).strip()
            cant_v, _ = fmt_cant(row["Diferencia"], frac)
            if cant_v is None:
                continue

            disp = limpiar(nombre) if frac else nombre
            real_s = f"{row['Stock Real']:.1f}{'kg' if frac else ''}"
            bg = C_WHITE if i % 2 == 0 else C_ROW_ALT
            paso = 0.5 if frac else 1.0

            var = tk.BooleanVar(value=True)
            cant_var = tk.DoubleVar(value=cant_v)
            self.extra_checks[key][codigo] = var
            self.extra_cantidades[key][codigo] = cant_var
            self.extra_cant_original[key][codigo] = cant_v

            tk.Checkbutton(tbl, variable=var, bg=bg, activebackground=bg).grid(row=i, column=0, pady=1)
            tk.Label(tbl, text=disp, font=F_SMALL, bg=bg, anchor="w", width=40, wraplength=300).grid(
                row=i, column=1, sticky="w", padx=2
            )
            tk.Label(tbl, text=real_s, font=F_SMALL, bg=bg, fg="#999").grid(row=i, column=2)

            def _fmt(v, f=frac):
                if f:
                    s = f"{v:.1f}".rstrip("0").rstrip(".")
                    return f"{s} kg"
                s = f"{v:.2f}".rstrip("0").rstrip(".")
                return s

            lbl_cant = tk.Label(tbl, text=_fmt(cant_v), font=("Segoe UI", 11, "bold"),
                                bg=bg, fg="#a04a00", relief="flat", padx=4, width=8)
            lbl_cant.grid(row=i, column=3, sticky="ew")

            adj = tk.Frame(tbl, bg=bg)
            adj.grid(row=i, column=4, padx=2)

            def _menos(cv=cant_var, lbl=lbl_cant, p=paso, f=frac, cod=codigo, k=key):
                nuevo = max(0.0, round((cv.get() - p) * 100) / 100)
                cv.set(nuevo)
                lbl.config(text=_fmt(nuevo, f))
                orig = self.extra_cant_original[k][cod]
                lbl.config(fg="#e76f51" if abs(nuevo - orig) > 0.01 else "#a04a00")

            def _mas(cv=cant_var, lbl=lbl_cant, p=paso, f=frac, cod=codigo, k=key):
                nuevo = round((cv.get() + p) * 100) / 100
                cv.set(nuevo)
                lbl.config(text=_fmt(nuevo, f))
                orig = self.extra_cant_original[k][cod]
                lbl.config(fg="#e76f51" if abs(nuevo - orig) > 0.01 else "#a04a00")

            tk.Button(adj, text="-", command=_menos, font=("Segoe UI", 9, "bold"),
                      bg="#fce4e4", fg=C_WARN, relief="flat", width=2, cursor="hand2").pack(side="left", padx=1)
            tk.Button(adj, text="+", command=_mas, font=("Segoe UI", 9, "bold"),
                      bg="#e8f5e9", fg=C_BTN, relief="flat", width=2, cursor="hand2").pack(side="left", padx=1)

            prov_var = tk.StringVar(value=p1)
            self.extra_prov_override[codigo] = prov_var
            self.extra_prov_original[codigo] = p1

            pf = tk.Frame(tbl, bg=bg)
            pf.grid(row=i, column=5, padx=4)
            lbl_prov = tk.Label(pf, text=p1, font=("Segoe UI", 8, "bold"),
                                bg=bg, fg="#a04a00", width=18, anchor="w")
            lbl_prov.pack(side="left")

            if p2 not in ("", "nan"):
                def _toggle(pv=prov_var, lp=lbl_prov, pr1=p1, pr2=p2):
                    actual = pv.get()
                    nuevo = pr2 if actual == pr1 else pr1
                    pv.set(nuevo)
                    lp.config(text=nuevo, fg="#e76f51" if nuevo != pr1 else "#a04a00")

                tk.Button(pf, text=f"> {p2[:12]}", command=_toggle,
                          font=("Segoe UI", 7), bg="#fff3cd", fg="#7d5a00",
                          relief="flat", cursor="hand2", padx=3).pack(side="left", padx=2)

        ctrl = tk.Frame(frame, bg=C_WHITE, padx=10, pady=3)
        ctrl.pack(fill="x")
        self._btn(ctrl, "Marcar todos", lambda k=key: self._marcar_extra(k, True),
                  "#e8f5e9", fg=C_BTN, size=9).pack(side="left", padx=2)
        self._btn(ctrl, "Desmarcar todos", lambda k=key: self._marcar_extra(k, False),
                  "#fce4e4", fg=C_WARN, size=9).pack(side="left", padx=2)

    def _marcar_extra(self, key, val):
        for v in self.extra_checks.get(key, {}).values():
            v.set(val)

    def _confirmar_y_generar_extra(self):
        if self.extra_df_global is None or self.extra_df_global.empty:
            return

        total_productos = 0
        total_costo = 0.0
        detalle_prov = {}
        grupos_prov = {}

        for key, prod_vars in self.extra_checks.items():
            for cod, v in prod_vars.items():
                if not v.get():
                    continue
                total_productos += 1
                prov_final = self.extra_prov_override[cod].get() if cod in self.extra_prov_override else key
                grupos_prov.setdefault(prov_final, []).append(cod)
                row = self.extra_df_global[self.extra_df_global["CODIGO"].astype(str).str.strip() == str(cod).strip()]
                if row.empty:
                    continue
                cant = self.extra_cantidades[key].get(cod, tk.DoubleVar(value=0)).get()
                costo_prod = float(row.iloc[0].get("Costo", 0) or 0) * cant
                total_costo += costo_prod
                detalle_prov[prov_final] = detalle_prov.get(prov_final, 0.0) + costo_prod

        n_prov = len(grupos_prov)
        top5 = sorted(detalle_prov.items(), key=lambda x: x[1], reverse=True)[:5]
        top5_txt = "\n".join([f"  - {p}: ${c:,.0f}" for p, c in top5])
        costo_txt = f"${total_costo:,.0f}" if total_costo > 0 else "Sin datos de costo"

        msg = (
            f"RESUMEN DEL PEDIDO EXTRAORDINARIO\n"
            f"{'-'*35}\n"
            f"Proveedores:    {n_prov}\n"
            f"Productos:      {total_productos}\n"
            f"Costo estimado: {costo_txt}\n"
        )
        if top5:
            msg += f"\nTop proveedores por costo:\n{top5_txt}\n"
        msg += f"\n{'-'*35}\nConfirmas la generacion del pedido extraordinario?"

        if messagebox.askyesno("Confirmar pedido extraordinario", msg):
            self._generar_extra()

    def _generar_extra(self):
        if self.extra_df_global is None or self.extra_df_global.empty:
            return
        fecha_dt = datetime.now()
        fecha = fecha_dt.strftime("%d/%m/%Y")
        carpeta = _crear_carpeta_local_pedidos(self.loc_var.get(), self.semana_var.get(), True, fecha_dt)

        generados = []
        pedidos_generados = 0
        df = self.extra_df_global.copy()
        seleccion_recal = []
        for key, prod_vars in self.extra_checks.items():
            for cod, v in prod_vars.items():
                if not v.get():
                    continue
                nueva = self.extra_cantidades[key].get(cod, tk.DoubleVar()).get()
                df.loc[df["CODIGO"] == cod, "Diferencia"] = nueva
                row = df[df["CODIGO"].astype(str).str.strip() == str(cod).strip()]
                if not row.empty:
                    r = row.iloc[0]
                    ideal_actual = float(r.get("Stock Ideal", 0) or 0)
                    sugerido = round(ideal_actual + max(0, nueva), 2)
                    seleccion_recal.append({
                        "CODIGO": str(cod).strip(),
                        "Producto": str(r.get("Producto", "")).strip(),
                        "IdealActual": ideal_actual,
                        "Sugerido": sugerido,
                        "EsFrac": bool(r.get("Es_Frac", False)),
                    })

        grupos_prov = {}
        for key, prod_vars in self.extra_checks.items():
            for cod, v in prod_vars.items():
                if not v.get():
                    continue
                prov_final = self.extra_prov_override[cod].get() if cod in self.extra_prov_override else key
                grupos_prov.setdefault(prov_final, []).append(cod)

        for prov_elegido, cods in grupos_prov.items():
            sub = df[df["CODIGO"].isin(cods) & (df["Diferencia"] > 0)].copy()
            if sub.empty:
                continue
            ruta = generar_excel_pedido(prov_elegido, sub, self.loc_var.get(), fecha, carpeta,
                                        con_stock=self.var_stock_excel.get())
            if ruta:
                generados.append(ruta)
                pedidos_generados += 1

        if generados:
            messagebox.showinfo(
                "Pedido extraordinario generado",
                f"Se generaron {pedidos_generados} pedido(s) extraordinarios en:\n{carpeta}"
            )
            webbrowser.open(carpeta)
            self._ofrecer_recalibracion_extra(seleccion_recal)
        else:
            messagebox.showinfo("Sin pedidos", "No se genero ningun pedido extraordinario.")

    def _ofrecer_recalibracion_extra(self, seleccion):
        if not seleccion:
            return
        if not messagebox.askyesno(
            "Recalibrar stock ideal",
            "Este pedido extraordinario muestra que algunos productos se quedaron cortos antes de tiempo.\n\n"
            "Queres revisar una sugerencia para subir el stock ideal de esos productos en este local?"
        ):
            return
        self._abrir_recalibracion_extra(seleccion)

    def _abrir_recalibracion_extra(self, seleccion):
        if self.extra_recal_window and self.extra_recal_window.winfo_exists():
            self.extra_recal_window.destroy()

        self.extra_recal_vars = {}
        win = tk.Toplevel(self)
        win.title("Recalibrar stock ideal")
        win.geometry("980x620")
        win.configure(bg=C_BG)
        self.extra_recal_window = win

        top = tk.Frame(win, bg="#fff3cd", padx=16, pady=12)
        top.pack(fill="x")
        tk.Label(top, text="Sugerencia de recalibracion del stock ideal",
                 font=F_SUB, bg="#fff3cd", fg="#a04a00").pack(anchor="w")
        tk.Label(top,
                 text=f"Localidad: {self.loc_var.get()}. La sugerencia suma al ideal actual lo que acabas de pedir extraordinariamente.\n"
                      "Podes aceptarla, editarla o dejarla sin cambios producto por producto.",
                 font=F_BODY, bg="#fff3cd", fg="#7f4f24", justify="left").pack(anchor="w", pady=4)

        body = tk.Frame(win, bg=C_BG)
        body.pack(fill="both", expand=True)

        canvas = tk.Canvas(body, bg=C_BG, highlightthickness=0)
        sc = ttk.Scrollbar(body, orient="vertical", command=canvas.yview)
        canvas.configure(yscrollcommand=sc.set)
        sc.pack(side="right", fill="y")
        canvas.pack(side="left", fill="both", expand=True)

        inner = tk.Frame(canvas, bg=C_BG)
        canvas.create_window((0, 0), window=inner, anchor="nw")
        inner.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))

        hdr = tk.Frame(inner, bg="#f4dfc1")
        hdr.pack(fill="x", padx=8, pady=(6, 0))
        for txt, w in [("Codigo", 12), ("Producto", 42), ("Ideal actual", 12), ("Sugerido", 12), ("Guardar", 8)]:
            tk.Label(hdr, text=txt, font=("Segoe UI", 9, "bold"), bg="#f4dfc1",
                     fg="#7f4f24", width=w, anchor="w").pack(side="left", padx=2)

        for item in seleccion:
            fila = tk.Frame(inner, bg=C_BG, pady=2)
            fila.pack(fill="x", padx=8)

            var_ok = tk.BooleanVar(value=True)
            if item["EsFrac"]:
                sugerido_txt = f'{item["Sugerido"]:.1f}'.rstrip("0").rstrip(".")
                actual_txt = f'{item["IdealActual"]:.1f}'.rstrip("0").rstrip(".")
            else:
                sugerido_txt = f'{item["Sugerido"]:.0f}' if abs(item["Sugerido"] - round(item["Sugerido"])) < 0.001 else f'{item["Sugerido"]:.2f}'.rstrip("0").rstrip(".")
                actual_txt = f'{item["IdealActual"]:.0f}' if abs(item["IdealActual"] - round(item["IdealActual"])) < 0.001 else f'{item["IdealActual"]:.2f}'.rstrip("0").rstrip(".")

            var_valor = tk.StringVar(value=sugerido_txt)

            tk.Label(fila, text=item["CODIGO"], font=F_MONO, bg=C_BG, width=12, anchor="w").pack(side="left", padx=2)
            tk.Label(fila, text=item["Producto"][:40], font=F_BODY, bg=C_BG, width=42, anchor="w").pack(side="left", padx=2)
            tk.Label(fila, text=actual_txt, font=F_BODY, bg=C_BG, width=12, anchor="w").pack(side="left", padx=2)
            tk.Entry(fila, textvariable=var_valor, width=12, font=F_BODY, justify="center").pack(side="left", padx=2)
            tk.Checkbutton(fila, variable=var_ok, bg=C_BG, activebackground=C_BG).pack(side="left", padx=12)

            self.extra_recal_vars[item["CODIGO"]] = {
                "ok": var_ok,
                "valor": var_valor,
            }

        ft = tk.Frame(win, bg="#e8e8e0", pady=8)
        ft.pack(fill="x", side="bottom")
        self.lbl_extra_recal_estado = tk.Label(ft, text="", font=F_SMALL, bg="#e8e8e0", fg=C_SUB)
        self.lbl_extra_recal_estado.pack(side="left", padx=16)
        self._btn(ft, "Marcar todos", lambda: self._marcar_recalibracion_extra(True),
                  "#e8f5e9", fg=C_BTN, size=9).pack(side="left", padx=4)
        self._btn(ft, "Desmarcar todos", lambda: self._marcar_recalibracion_extra(False),
                  "#fce4e4", fg=C_WARN, size=9).pack(side="left", padx=4)
        self._btn(ft, "Guardar nuevos stock ideales",
                  self._guardar_recalibracion_extra, "#c46b00", size=11).pack(side="right", padx=16)

    def _marcar_recalibracion_extra(self, val):
        for vars_ in self.extra_recal_vars.values():
            vars_["ok"].set(val)

    def _guardar_recalibracion_extra(self):
        if not self.extra_recal_vars:
            return

        try:
            si = leer_excel("Stock")
            si.rename(columns={"CÃ“DIGO": "CODIGO", "CÃƒâ€œDIGO": "CODIGO"}, inplace=True)
            si["CODIGO"] = norm_cod(si["CODIGO"])

            col_ideal = f"Stock Ideal {self.loc_var.get()}"
            if col_ideal not in si.columns:
                raise ValueError(f"No existe la columna '{col_ideal}' en la hoja Stock.")

            cambios = 0
            for cod, vars_ in self.extra_recal_vars.items():
                if not vars_["ok"].get():
                    continue
                valor_txt = vars_["valor"].get().strip()
                if valor_txt == "":
                    continue
                try:
                    valor = float(valor_txt.replace(",", "."))
                except ValueError:
                    continue

                mask = si["CODIGO"].astype(str).str.strip() == str(cod).strip()
                if si[mask].empty:
                    continue
                si.loc[mask, col_ideal] = valor
                cambios += 1

            si.rename(columns={"CODIGO": "CÃ“DIGO"}, inplace=True)
            escribir_hoja("Stock", si)

            self.lbl_extra_recal_estado.config(text=f"âœ…  {cambios} stock ideal(es) actualizados")
            messagebox.showinfo("RecalibraciÃ³n guardada",
                                f"Se guardaron {cambios} nuevos stock ideales para {self.loc_var.get()}.")
            if self.extra_recal_window and self.extra_recal_window.winfo_exists():
                self.extra_recal_window.destroy()
        except Exception as ex:
            messagebox.showerror("Error al guardar recalibraciÃ³n", str(ex))

    def _ui_sync(self):
        p = self.tab_sync

        intro = tk.Frame(p, bg="#e3f2fd", padx=16, pady=12)
        intro.pack(fill="x")
        tk.Label(intro, text="Sincronizacion automatica con Dux",
                 font=F_SUB, bg="#e3f2fd", fg=C_DUX).pack(anchor="w")
        tk.Label(intro,
                 text="Importa el stock real y los productos directamente desde la API de Dux.\n"
                      "No hace falta que Tati exporte ni pegue nada â€” la app lo hace sola.",
                 font=F_BODY, bg="#e3f2fd", fg="#0d47a1").pack(anchor="w", pady=4)
        tk.Label(intro,
                 text="Que hace:\n"
                      "  - Trae todos los productos habilitados de Dux con su stock real por deposito\n"
                      "  - Actualiza 'Stock real y codigos de product' en Drive\n"
                      "  - Detecta productos nuevos y los agrega a 'Stock'\n"
                      "  - Detecta productos eliminados de Dux y los quita de 'Stock'\n"
                      "  - Guarda el costo de cada producto para el resumen de pedido",
                 font=F_SMALL, bg="#e3f2fd", fg=C_DUX, justify="left").pack(anchor="w")

        ttk.Separator(p).pack(fill="x", pady=8)

        mid = tk.Frame(p, bg=C_BG, padx=20)
        mid.pack(fill="both", expand=True)

        self.sync_log = scrolledtext.ScrolledText(mid, font=F_MONO, bg="#1e1e1e",
                                                   fg="#d4d4d4", height=16, relief="flat")
        self.sync_log.pack(fill="both", expand=True, pady=8)
        self.sync_log.config(state="disabled")

        btns = tk.Frame(p, bg=C_BG, pady=8)
        btns.pack(fill="x", padx=20)

        self.btn_importar = self._btn(btns, "Importar desde Dux",
                                      self._importar_dux, C_DUX)
        self.btn_importar.pack(side="left", padx=4)

        # â”€â”€ FIX: botÃ³n cancelar â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
        self.btn_cancelar = self._btn(btns, "Cancelar",
                                      self._cancelar_importacion, C_WARN,
                                      state="disabled")
        self.btn_cancelar.pack(side="left", padx=4)

        if not self.dux_token:
            self.btn_importar.config(state="disabled")
            tk.Label(btns, text="âš   Falta el archivo .env con DUX_TOKEN",
                     font=F_SMALL, bg=C_BG, fg=C_WARN).pack(side="left", padx=8)

        self.lbl_sync_estado = tk.Label(btns, text="", font=F_SMALL, bg=C_BG, fg=C_SUB)
        self.lbl_sync_estado.pack(side="left", padx=8)

    def _sync_log_write(self, texto):
        self.sync_log.config(state="normal")
        self.sync_log.insert("end", texto + "\n")
        self.sync_log.see("end")
        self.sync_log.config(state="disabled")
        self.update()

    def _cancelar_importacion(self):
        self._cancelar_imp.set()
        self.lbl_sync_estado.config(text="Cancelando...")
        self.btn_cancelar.config(state="disabled")

    def _importar_dux(self):
        self._cancelar_imp.clear()
        self.btn_importar.config(state="disabled")
        self.btn_cancelar.config(state="normal")
        self.lbl_sync_estado.config(text="Importando...")
        self.sync_log.config(state="normal")
        self.sync_log.delete("1.0", "end")
        self.sync_log.config(state="disabled")
        self._sync_log_write("---- Importacion desde Dux ----")
        self._sync_log_write(f"Fecha: {datetime.now().strftime('%Y-%m-%d %H:%M')}\n")

        def tarea():
            try:
                df_dux = dux_importar_stock(self.dux_token,
                                            log_fn=self._sync_log_write,
                                            cancelar_flag=self._cancelar_imp)
                self.df_dux_cache = df_dux
                self.after(0, lambda: self._sync_procesar(df_dux))
            except InterruptedError:
                self.after(0, lambda: self._sync_cancelado())
            except Exception as ex:
                self.after(0, lambda: self._sync_error(str(ex)))

        threading.Thread(target=tarea, daemon=True).start()

    def _sync_cancelado(self):
        self._sync_log_write("\nImportacion cancelada por el usuario.")
        self.btn_importar.config(state="normal")
        self.btn_cancelar.config(state="disabled")
        self.lbl_sync_estado.config(text="Cancelada")

    def _sync_error(self, msg):
        self._sync_log_write(f"\nERROR: {msg}")
        self.btn_importar.config(state="normal")
        self.btn_cancelar.config(state="disabled")
        self.lbl_sync_estado.config(text="Error - ver log")

    def _sync_procesar(self, df_dux):
        try:
            self._sync_log_write(f"\nOK  {len(df_dux)} productos importados de Dux.")

            # 1. Escribir hoja stock real e incluye costo
            self._sync_log_write("\nActualizando 'Stock real y codigos de product'...")
            df_sr = df_dux[["Producto", "CODIGO",
                             "Stock Real San Jorge", "Stock Real El Trebol",
                             "Costo Dux"]].copy()
            df_sr.rename(columns={"CODIGO": "Codigo Producto"}, inplace=True)
            escribir_hoja("Stock real y codigos de product", df_sr)
            self._sync_log_write("  OK  Hoja de stock real actualizada.")

            # 2. Sincronizar catalogo
            self._sync_log_write("\nAnalizando cambios en catalogo...")
            si = leer_excel("Stock")
            si.rename(columns={"CÃ“DIGO": "CODIGO"}, inplace=True)
            si["CODIGO"] = norm_cod(si["CODIGO"])
            df_dux["CODIGO"] = norm_cod(df_dux["CODIGO"])

            nuevos, eliminados, df_actualizado = sincronizar_stock(df_dux, si)

            if not nuevos and not eliminados:
                self._sync_log_write("OK  Sin cambios en el catalogo.")
            else:
                if nuevos:
                    self._sync_log_write(f"\n+  {len(nuevos)} producto(s) NUEVOS en Dux:")
                    for c in nuevos[:30]:
                        row = df_dux[df_dux["CODIGO"].astype(str).str.strip() == c]
                        nombre = row["Producto"].iloc[0] if not row.empty else "?"
                        self._sync_log_write(f"    {c}  -  {nombre}")
                    if len(nuevos) > 30:
                        self._sync_log_write(f"    ...y {len(nuevos)-30} mas")

                if eliminados:
                    self._sync_log_write(f"\n-  {len(eliminados)} producto(s) ELIMINADOS de Dux:")
                    for c in eliminados[:30]:
                        row = si[si["CODIGO"].astype(str).str.strip() == c]
                        nombre = row["Producto"].iloc[0] if not row.empty else "?"
                        self._sync_log_write(f"    {c}  -  {nombre}")
                    if len(eliminados) > 30:
                        self._sync_log_write(f"    ...y {len(eliminados)-30} mas")

                self._sync_log_write("\nGuardando catalogo...")
                cols_orden = ["Producto", "Stock Ideal San Jorge", "Proveedor",
                              "Proveedor 2", "CODIGO", "Stock Ideal El Trebol"]
                cols_base  = [c for c in cols_orden if c in df_actualizado.columns]
                cols_extra = [c for c in df_actualizado.columns if c not in cols_base]
                escribir_hoja("Stock", df_actualizado[cols_base + cols_extra])
                self._sync_log_write("  OK  Hoja 'Stock' actualizada.")

                if nuevos:
                    self._sync_log_write(
                        f"\nATENCION: Hay {len(nuevos)} producto(s) nuevos sin datos.\n"
                        "   Anda a 'Productos sin datos' para completarlos."
                    )

            self._sync_log_write(f"\n---- Completado {datetime.now().strftime('%H:%M')} ----")
            self.lbl_sync_estado.config(
                text=f"OK  {len(df_dux)} productos  |  +{len(nuevos)} nuevos  |  -{len(eliminados)} eliminados"
            )

        except Exception as ex:
            self._sync_error(str(ex))
        finally:
            self.btn_importar.config(state="normal")
            self.btn_cancelar.config(state="disabled")

    # â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•
    # TAB 4 â€” PRODUCTOS SIN DATOS
    # â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•

    def _ui_config(self):
        p = self.tab_config

        intro = tk.Frame(p, bg="#f3e5f5", padx=16, pady=12)
        intro.pack(fill="x")
        tk.Label(intro, text="Productos sin datos - completar desde la app",
                 font=F_SUB, bg="#f3e5f5", fg="#6a1b9a").pack(anchor="w")
        tk.Label(intro,
                 text="Muestra productos con datos incompletos para la localidad elegida.\n"
                      "Los que tienen 0 en stock ideal estan bien - significan 'no aplica para este local'.\n"
                      "Edita proveedor y stock ideal en la hoja 'Stock'. La hoja de stock real la actualiza Dux.",
                 font=F_BODY, bg="#f3e5f5", fg="#4a148c").pack(anchor="w", pady=4)

        ttk.Separator(p).pack(fill="x", pady=8)

        btns = tk.Frame(p, bg=C_BG, padx=16)
        btns.pack(fill="x")
        self._btn(btns, "Cargar productos sin datos",
                  self._cargar_sin_datos, "#6a1b9a").pack(side="left")
        self.lbl_config_estado = tk.Label(btns, text="", font=F_SMALL, bg=C_BG, fg=C_SUB)
        self.lbl_config_estado.pack(side="left", padx=12)

        ttk.Separator(p).pack(fill="x", pady=8)

        self.config_canvas = tk.Canvas(p, bg=C_BG, highlightthickness=0)
        sc2 = ttk.Scrollbar(p, orient="vertical", command=self.config_canvas.yview)
        self.config_canvas.configure(yscrollcommand=sc2.set)
        sc2.pack(side="right", fill="y")
        self.config_canvas.pack(side="left", fill="both", expand=True)
        self.config_canvas.bind("<Configure>",
                                lambda e: self.config_canvas.itemconfig(self._cwin2, width=e.width))
        self.config_canvas.bind("<Enter>",
                                lambda e: self.config_canvas.bind_all("<MouseWheel>",
                                    lambda ev: self.config_canvas.yview_scroll(int(-1*(ev.delta/120)), "units")))
        self.config_canvas.bind("<Leave>",
                                lambda e: self.config_canvas.unbind_all("<MouseWheel>"))

        self.config_inner = tk.Frame(self.config_canvas, bg=C_BG)
        self._cwin2 = self.config_canvas.create_window((0, 0), window=self.config_inner, anchor="nw")
        self.config_inner.bind("<Configure>",
                               lambda e: self.config_canvas.configure(
                                   scrollregion=self.config_canvas.bbox("all")))

        ft = tk.Frame(p, bg="#e8e8e0", pady=8)
        ft.pack(fill="x", side="bottom")
        self.btn_guardar_config = self._btn(ft, "Guardar cambios en Drive",
                                            self._guardar_config, "#6a1b9a",
                                            size=11, state="disabled")
        self.btn_guardar_config.pack(side="left", padx=16)
        self.lbl_guardar_estado = tk.Label(ft, text="", font=F_SMALL, bg="#e8e8e0", fg=C_SUB)
        self.lbl_guardar_estado.pack(side="left", padx=8)

    def _cargar_sin_datos(self):
        for w in self.config_inner.winfo_children():
            w.destroy()
        self.config_vars.clear()
        self.btn_guardar_config.config(state="disabled")
        self.lbl_config_estado.config(text="Cargando...")
        self.update()

        try:
            si = leer_excel("Stock")
            si.rename(columns={"CÃ“DIGO": "CODIGO"}, inplace=True)
            si["CODIGO"] = norm_cod(si["CODIGO"])

            # â”€â”€ FIX: solo vacÃ­os, no ceros â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
            try:
                prov_df = leer_excel("proveedores datos")
                proveedores_lista = sorted(prov_df["Proveedor"].dropna().astype(str).str.strip().unique().tolist())
            except Exception:
                proveedores_lista = []

            localidad = self.loc_var.get()
            mask = mask_productos_incompletos(si, set(proveedores_lista), localidad)
            sin_datos = si[mask].copy()

        except Exception as ex:
            messagebox.showerror("Error", str(ex))
            self.lbl_config_estado.config(text="Error al cargar")
            return

        if sin_datos.empty:
            tk.Label(self.config_inner,
                     text="âœ…  No hay productos con datos incompletos.",
                     font=F_SUB, bg=C_BG, fg=C_SUB, pady=30).pack()
            self.lbl_config_estado.config(text="Sin productos pendientes")
            return

        try:
            prov_df = leer_excel("proveedores datos")
            proveedores_lista = sorted(prov_df["Proveedor"].dropna().astype(str).str.strip().unique().tolist())
        except Exception:
            proveedores_lista = []

        # â”€â”€ Encabezado â€” FIX: incluye Proveedor 2 â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
        hdr = tk.Frame(self.config_inner, bg="#d0ead0")
        hdr.pack(fill="x", padx=8, pady=(4, 0))
        for txt, w in [("CÃ³digo", 10), ("Producto", 32), ("Proveedor 1", 18),
                       ("Proveedor 2", 18), ("Ideal SJ", 8), ("Ideal ET", 8), ("Motivo", 24)]:
            tk.Label(hdr, text=txt, font=("Segoe UI", 9, "bold"),
                     bg="#d0ead0", fg=C_HEADER, width=w, anchor="w").pack(side="left", padx=2)

        for _, row in sin_datos.iterrows():
            cod     = str(row.get("CODIGO", "")).strip()
            nombre  = str(row.get("Producto", "")).strip()
            prov1   = str(row.get("Proveedor", "")).strip()
            prov2   = str(row.get("Proveedor 2", "")).strip()
            ideal_sj = str(row.get("Stock Ideal San Jorge", "")).strip()
            ideal_et = str(row.get("Stock Ideal El Trebol", "")).strip()
            motivo  = ", ".join(motivos_producto_incompleto(row, set(proveedores_lista), self.loc_var.get()))

            fila = tk.Frame(self.config_inner, bg=C_BG, pady=2)
            fila.pack(fill="x", padx=8)

            tk.Label(fila, text=cod,         font=F_MONO, bg=C_BG, width=10, anchor="w").pack(side="left", padx=2)
            tk.Label(fila, text=nombre[:30], font=F_BODY, bg=C_BG, width=32, anchor="w").pack(side="left", padx=2)

            var_p1   = tk.StringVar(value=prov1)
            var_p2   = tk.StringVar(value=prov2)
            var_sj   = tk.StringVar(value=ideal_sj)
            var_et   = tk.StringVar(value=ideal_et)

            # Proveedor 1
            ttk.Combobox(fila, textvariable=var_p1,
                         values=proveedores_lista, width=18, font=F_SMALL).pack(side="left", padx=2)
            # Proveedor 2
            ttk.Combobox(fila, textvariable=var_p2,
                         values=proveedores_lista, width=18, font=F_SMALL).pack(side="left", padx=2)

            tk.Entry(fila, textvariable=var_sj, width=7, font=F_BODY, justify="center").pack(side="left", padx=2)
            tk.Entry(fila, textvariable=var_et, width=7, font=F_BODY, justify="center").pack(side="left", padx=2)
            tk.Label(fila, text=motivo, font=F_SMALL, bg=C_BG, fg=C_WARN, width=24, anchor="w").pack(side="left", padx=2)

            ttk.Separator(self.config_inner, orient="horizontal").pack(fill="x", padx=8)

            self.config_vars[cod] = {
                "proveedor":   var_p1,
                "proveedor_2": var_p2,
                "ideal_sj":    var_sj,
                "ideal_et":    var_et,
                "nombre":      nombre,
            }

        self.lbl_config_estado.config(text=f"{len(sin_datos)} producto(s) con datos incompletos")
        self.btn_guardar_config.config(state="normal")

    def _guardar_config(self):
        if not self.config_vars:
            return
        self.btn_guardar_config.config(state="disabled")
        self.lbl_guardar_estado.config(text="Guardando...")
        self.update()

        try:
            si = leer_excel("Stock")
            si.rename(columns={"CÃ“DIGO": "CODIGO"}, inplace=True)
            si["CODIGO"] = norm_cod(si["CODIGO"])

            # Asegurar que existen columnas necesarias
            for col in ["Proveedor 2", "Stock Ideal San Jorge", "Stock Ideal El Trebol"]:
                if col not in si.columns:
                    si[col] = ""

            cambios = 0
            for cod, vars_ in self.config_vars.items():
                p1 = vars_["proveedor"].get().strip()
                p2 = vars_["proveedor_2"].get().strip()
                sj = vars_["ideal_sj"].get().strip()
                et = vars_["ideal_et"].get().strip()

                mask = si["CODIGO"].astype(str).str.strip() == cod
                if si[mask].empty:
                    continue

                if p1:
                    si.loc[mask, "Proveedor"] = p1
                if p2 is not None:
                    si.loc[mask, "Proveedor 2"] = p2
                if sj:
                    try:
                        si.loc[mask, "Stock Ideal San Jorge"] = float(sj)
                    except ValueError:
                        pass
                if et:
                    try:
                        si.loc[mask, "Stock Ideal El Trebol"] = float(et)
                    except ValueError:
                        pass
                cambios += 1

            si.rename(columns={"CODIGO": "CÃ“DIGO"}, inplace=True)
            escribir_hoja("Stock", si)

            self.lbl_guardar_estado.config(text=f"âœ…  {cambios} producto(s) actualizados en Drive")
            messagebox.showinfo("Guardado", f"âœ…  {cambios} producto(s) guardados en Drive.")
            self.btn_guardar_config.config(state="normal")

        except Exception as ex:
            self.lbl_guardar_estado.config(text=f"Error: {ex}")
            messagebox.showerror("Error al guardar", str(ex))
            self.btn_guardar_config.config(state="normal")

    # â”€â”€ Utilitarios â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

    def _ui_hist(self):
        p = self.tab_hist

        intro = tk.Frame(p, bg="#eef5ff", padx=16, pady=12)
        intro.pack(fill="x")
        tk.Label(intro, text="Base historica - ventas, clientes, productos y proveedores",
                 font=F_SUB, bg="#eef5ff", fg="#0d47a1").pack(anchor="w")
        tk.Label(
            intro,
            text="Lee los Excel exportados de Dux desde la carpeta historica y te muestra que valor real se puede construir con eso.\n"
                 "No cambia nada en Drive ni en Dux: solo analiza y resume.",
            font=F_BODY, bg="#eef5ff", fg="#123c69"
        ).pack(anchor="w", pady=4)

        barra = tk.Frame(p, bg=C_BG, padx=16, pady=10)
        barra.pack(fill="x")
        tk.Label(barra, text="Carpeta:", font=F_SUB, bg=C_BG).pack(side="left")
        self.lbl_hist_folder = tk.Label(barra, text=str(self.base_hist_folder), font=F_SMALL, bg=C_BG, fg=C_SUB)
        self.lbl_hist_folder.pack(side="left", padx=8)
        self._btn(barra, "Elegir carpeta", self._elegir_base_historica, "#6c757d").pack(side="right", padx=(8, 0))
        self._btn(barra, "Completar proveedor faltante", self._completar_proveedor_faltante_historico, "#8e44ad").pack(side="right", padx=(8, 0))
        self._btn(barra, "Sugerir stock ideal", self._sugerir_stock_ideal_historico, "#2a9d8f").pack(side="right", padx=(8, 0))
        self._btn(barra, "Leer base historica", self._cargar_base_historica, "#1565c0").pack(side="right")

        barra2 = tk.Frame(p, bg=C_BG, padx=16, pady=2)
        barra2.pack(fill="x")
        self._btn(barra2, "Top productos", self._ver_top_productos_historico, "#355c7d", size=9).pack(side="left", padx=(0, 8))
        self._btn(barra2, "Top clientes", self._ver_top_clientes_historico, "#6c5ce7", size=9).pack(side="left", padx=(0, 8))
        self._btn(barra2, "Clientes a reactivar", self._ver_clientes_reactivar_historico, "#d35400", size=9).pack(side="left", padx=(0, 8))
        self._btn(barra2, "Medios de cobro", self._ver_cobros_historico, "#546e7a", size=9).pack(side="left")

        self.lbl_hist_estado = tk.Label(p, text="", font=F_SMALL, bg=C_BG, fg=C_SUB, anchor="w")
        self.lbl_hist_estado.pack(fill="x", padx=16)

        self.hist_text = scrolledtext.ScrolledText(
            p, wrap="word", font=("Consolas", 10), bg="white", fg=C_TEXT, height=24
        )
        self.hist_text.pack(fill="both", expand=True, padx=16, pady=(8, 16))
        self.hist_text.insert(
            "1.0",
            "Aca vamos a leer la base historica exportada de Dux.\n\n"
            "Te va a mostrar:\n"
            "- que archivos encontro\n"
            "- que tan bien matchean entre si\n"
            "- si sirven para sugerir stock ideal\n"
            "- si sirven para completar proveedores faltantes\n"
            "- que analitica real se puede construir con esos datos\n"
        )
        self.hist_text.config(state="disabled")

    def _elegir_base_historica(self):
        carpeta = filedialog.askdirectory(
            title="Elegir carpeta con exportaciones historicas de Dux",
            initialdir=str(self.base_hist_folder.parent if self.base_hist_folder.parent.exists() else Path(os.path.dirname(os.path.abspath(__file__))))
        )
        if not carpeta:
            return
        self.base_hist_folder = Path(carpeta)
        self.hist_cache = None
        if hasattr(self, "lbl_hist_folder"):
            self.lbl_hist_folder.config(text=str(self.base_hist_folder))
        if hasattr(self, "lbl_hist_estado"):
            self.lbl_hist_estado.config(text="Carpeta seleccionada. Volvé a leer la base historica.")

    def _hist_norm_key(self, s):
        s = str(s).strip().lower()
        s = "".join(ch for ch in unicodedata.normalize("NFKD", s) if not unicodedata.combining(ch))
        return s

    def _hist_txt(self, v):
        s = str(v).strip()
        if s.endswith(".0"):
            s = s[:-2]
        return s

    def _hist_num(self, v):
        s = str(v).strip()
        if not s:
            return 0.0
        s = s.replace(",", ".")
        try:
            return float(s)
        except Exception:
            return 0.0

    def _hist_sheet(self, path):
        import xlrd
        return xlrd.open_workbook(str(path)).sheet_by_index(0)

    def _hist_rows(self, sh, header_row):
        headers = [str(sh.cell_value(header_row, c)).strip() for c in range(sh.ncols)]
        filas = []
        for r in range(header_row + 1, sh.nrows):
            vals = [sh.cell_value(r, c) for c in range(sh.ncols)]
            if all((str(v).strip() == "" for v in vals)):
                continue
            row = {self._hist_norm_key(headers[c]): vals[c] for c in range(sh.ncols)}
            filas.append(row)
        return filas

    def _hist_localidad_archivo(self, nombre):
        n = self._hist_norm_key(nombre).replace(" ", "")
        if "eltrebol" in n:
            return "El Trebol"
        if "sanjorge" in n:
            return "San Jorge"
        return ""

    def _leer_base_historica_cache(self):
        carpeta = self.base_hist_folder
        if not carpeta.exists():
            raise FileNotFoundError(f"No existe la carpeta: {carpeta}")

        archivos = {p.name: p for p in carpeta.glob("*.xls")}
        if not archivos:
            raise FileNotFoundError("No encontre archivos .xls en la carpeta historica.")

        prod_file = next((p for n, p in archivos.items() if n.startswith("PRODUCTOS CON DATOS")), None)
        prov_file = next((p for n, p in archivos.items() if n.startswith("ListadodeProveedores")), None)
        cli_file = next((p for n, p in archivos.items() if n.startswith("ListadodeClientes")), None)
        cobros_file = next((p for n, p in archivos.items() if n.startswith("consulta_de_cobros")), None)
        ventas_prod_files = [p for n, p in archivos.items() if n.startswith("ConsultadeVentasPorProducto")]
        ventas_cli_files = [p for n, p in archivos.items() if n.startswith("VentasPorCliente")]

        faltantes = []
        if not prod_file:
            faltantes.append("PRODUCTOS CON DATOS")
        if not prov_file:
            faltantes.append("Listado de Proveedores")
        if not cli_file:
            faltantes.append("Listado de Clientes")
        if not ventas_prod_files:
            faltantes.append("Ventas por producto")
        if not ventas_cli_files:
            faltantes.append("Ventas por cliente")
        if not cobros_file:
            faltantes.append("Consulta de cobros")
        if faltantes:
            raise RuntimeError("Faltan archivos clave: " + ", ".join(faltantes))

        products = self._hist_rows(self._hist_sheet(prod_file), 0)
        providers = self._hist_rows(self._hist_sheet(prov_file), 2)
        clients = self._hist_rows(self._hist_sheet(cli_file), 2)
        cobros = self._hist_rows(self._hist_sheet(cobros_file), 2)

        prod_codes = {self._hist_txt(r.get("codigo", "")) for r in products if self._hist_txt(r.get("codigo", ""))}
        provider_names = {self._hist_txt(r.get("proveedor", "")) for r in providers if self._hist_txt(r.get("proveedor", ""))}
        provider_norm_map = {
            normalizar_proveedor(self._hist_txt(r.get("proveedor", ""))): self._hist_txt(r.get("proveedor", ""))
            for r in providers if self._hist_txt(r.get("proveedor", ""))
        }
        client_names = {self._hist_txt(r.get("cliente", "")) for r in clients if self._hist_txt(r.get("cliente", ""))}
        providers_in_products = [self._hist_txt(r.get("proveedor", "")) for r in products if self._hist_txt(r.get("proveedor", ""))]
        producto_proveedor_por_codigo = {
            self._hist_txt(r.get("codigo", "")): self._hist_txt(r.get("proveedor", ""))
            for r in products
            if self._hist_txt(r.get("codigo", "")) and self._hist_txt(r.get("proveedor", ""))
        }

        union_sales = set()
        ventas_prod_resumen = []
        ventas_por_local = {"San Jorge": {}, "El Trebol": {}}
        for path in ventas_prod_files:
            rows = self._hist_rows(self._hist_sheet(path), 2)
            sales_codes = {self._hist_txt(r.get("codigo", "")) for r in rows if self._hist_txt(r.get("codigo", ""))}
            union_sales |= sales_codes
            matched = len(sales_codes & prod_codes)
            top = sorted(rows, key=lambda r: self._hist_num(r.get("monto vendido", 0)), reverse=True)[:5]
            ventas_prod_resumen.append((path.name, rows, sales_codes, matched, top))

            loc = self._hist_localidad_archivo(path.name)
            if loc:
                mapa_loc = ventas_por_local.setdefault(loc, {})
                for r in rows:
                    cod = self._hist_txt(r.get("codigo", ""))
                    if not cod:
                        continue
                    ent = mapa_loc.setdefault(cod, {"producto": "", "cantidad": 0.0, "monto": 0.0})
                    ent["producto"] = self._hist_txt(r.get("producto", "")) or ent["producto"]
                    ent["cantidad"] += self._hist_num(r.get("cantidad total vendida", 0))
                    ent["monto"] += self._hist_num(r.get("monto vendido", 0))

        ventas_cli_resumen = []
        for path in ventas_cli_files:
            rows = self._hist_rows(self._hist_sheet(path), 2)
            sale_clients = {self._hist_txt(r.get("cliente", "")) for r in rows if self._hist_txt(r.get("cliente", ""))}
            matched = len(sale_clients & client_names)
            top = sorted(rows, key=lambda r: self._hist_num(r.get("monto total", 0)), reverse=True)[:5]
            ventas_cli_resumen.append((path.name, rows, sale_clients, matched, top))

        provider_match = sum(1 for p in providers_in_products if p in provider_names)
        cobros_tipo = Counter(self._hist_txt(r.get("tipo de valor", "")) for r in cobros if self._hist_txt(r.get("tipo de valor", "")))
        cobros_cuenta = Counter(self._hist_txt(r.get("cuenta", "")) for r in cobros if self._hist_txt(r.get("cuenta", "")))

        lineas = []
        lineas.append("BASE HISTORICA DUX - RESUMEN")
        lineas.append("=" * 72)
        lineas.append("")
        lineas.append("Archivos encontrados:")
        for nombre in sorted(archivos):
            lineas.append(f"- {nombre}")
        lineas.append("")
        lineas.append("Cobertura maestra:")
        lineas.append(f"- Productos en maestro: {len(products)}")
        lineas.append(f"- Productos con proveedor cargado: {sum(1 for p in products if self._hist_txt(p.get('proveedor', '')))}")
        lineas.append(f"- Proveedores en maestro: {len(providers)}")
        lineas.append(f"- Clientes en maestro: {len(clients)}")
        lineas.append(f"- Match exacto proveedor producto vs maestro: {provider_match} de {len(providers_in_products)} ({round(provider_match*100/len(providers_in_products),2) if providers_in_products else 0}%)")
        lineas.append("")
        lineas.append("Ventas por producto:")
        for nombre, rows, sales_codes, matched, top in ventas_prod_resumen:
            lineas.append(f"- {nombre}: {len(rows)} filas, {len(sales_codes)} codigos unicos, {matched} matchean con el maestro ({round(matched*100/len(sales_codes),2) if sales_codes else 0}%)")
            for r in top[:3]:
                lineas.append(f"    * {self._hist_txt(r.get('producto',''))[:55]} | monto={round(self._hist_num(r.get('monto vendido',0)),2)} | cant={round(self._hist_num(r.get('cantidad total vendida',0)),2)}")
        lineas.append("")
        lineas.append("Ventas por cliente:")
        for nombre, rows, sale_clients, matched, top in ventas_cli_resumen:
            lineas.append(f"- {nombre}: {len(rows)} filas, {len(sale_clients)} clientes unicos, {matched} matchean con el maestro ({round(matched*100/len(sale_clients),2) if sale_clients else 0}%)")
            for r in top[:3]:
                lineas.append(f"    * {self._hist_txt(r.get('cliente',''))[:40]} | monto={round(self._hist_num(r.get('monto total',0)),2)} | compras={round(self._hist_num(r.get('ctd de ventas',0)),2)}")
        lineas.append("")
        lineas.append("Cobros:")
        lineas.append(f"- Filas de cobros: {len(cobros)}")
        lineas.append("- Tipos de valor mas usados:")
        for k, v in cobros_tipo.most_common(5):
            lineas.append(f"    * {k}: {v}")
        lineas.append("- Cuentas mas usadas:")
        for k, v in cobros_cuenta.most_common(5):
            lineas.append(f"    * {k}: {v}")
        lineas.append("")
        lineas.append("Que ya se puede construir con esto:")
        lineas.append("- Sugerencia de stock ideal para productos sin ideal y para revision de ideales sospechosos.")
        lineas.append("- Priorizacion real de pedido extraordinario por rotacion y monto vendido.")
        lineas.append("- Completar proveedor faltante en el Sheet usando PRODUCTOS CON DATOS, solo donde hoy este vacio.")
        lineas.append("- Pareto de productos por facturacion, cantidad vendida y ganancia.")
        lineas.append("- Pareto de clientes por monto y frecuencia.")
        lineas.append("- Clientes a reactivar usando fecha ultima compra.")
        lineas.append("")
        lineas.append("Limites de esta base:")
        lineas.append(f"- Codigos vendidos unicos entre ambas sucursales: {len(union_sales)}")
        lineas.append(f"- De esos, matchean con maestro actual: {len(union_sales & prod_codes)} ({round(len(union_sales & prod_codes)*100/len(union_sales),2) if union_sales else 0}%)")
        lineas.append("- Las ventas por producto vienen agregadas del ultimo anio: sirven para una primera sugerencia fuerte, pero no para estacionalidad fina.")
        lineas.append("- Para completar proveedores conviene sugerir o llenar vacios, no pisar lo ya definido a mano.")
        lineas.append("")
        lineas.append("Recomendacion practica:")
        lineas.append("1. Primero: importador manual de estos Excel dentro de la app.")
        lineas.append("2. Segundo: sugerencia de stock ideal para faltantes y productos criticos.")
        lineas.append("3. Tercero: autocompletar proveedor solo en huecos.")
        lineas.append("4. Despues: Pareto y prioridades reales del extraordinario.")

        return {
            "archivos": archivos,
            "lineas": lineas,
            "products": products,
            "providers": providers,
            "clients": clients,
            "cobros": cobros,
            "prod_codes": prod_codes,
            "provider_names": provider_names,
            "provider_norm_map": provider_norm_map,
            "client_names": client_names,
            "producto_proveedor_por_codigo": producto_proveedor_por_codigo,
            "ventas_prod_resumen": ventas_prod_resumen,
            "ventas_cli_resumen": ventas_cli_resumen,
            "ventas_por_local": ventas_por_local,
        }

    def _hist_cache_activa(self):
        if self.hist_cache is None:
            self.hist_cache = self._leer_base_historica_cache()
        return self.hist_cache

    def _hist_set_text(self, lineas, estado=""):
        self.hist_text.config(state="normal")
        self.hist_text.delete("1.0", "end")
        self.hist_text.insert("1.0", "\n".join(lineas))
        self.hist_text.config(state="disabled")
        if estado:
            self.lbl_hist_estado.config(text=estado)

    def _hist_fecha(self, valor):
        txt = self._hist_txt(valor)
        if not txt:
            return None
        for fmt in ("%d/%m/%Y", "%d/%m/%y", "%Y-%m-%d", "%d-%m-%Y"):
            try:
                return datetime.strptime(txt, fmt)
            except Exception:
                continue
        return None

    def _hist_agrupar_productos(self, cache):
        agg = {}
        for nombre, rows, _, _, _ in cache["ventas_prod_resumen"]:
            loc = self._hist_localidad_archivo(nombre) or "General"
            for r in rows:
                cod = self._hist_txt(r.get("codigo", ""))
                if not cod:
                    continue
                item = agg.setdefault(cod, {
                    "codigo": cod,
                    "producto": "",
                    "monto": 0.0,
                    "cantidad": 0.0,
                    "ganancia": 0.0,
                    "localidades": set(),
                })
                item["producto"] = self._hist_txt(r.get("producto", "")) or item["producto"]
                item["monto"] += self._hist_num(r.get("monto vendido", 0))
                item["cantidad"] += self._hist_num(r.get("cantidad total vendida", 0))
                item["ganancia"] += self._hist_num(r.get("ganancia", 0))
                item["localidades"].add(loc)
        return list(agg.values())

    def _hist_agrupar_clientes(self, cache):
        agg = {}
        for nombre, rows, _, _, _ in cache["ventas_cli_resumen"]:
            loc = self._hist_localidad_archivo(nombre) or "General"
            for r in rows:
                cliente = self._hist_txt(r.get("cliente", ""))
                if not cliente:
                    continue
                item = agg.setdefault(cliente, {
                    "cliente": cliente,
                    "monto": 0.0,
                    "compras": 0.0,
                    "ultima": None,
                    "localidades": set(),
                })
                item["monto"] += self._hist_num(r.get("monto total", 0))
                item["compras"] += self._hist_num(r.get("ctd de ventas", 0))
                fecha = self._hist_fecha(r.get("fecha ultima compra", ""))
                if fecha and (item["ultima"] is None or fecha > item["ultima"]):
                    item["ultima"] = fecha
                item["localidades"].add(loc)
        return list(agg.values())

    def _ver_top_productos_historico(self):
        try:
            cache = self._hist_cache_activa()
            productos = self._hist_agrupar_productos(cache)
            if not productos:
                messagebox.showinfo("Base historica", "No hay ventas por producto cargadas.")
                return
            top_monto = sorted(productos, key=lambda x: x["monto"], reverse=True)[:15]
            top_gan = sorted(productos, key=lambda x: x["ganancia"], reverse=True)[:15]
            top_cant = sorted(productos, key=lambda x: x["cantidad"], reverse=True)[:15]
            lineas = ["BASE HISTORICA - TOP PRODUCTOS", "=" * 72, ""]
            lineas.append("Top por monto vendido:")
            for i, item in enumerate(top_monto, 1):
                locs = ", ".join(sorted(item["localidades"]))
                lineas.append(f"{i:>2}. {item['producto'][:58]} | monto=${item['monto']:,.2f} | cod={item['codigo']} | {locs}")
            lineas.append("")
            lineas.append("Top por ganancia:")
            for i, item in enumerate(top_gan, 1):
                locs = ", ".join(sorted(item["localidades"]))
                lineas.append(f"{i:>2}. {item['producto'][:58]} | ganancia=${item['ganancia']:,.2f} | cod={item['codigo']} | {locs}")
            lineas.append("")
            lineas.append("Top por cantidad vendida:")
            for i, item in enumerate(top_cant, 1):
                locs = ", ".join(sorted(item["localidades"]))
                lineas.append(f"{i:>2}. {item['producto'][:58]} | cantidad={item['cantidad']:,.2f} | cod={item['codigo']} | {locs}")
            self._hist_set_text(lineas, f"Analisis historico: top productos ({len(productos)} codigos agregados)")
        except Exception as ex:
            messagebox.showerror("Base historica", str(ex))

    def _ver_top_clientes_historico(self):
        try:
            cache = self._hist_cache_activa()
            clientes = self._hist_agrupar_clientes(cache)
            if not clientes:
                messagebox.showinfo("Base historica", "No hay ventas por cliente cargadas.")
                return
            top_monto = sorted(clientes, key=lambda x: x["monto"], reverse=True)[:20]
            top_freq = sorted(clientes, key=lambda x: x["compras"], reverse=True)[:20]
            lineas = ["BASE HISTORICA - TOP CLIENTES", "=" * 72, ""]
            lineas.append("Top por monto total:")
            for i, item in enumerate(top_monto, 1):
                ult = item["ultima"].strftime("%d/%m/%Y") if item["ultima"] else "-"
                locs = ", ".join(sorted(item["localidades"]))
                lineas.append(f"{i:>2}. {item['cliente'][:42]} | monto=${item['monto']:,.2f} | compras={item['compras']:,.0f} | ult={ult} | {locs}")
            lineas.append("")
            lineas.append("Top por frecuencia de compra:")
            for i, item in enumerate(top_freq, 1):
                ult = item["ultima"].strftime("%d/%m/%Y") if item["ultima"] else "-"
                locs = ", ".join(sorted(item["localidades"]))
                lineas.append(f"{i:>2}. {item['cliente'][:42]} | compras={item['compras']:,.0f} | monto=${item['monto']:,.2f} | ult={ult} | {locs}")
            self._hist_set_text(lineas, f"Analisis historico: top clientes ({len(clientes)} clientes agregados)")
        except Exception as ex:
            messagebox.showerror("Base historica", str(ex))

    def _ver_clientes_reactivar_historico(self):
        try:
            cache = self._hist_cache_activa()
            clientes = [
                c for c in self._hist_agrupar_clientes(cache)
                if c["ultima"] is not None and "CONSUMIDOR FINAL" not in c["cliente"].upper()
            ]
            if not clientes:
                messagebox.showinfo("Base historica", "No hay clientes con fecha de ultima compra.")
                return
            hoy = datetime.now()
            candidatos = []
            for item in clientes:
                dias = (hoy - item["ultima"]).days
                if dias < 45:
                    continue
                score = item["monto"] * max(dias, 1)
                candidatos.append((dias, score, item))
            if not candidatos:
                messagebox.showinfo("Base historica", "No encontre clientes claros para reactivar con este criterio.")
                return
            candidatos.sort(key=lambda x: (x[1], x[0]), reverse=True)
            lineas = ["BASE HISTORICA - CLIENTES A REACTIVAR", "=" * 72, ""]
            lineas.append("Criterio actual: clientes no 'Consumidor Final', con 45+ dias sin comprar, priorizados por monto e inactividad.")
            lineas.append("")
            for i, (dias, _, item) in enumerate(candidatos[:30], 1):
                locs = ", ".join(sorted(item["localidades"]))
                lineas.append(f"{i:>2}. {item['cliente'][:42]} | dias sin comprar={dias} | monto=${item['monto']:,.2f} | compras={item['compras']:,.0f} | {locs}")
            self._hist_set_text(lineas, f"Analisis historico: clientes a reactivar ({len(candidatos)} candidatos)")
        except Exception as ex:
            messagebox.showerror("Base historica", str(ex))

    def _ver_cobros_historico(self):
        try:
            cache = self._hist_cache_activa()
            cobros = cache.get("cobros", [])
            if not cobros:
                messagebox.showinfo("Base historica", "No hay datos de cobros cargados.")
                return
            tipo_cnt = Counter()
            tipo_monto = Counter()
            cuenta_cnt = Counter()
            cuenta_monto = Counter()
            for row in cobros:
                tipo = self._hist_txt(row.get("tipo de valor", ""))
                cuenta = self._hist_txt(row.get("cuenta", ""))
                monto = self._hist_num(row.get("monto", 0))
                if tipo:
                    tipo_cnt[tipo] += 1
                    tipo_monto[tipo] += monto
                if cuenta:
                    cuenta_cnt[cuenta] += 1
                    cuenta_monto[cuenta] += monto
            lineas = ["BASE HISTORICA - COBROS", "=" * 72, ""]
            lineas.append("Tipos de valor mas usados:")
            for k, v in tipo_cnt.most_common(12):
                lineas.append(f"- {k}: {v} cobro(s) | monto=${tipo_monto[k]:,.2f}")
            lineas.append("")
            lineas.append("Cuentas mas usadas:")
            for k, v in cuenta_cnt.most_common(12):
                lineas.append(f"- {k}: {v} cobro(s) | monto=${cuenta_monto[k]:,.2f}")
            self._hist_set_text(lineas, f"Analisis historico: cobros ({len(cobros)} filas)")
        except Exception as ex:
            messagebox.showerror("Base historica", str(ex))

    def _sugerir_stock_ideal_historico(self):
        try:
            cache = self._hist_cache_activa()
            si = leer_excel("Stock", dtype={"CODIGO": str, "CÓDIGO": str})
            if si.empty:
                messagebox.showinfo("Base historica", "La hoja Stock esta vacia.")
                return

            si = si.copy()
            si.rename(columns={"CÓDIGO": "CODIGO", "CÃ“DIGO": "CODIGO"}, inplace=True)
            if "CODIGO" not in si.columns:
                raise KeyError("La hoja Stock no tiene columna CODIGO.")
            if "Producto" not in si.columns:
                raise KeyError("La hoja Stock no tiene columna Producto.")

            si["CODIGO_NORM"] = norm_cod(si["CODIGO"].fillna(""))

            sugerencias = []
            for loc, col in [("San Jorge", "Stock Ideal San Jorge"), ("El Trebol", "Stock Ideal El Trebol")]:
                ventas_loc = cache["ventas_por_local"].get(loc, {})
                if col not in si.columns:
                    si[col] = ""
                for _, row in si.iterrows():
                    cod = str(row.get("CODIGO_NORM", "")).strip()
                    if not cod or cod not in ventas_loc:
                        continue
                    actual = row.get(col, "")
                    actual_txt = str(actual).strip()
                    if pd.notna(actual) and actual_txt not in ("", "nan", "None"):
                        continue

                    venta_anual = float(ventas_loc[cod]["cantidad"])
                    if venta_anual <= 0:
                        continue
                    promedio_sem = venta_anual / 52.0
                    sugerido = max(1, int(math.ceil(promedio_sem * 2.0)))

                    sugerencias.append({
                        "codigo": cod,
                        "producto": str(row.get("Producto", "")).strip(),
                        "localidad": loc,
                        "columna": col,
                        "actual": actual_txt,
                        "venta_anual": venta_anual,
                        "promedio_sem": promedio_sem,
                        "sugerido": sugerido,
                    })

            if not sugerencias:
                messagebox.showinfo(
                    "Base historica",
                    "No encontre productos con stock ideal vacio o invalido para sugerir."
                )
                return

            sugerencias.sort(key=lambda x: (x["localidad"], -x["venta_anual"], x["producto"]))
            self.hist_ideal_vars = {}

            if self.hist_suggest_window and self.hist_suggest_window.winfo_exists():
                self.hist_suggest_window.destroy()

            win = tk.Toplevel(self)
            win.title("Sugerencias de stock ideal - v4.17")
            win.geometry("1120x700")
            win.configure(bg=C_BG)
            self.hist_suggest_window = win

            top = tk.Frame(win, bg="#eefaf7", padx=14, pady=10)
            top.pack(fill="x")
            tk.Label(
                top,
                text="Sugerencias de stock ideal desde ventas historicas",
                font=F_SUB, bg="#eefaf7", fg="#00695c"
            ).pack(anchor="w")
            tk.Label(
                top,
                text="Toma ventas del ultimo anio y propone solo donde hoy falta el ideal. No toca ceros ni sobreescribe ideales ya definidos.",
                font=F_BODY, bg="#eefaf7", fg="#2f4f4f"
            ).pack(anchor="w", pady=4)

            barra = tk.Frame(win, bg=C_BG, padx=14, pady=8)
            barra.pack(fill="x")
            tk.Label(barra, text=f"{len(sugerencias)} sugerencia(s) listas para revisar", font=F_SMALL, bg=C_BG, fg=C_SUB).pack(side="left")
            self._btn(barra, "Marcar todos", self._hist_marcar_todos_ideales, "#2e7d32").pack(side="right", padx=(8, 0))
            self._btn(barra, "Desmarcar todos", self._hist_desmarcar_todos_ideales, "#c0392b").pack(side="right")

            canvas = tk.Canvas(win, bg=C_BG, highlightthickness=0)
            sc = ttk.Scrollbar(win, orient="vertical", command=canvas.yview)
            canvas.configure(yscrollcommand=sc.set)
            sc.pack(side="right", fill="y")
            canvas.pack(fill="both", expand=True, padx=14)
            inner = tk.Frame(canvas, bg=C_BG)
            canvas.create_window((0, 0), window=inner, anchor="nw")
            inner.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))

            hdr = tk.Frame(inner, bg="#d0ead0")
            hdr.pack(fill="x", pady=(0, 6))
            for txt, wd in [("OK", 4), ("Localidad", 10), ("Codigo", 12), ("Producto", 38), ("Venta anual", 12), ("Prom. sem", 10), ("Sugerido", 10)]:
                tk.Label(hdr, text=txt, width=wd, font=("Segoe UI", 9, "bold"), bg="#d0ead0", anchor="w").pack(side="left", padx=2, pady=4)

            for item in sugerencias:
                fila = tk.Frame(inner, bg="white", pady=1)
                fila.pack(fill="x", pady=1)

                var_ok = tk.BooleanVar(value=True)
                var_sug = tk.StringVar(value=str(item["sugerido"]))
                self.hist_ideal_vars[(item["codigo"], item["columna"])] = {"ok": var_ok, "valor": var_sug, "item": item}

                tk.Checkbutton(fila, variable=var_ok, bg="white").pack(side="left", padx=(4, 8))
                tk.Label(fila, text=item["localidad"], width=10, bg="white", anchor="w").pack(side="left", padx=2)
                tk.Label(fila, text=item["codigo"], width=12, bg="white", anchor="w").pack(side="left", padx=2)
                tk.Label(fila, text=item["producto"][:38], width=38, bg="white", anchor="w").pack(side="left", padx=2)
                tk.Label(fila, text=f"{item['venta_anual']:.2f}", width=12, bg="white", anchor="w").pack(side="left", padx=2)
                tk.Label(fila, text=f"{item['promedio_sem']:.2f}", width=10, bg="white", anchor="w").pack(side="left", padx=2)
                tk.Entry(fila, textvariable=var_sug, width=10).pack(side="left", padx=2)

            foot = tk.Frame(win, bg=C_BG, padx=14, pady=10)
            foot.pack(fill="x")
            self._btn(foot, "Guardar sugerencias en Stock", self._guardar_sugerencias_stock_ideal, "#2a9d8f").pack(side="right")

        except Exception as ex:
            messagebox.showerror("Base historica", str(ex))

    def _hist_marcar_todos_ideales(self):
        for data in self.hist_ideal_vars.values():
            data["ok"].set(True)

    def _hist_desmarcar_todos_ideales(self):
        for data in self.hist_ideal_vars.values():
            data["ok"].set(False)

    def _guardar_sugerencias_stock_ideal(self):
        try:
            if not self.hist_ideal_vars:
                messagebox.showinfo("Base historica", "No hay sugerencias cargadas.")
                return

            si = leer_excel("Stock", dtype={"CODIGO": str, "CÓDIGO": str})
            if si.empty:
                raise RuntimeError("La hoja Stock esta vacia.")

            si = si.copy()
            si.rename(columns={"CÓDIGO": "CODIGO", "CÃ“DIGO": "CODIGO"}, inplace=True)
            if "CODIGO" not in si.columns:
                raise KeyError("La hoja Stock no tiene columna CODIGO.")
            si["CODIGO_NORM"] = norm_cod(si["CODIGO"].fillna(""))

            cambios = 0
            for data in self.hist_ideal_vars.values():
                if not data["ok"].get():
                    continue
                item = data["item"]
                valor_txt = str(data["valor"].get()).strip()
                if not valor_txt:
                    continue
                valor = float(valor_txt.replace(",", "."))
                mask = si["CODIGO_NORM"] == item["codigo"]
                if not mask.any():
                    continue
                si.loc[mask, item["columna"]] = valor
                cambios += int(mask.sum())

            if cambios == 0:
                messagebox.showinfo("Base historica", "No habia cambios seleccionados para guardar.")
                return

            si.drop(columns=["CODIGO_NORM"], inplace=True, errors="ignore")
            escribir_hoja("Stock", si)
            messagebox.showinfo("Base historica", f"Se guardaron {cambios} actualizacion(es) de stock ideal en la hoja Stock.")
            if self.hist_suggest_window and self.hist_suggest_window.winfo_exists():
                self.hist_suggest_window.destroy()
        except Exception as ex:
            messagebox.showerror("Base historica", f"No se pudieron guardar las sugerencias.\n\n{ex}")

    def _completar_proveedor_faltante_historico(self):
        try:
            cache = self._hist_cache_activa()
            si = leer_excel("Stock", dtype={"CODIGO": str, "CÓDIGO": str})
            prov_df = leer_excel("proveedores datos")

            if si.empty:
                raise RuntimeError("La hoja Stock esta vacia.")
            if prov_df.empty:
                raise RuntimeError("La hoja proveedores datos esta vacia.")

            si = si.copy()
            si.rename(columns={"CÓDIGO": "CODIGO", "CÃ“DIGO": "CODIGO"}, inplace=True)
            if "CODIGO" not in si.columns:
                raise KeyError("La hoja Stock no tiene columna CODIGO.")
            if "Proveedor" not in si.columns:
                si["Proveedor"] = ""
            if "Producto" not in si.columns:
                si["Producto"] = ""

            si["CODIGO_NORM"] = norm_cod(si["CODIGO"].fillna(""))
            proveedores_sheet = (
                prov_df["Proveedor"].dropna().astype(str).str.strip().tolist()
                if "Proveedor" in prov_df.columns else []
            )
            proveedores_por_norm = {
                normalizar_proveedor(p): p
                for p in proveedores_sheet if str(p).strip()
            }

            sugerencias = []
            for _, row in si.iterrows():
                actual = str(row.get("Proveedor", "")).strip()
                if actual not in ("", "nan", "None"):
                    continue
                cod = str(row.get("CODIGO_NORM", "")).strip()
                if not cod:
                    continue
                prov_hist = cache["producto_proveedor_por_codigo"].get(cod, "")
                if not prov_hist:
                    continue
                prov_final = proveedores_por_norm.get(normalizar_proveedor(prov_hist), prov_hist)
                if not str(prov_final).strip():
                    continue
                sugerencias.append({
                    "codigo": cod,
                    "producto": str(row.get("Producto", "")).strip(),
                    "proveedor": str(prov_final).strip(),
                })

            if not sugerencias:
                messagebox.showinfo("Base historica", "No encontre huecos de proveedor para completar con esta base.")
                return

            sugerencias.sort(key=lambda x: (x["proveedor"], x["producto"]))
            self.hist_provider_vars = {}

            if self.hist_provider_window and self.hist_provider_window.winfo_exists():
                self.hist_provider_window.destroy()

            win = tk.Toplevel(self)
            win.title("Completar proveedor faltante - v4.17")
            win.geometry("980x680")
            win.configure(bg=C_BG)
            self.hist_provider_window = win

            top = tk.Frame(win, bg="#f7edff", padx=14, pady=10)
            top.pack(fill="x")
            tk.Label(
                top,
                text="Completar proveedor faltante usando PRODUCTOS CON DATOS",
                font=F_SUB, bg="#f7edff", fg="#6a1b9a"
            ).pack(anchor="w")
            tk.Label(
                top,
                text="Solo propone productos donde hoy Proveedor esta vacio. No toca Proveedor 2 ni pisa nada que ya este definido.",
                font=F_BODY, bg="#f7edff", fg="#5e548e"
            ).pack(anchor="w", pady=4)

            barra = tk.Frame(win, bg=C_BG, padx=14, pady=8)
            barra.pack(fill="x")
            tk.Label(barra, text=f"{len(sugerencias)} producto(s) con proveedor faltante para completar", font=F_SMALL, bg=C_BG, fg=C_SUB).pack(side="left")
            self._btn(barra, "Marcar todos", self._hist_marcar_todos_proveedores, "#2e7d32").pack(side="right", padx=(8, 0))
            self._btn(barra, "Desmarcar todos", self._hist_desmarcar_todos_proveedores, "#c0392b").pack(side="right")

            canvas = tk.Canvas(win, bg=C_BG, highlightthickness=0)
            sc = ttk.Scrollbar(win, orient="vertical", command=canvas.yview)
            canvas.configure(yscrollcommand=sc.set)
            sc.pack(side="right", fill="y")
            canvas.pack(fill="both", expand=True, padx=14)
            inner = tk.Frame(canvas, bg=C_BG)
            canvas.create_window((0, 0), window=inner, anchor="nw")
            inner.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))

            hdr = tk.Frame(inner, bg="#eadcf8")
            hdr.pack(fill="x", pady=(0, 6))
            for txt, wd in [("OK", 4), ("Codigo", 12), ("Producto", 42), ("Proveedor sugerido", 28)]:
                tk.Label(hdr, text=txt, width=wd, font=("Segoe UI", 9, "bold"), bg="#eadcf8", anchor="w").pack(side="left", padx=2, pady=4)

            for item in sugerencias:
                fila = tk.Frame(inner, bg="white", pady=1)
                fila.pack(fill="x", pady=1)
                var_ok = tk.BooleanVar(value=True)
                self.hist_provider_vars[item["codigo"]] = {"ok": var_ok, "item": item}

                tk.Checkbutton(fila, variable=var_ok, bg="white").pack(side="left", padx=(4, 8))
                tk.Label(fila, text=item["codigo"], width=12, bg="white", anchor="w").pack(side="left", padx=2)
                tk.Label(fila, text=item["producto"][:42], width=42, bg="white", anchor="w").pack(side="left", padx=2)
                tk.Label(fila, text=item["proveedor"], width=28, bg="white", anchor="w").pack(side="left", padx=2)

            foot = tk.Frame(win, bg=C_BG, padx=14, pady=10)
            foot.pack(fill="x")
            self._btn(foot, "Guardar proveedores en Stock", self._guardar_proveedores_historicos, "#8e44ad").pack(side="right")

        except Exception as ex:
            messagebox.showerror("Base historica", str(ex))

    def _hist_marcar_todos_proveedores(self):
        for data in self.hist_provider_vars.values():
            data["ok"].set(True)

    def _hist_desmarcar_todos_proveedores(self):
        for data in self.hist_provider_vars.values():
            data["ok"].set(False)

    def _guardar_proveedores_historicos(self):
        try:
            if not self.hist_provider_vars:
                messagebox.showinfo("Base historica", "No hay proveedores sugeridos cargados.")
                return

            si = leer_excel("Stock", dtype={"CODIGO": str, "CÓDIGO": str})
            if si.empty:
                raise RuntimeError("La hoja Stock esta vacia.")

            si = si.copy()
            si.rename(columns={"CÓDIGO": "CODIGO", "CÃ“DIGO": "CODIGO"}, inplace=True)
            if "CODIGO" not in si.columns:
                raise KeyError("La hoja Stock no tiene columna CODIGO.")
            if "Proveedor" not in si.columns:
                si["Proveedor"] = ""
            si["CODIGO_NORM"] = norm_cod(si["CODIGO"].fillna(""))

            cambios = 0
            for data in self.hist_provider_vars.values():
                if not data["ok"].get():
                    continue
                item = data["item"]
                mask = (si["CODIGO_NORM"] == item["codigo"]) & (si["Proveedor"].fillna("").astype(str).str.strip() == "")
                if not mask.any():
                    continue
                si.loc[mask, "Proveedor"] = item["proveedor"]
                cambios += int(mask.sum())

            if cambios == 0:
                messagebox.showinfo("Base historica", "No habia huecos seleccionados para completar.")
                return

            si.drop(columns=["CODIGO_NORM"], inplace=True, errors="ignore")
            escribir_hoja("Stock", si)
            messagebox.showinfo("Base historica", f"Se completaron {cambios} proveedor(es) faltantes en la hoja Stock.")
            if self.hist_provider_window and self.hist_provider_window.winfo_exists():
                self.hist_provider_window.destroy()
        except Exception as ex:
            messagebox.showerror("Base historica", f"No se pudieron guardar los proveedores.\n\n{ex}")

    def _cargar_base_historica(self):
        self.lbl_hist_estado.config(text="Leyendo base historica...")
        self.update()

        try:
            cache = self._leer_base_historica_cache()
            self.hist_cache = cache

            self.hist_text.config(state="normal")
            self.hist_text.delete("1.0", "end")
            self.hist_text.insert("1.0", "\n".join(cache["lineas"]))
            self.hist_text.config(state="disabled")
            self.lbl_hist_estado.config(text=f"Base historica leida: {len(cache['archivos'])} archivo(s) .xls")

        except Exception as ex:
            self.lbl_hist_estado.config(text=f"Error: {ex}")
            messagebox.showerror("Base historica", str(ex))

    def _btn(self, parent, text, cmd, bg, fg="white", size=10, state="normal"):
        b = tk.Button(parent, text=text, command=cmd,
                      font=("Segoe UI", size, "bold"),
                      bg=bg, fg=fg, relief="flat",
                      cursor="hand2", padx=10, pady=4,
                      state=state)
        b.bind("<Enter>", lambda e, b=b, orig=bg: b.config(bg=self._darken(orig)) if b["state"] != "disabled" else None)
        b.bind("<Leave>", lambda e, b=b, orig=bg: b.config(bg=orig))
        return b

    def _darken(self, hex_color):
        try:
            h = hex_color.lstrip("#")
            r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
            return f"#{max(0,r-25):02x}{max(0,g-25):02x}{max(0,b-25):02x}"
        except Exception:
            return hex_color


# â”€â”€ Entry point â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
if __name__ == "__main__":
    App().mainloop()



