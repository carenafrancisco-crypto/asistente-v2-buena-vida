"""Ordena una frase dicha a Alexa en una de las 4 listas y una sucursal, por palabras (sin IA)."""
import re
import unicodedata
from difflib import SequenceMatcher

LISTAS = ("faltantes", "compras", "pagos", "tareas")
SUCURSALES = ("san-jorge", "el-trebol")

_SUCURSAL = (
    ("el-trebol", (r"\b(?:para|en|del) el trebol\b", r"\bel trebol\b", r"\btrebol\b")),
    ("san-jorge", (r"\b(?:para|en|de) san jorge\b", r"\bsan jorge\b")),
)
_ARRANQUES = ("acordate de", "anotame", "anotar", "anota", "anote", "apunta", "apunte",
              "agrega", "agregue", "pendiente", "para", "que")
# Prioridad: la primera lista con alguna palabra gana. Dentro de cada lista, las largas primero.
_CLAVES = (
    ("pagos", ("hay que pagar", "pagarle", "pagar", "pago", "vence")),
    ("compras", ("hay que comprar", "comprar", "compra")),
    ("faltantes", ("se acabo", "se termino", "no hay", "no queda", "quedan pocas", "quedan pocos",
                   "necesitamos", "faltan", "falta")),
)
_ANTES_DE_CLAVE = ("", "falta", "faltan", "hay que", "que")
_ARTICULOS = ("el", "la", "los", "las")


def _normalizar(frase: str) -> str:
    s = unicodedata.normalize("NFKD", frase or "")
    s = "".join(c for c in s if not unicodedata.combining(c)).lower()
    return " ".join(re.sub(r"[^a-z0-9 ]", " ", s).split())


def _sacar_prefijo(s: str, palabras) -> str:
    for p in palabras:
        if s == p or s.startswith(p + " "):
            return s[len(p):].strip()
    return s


def _sacar_arranques(s: str) -> str:
    while True:
        antes = s
        s = _sacar_prefijo(s, _ARRANQUES)
        # "hay que" es arranque solo si no es "hay que comprar/pagar" (esas son palabras de lista)
        if s.startswith("hay que ") and not re.match(r"hay que (comprar|pagar)\b", s):
            s = s[len("hay que "):].strip()
        if s == antes:
            return s


def clasificar(frase: str) -> dict:
    s = _normalizar(frase)
    sucursal = "san-jorge"  # por defecto: el Echo esta en San Jorge
    for nombre, patrones in _SUCURSAL:
        patron = next((p for p in patrones if re.search(p, s)), None)
        if patron:
            s = " ".join(re.sub(patron, " ", s, count=1).split())
            sucursal = nombre
            break
    sin_sucursal = s
    s = _sacar_arranques(s)

    lista, texto = "tareas", s
    for nombre, claves in _CLAVES:
        m = next((m for k in claves if (m := re.search(rf"\b{k}\b", s))), None)
        if not m:
            continue
        lista = nombre
        if m.group(0) == "vence":
            texto = s
        else:
            antes, despues = s[:m.start()].strip(), s[m.end():].strip()
            texto = despues if antes in _ANTES_DE_CLAVE else f"{antes} {despues}".strip()
            if nombre in ("faltantes", "compras"):
                texto = _sacar_prefijo(texto, _ARTICULOS)
        break

    if not texto:
        # Solo signos o emojis: se guarda tal cual, nunca un item vacio.
        texto = sin_sucursal or _normalizar(frase) or " ".join((frase or "").split())
        return {"texto": texto, "lista": "tareas", "sucursal": sucursal}
    return {"texto": texto, "lista": lista, "sucursal": sucursal}


def _parecido(q: str, nombre: str) -> float:
    """1+ si la frase esta dentro del nombre sin espacios ("poroto a duki" -> "Poroto aduki"); si no, 0-1."""
    qn, nn = _normalizar(q), _normalizar(nombre)
    qs, ns = qn.replace(" ", ""), nn.replace(" ", "")
    if not qs or not ns:
        return 0.0
    if qs in ns:
        return 1 + len(qs) / len(ns)  # entre dos que lo contienen, gana el nombre mas corto
    palabras, k = nn.split(), len(qn.split())
    tramos = [" ".join(palabras[i:i + k]) for i in range(max(1, len(palabras) - k + 1))]
    return max(SequenceMatcher(None, qn, t).ratio() for t in [*tramos, nn])


def buscar_productos(q: str, productos: list[dict], limite: int = 8, minimo: float = 0.6) -> list[dict]:
    """productos = [{sku, nombre}]. Devuelve los mas parecidos a q, el mejor primero, con sus puntos
    (1 o mas = la frase esta dentro del nombre)."""
    puntos = [(_parecido(q, p["nombre"]), p) for p in productos]
    puntos = [x for x in puntos if x[0] >= minimo]
    puntos.sort(key=lambda x: -x[0])
    return [{**p, "puntos": round(n, 3)} for n, p in puntos[:limite]]
