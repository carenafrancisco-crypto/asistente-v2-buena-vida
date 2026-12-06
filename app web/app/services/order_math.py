"""Matematica de pedidos portada fiel desde la desktop app_buena_vida_v4_17.py.

NO cambiar la logica sin diffear contra la local. Los productos fraccionados
(x100g) dependen de esto: cualquier desvio aca hace que el Excel exportado
difiera del que genera la desktop.
"""
import re
import unicodedata

import pandas as pd


# Dicen "x100g" pero son paquetes: se piden por unidad, no por kilo (Francisco, 2026-12-06).
PAQUETES_X100G = ("LENNYS CRACKERS", "ALMADRE CRACKERS", "RISKY DIT GALLETAS",
                  "SHIVA CRACKERS", "MADOVIC GALLETAS", "KONY STEVIA")


def es_frac(nombre) -> bool:
    if any(p in str(nombre).upper() for p in PAQUETES_X100G):
        return False
    return bool(re.search(r"x\s*100\s*g", str(nombre), re.IGNORECASE))


def sem_actual(dia: int) -> int:
    """Semana del mes como la compu (app_buena_vida_v4_17.sem_actual)."""
    return min((dia - 1) // 7 + 1, 4)


def limpiar(nombre) -> str:
    return re.sub(r"x\s*100\s*g", "", str(nombre), flags=re.IGNORECASE).strip()


def parse_semanas(s) -> list[int]:
    if pd.isna(s) or str(s).strip() in ("0", ""):
        return []
    return [int(x.strip()) for x in str(s).split(",") if x.strip().isdigit()]


def normalizar_proveedor(nombre) -> str:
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


def unificar_proveedores(df: pd.DataFrame, prov: pd.DataFrame, col_prov: str = "Proveedor") -> pd.DataFrame:
    """Mismo proveedor escrito distinto (mayusculas, espacios, S.A.) -> el nombre de
    'proveedores datos'. Si no, cada variante armaba un Excel aparte con el mismo
    nombre de archivo y uno pisaba al otro (2026-12-05). Igual que la desktop."""
    canon: dict[str, str] = {}
    for p in prov[col_prov].dropna().astype(str):
        if p.strip():
            canon.setdefault(normalizar_proveedor(p), p.strip())
    for col in ("Proveedor", "Proveedor 2"):
        if col in df.columns:
            df[col] = df[col].map(lambda p: canon.get(normalizar_proveedor(p), p) if str(p).strip() else p)
    return df


def norm_cod(serie: pd.Series) -> pd.Series:
    return serie.astype(str).str.strip()


def redondear_kg(kg):
    if kg < 0.5:
        return None
    return round(kg * 2) / 2


def fmt_cant(cant, frac):
    """Devuelve (valor, texto) tal cual la desktop. valor None -> no se pide."""
    if frac:
        r = redondear_kg(cant)
        if r is None:
            return None, ""
        s = f"{r:.1f}".rstrip("0").rstrip(".")
        return r, f"{s} kg"
    s = f"{cant:.2f}".rstrip("0").rstrip(".")
    return float(cant), s


def _canon_col(nombre: str) -> str:
    s = str(nombre or "").strip().upper()
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode("ascii")
    s = re.sub(r"[^A-Z0-9]+", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def buscar_columna(df: pd.DataFrame, opciones) -> str | None:
    objetivos = {_canon_col(x) for x in opciones}
    for col in df.columns:
        if _canon_col(col) in objetivos:
            return col
    return None


def asegurar_columna_codigo(df: pd.DataFrame) -> pd.DataFrame:
    """Renombra la columna de codigo a 'CODIGO' aunque venga con mojibake."""
    candidatos = ["CODIGO", "Codigo", "Codigo Producto", "Codigo de Producto"]
    col = buscar_columna(df, candidatos)
    if not col:
        for actual in df.columns:
            if "CODIGO" in _canon_col(actual).replace(" ", "") or (
                "DIGO" in _canon_col(actual) and "PRODUCTO" in _canon_col(actual)
            ):
                col = actual
                break
    if not col:
        raise KeyError("No se encontro columna de codigo en la hoja.")
    if col != "CODIGO":
        df = df.rename(columns={col: "CODIGO"})
    return df
