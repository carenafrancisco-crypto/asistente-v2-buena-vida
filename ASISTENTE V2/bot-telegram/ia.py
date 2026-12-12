"""Lee un mensaje con DeepSeek y devuelve renglones validados. Cualquier falla -> IAError (el bot usa las reglas)."""
import json
from datetime import date, timedelta

import httpx

URL = "https://api.deepseek.com/chat/completions"
MODELO = "deepseek-flash"
TIPOS = ("retiro", "vencido", "faltante", "compra", "pago", "tarea")
SUCURSALES = ("san-jorge", "el-trebol")
ACCIONES = ("anotar", "corregir", "borrar", "incompleto", "saludo", "no_entiendo")
MAX_DIAS_ATRAS = 7
DIAS = ("lunes", "martes", "miercoles", "jueves", "viernes", "sabado", "domingo")

INSTRUCCIONES = """Sos el anotador de una dietetica con dos sucursales: San Jorge y El Trebol. Te escriben los
duenos y empleados como hablan, con faltas. Devolve SOLO un JSON:
{"accion": ..., "renglones": [...], "cambio": {...} o null, "tipo": ... o null}

accion:
- "anotar": hay una o mas cosas para anotar. Separalas en renglones (un renglon por producto o cosa).
- "corregir": corrige lo ultimo anotado ("no, eran 3", "era del trebol", "no era yogur, era kefir", "era vencido").
  cambio = {"renglon": numero del renglon de LO ULTIMO ANOTADO (1 si hay uno solo), "cantidad": str o null,
  "producto": str o null, "sucursal": str o null, "tipo": str o null}. Solo lo que cambia; el resto null.
- "borrar": pide borrar lo ultimo ("borra lo ultimo", "borralo", "me equivoque, borralo"). cambio = {"renglon": n} o
  null si es todo.
- "incompleto": dice que se llevo o se vencio algo pero no dice que ("me lleve algo", "me lleve mercaderia",
  "se vencieron cosas"). tipo = "retiro" o "vencido".
- "saludo": solo saluda o agradece ("hola", "gracias", "buen dia").
- "no_entiendo": cualquier otra cosa.

Cada renglon: {"tipo", "producto", "cantidad", "sucursal", "dias_atras"}
- tipo:
  "retiro" = alguien se lo llevo para su casa ("me lleve", "me llevo", "nos llevamos", "saque", "agarre para casa").
  "vencido" = se vencio o se echo a perder ("se vencio", "vencidos", "se pudrio", "tire por vencido").
  "faltante" = falta en el local ("falta", "no hay", "se acabo", "quedan pocos", "pedir").
  "compra" = hay que comprar algo que no es mercaderia para vender ("comprar bolsas", "comprar lavandina").
  "pago" = hay que pagar ("pagar la luz", "vence el alquiler").
  "tarea" = otra cosa para hacer ("llamar al plomero", "limpiar la heladera").
- producto: las palabras de la persona para la cosa, sin cantidad, sin "me lleve", sin sucursal, sin articulos al
  principio. No inventes marcas ni corrijas el nombre: "poroto a duki" queda "poroto a duki". En pago/compra/tarea,
  lo que hay que hacer en pocas palabras ("la luz", "bolsas", "llamar al plomero").
- cantidad: texto corto con la unidad si la dijo ("2", "500 g", "2 kg", "una docena" -> "12", "un"/"una" -> "1").
  null si no la dijo. Un numero que es el tamano del envase va en el producto, no en la cantidad: "miel nogal 250",
  "tomate cherry x500", "leche 1 litro" son 1 unidad (cantidad null y el numero queda en producto).
- sucursal: "san-jorge" o "el-trebol" si se dijo para ese renglon o para todo el mensaje ("en el trebol",
  "para san jorge", "trebol"). null si no se dijo. Si dice "en el trebol falta avena" solo ese renglon va al trebol.
- dias_atras: 0 hoy, 1 ayer, 2 anteayer; si nombra un dia de la semana, cuantos dias atras fue segun HOY. null si
  no dijo cuando.
"""


class IAError(Exception):
    pass


def _contexto(hoy: date, ultimo: list[dict] | None) -> str:
    texto = f"HOY es {DIAS[hoy.weekday()]} {hoy.isoformat()}."
    if ultimo:
        lineas = [f"{n}. {r['lista']} ({r['sucursal']}): {r['texto']}" for n, r in enumerate(ultimo, 1)]
        texto += "\nLO ULTIMO ANOTADO por esta persona:\n" + "\n".join(lineas)
    else:
        texto += "\nEsta persona no anoto nada todavia."
    return texto


def _str(v) -> str | None:
    if v is None:
        return None
    v = " ".join(str(v).split())
    return v or None


def _fecha(dias, hoy: date) -> str:
    if dias in (None, 0):
        return ""
    if not isinstance(dias, int) or isinstance(dias, bool) or not 0 < dias <= MAX_DIAS_ATRAS:
        raise IAError(f"dias_atras invalido: {dias!r}")
    return (hoy - timedelta(days=dias)).isoformat()


def _sucursal(v) -> str | None:
    if v in (None, ""):
        return None
    if v not in SUCURSALES:
        raise IAError(f"sucursal invalida: {v!r}")
    return v


def validar(datos: dict, hoy: date, ultimo: list[dict] | None) -> dict:
    """Deja solo lo que el bot entiende. Lanza IAError si algo no cierra."""
    if not isinstance(datos, dict) or datos.get("accion") not in ACCIONES:
        raise IAError(f"accion invalida: {datos!r}"[:200])
    accion = datos["accion"]
    salida = {"accion": accion, "renglones": [], "cambio": None, "tipo": None}
    if accion == "anotar":
        renglones = datos.get("renglones")
        if not isinstance(renglones, list) or not renglones:
            raise IAError("anotar sin renglones")
        for r in renglones:
            if not isinstance(r, dict) or r.get("tipo") not in TIPOS or not _str(r.get("producto")):
                raise IAError(f"renglon invalido: {r!r}"[:200])
            salida["renglones"].append({
                "tipo": r["tipo"], "producto": _str(r["producto"]), "cantidad": _str(r.get("cantidad")),
                "sucursal": _sucursal(r.get("sucursal")), "fecha": _fecha(r.get("dias_atras"), hoy),
            })
    elif accion in ("corregir", "borrar"):
        if not ultimo:
            raise IAError(f"{accion} sin nada anotado antes")
        cambio = datos.get("cambio") or {}
        if not isinstance(cambio, dict):
            raise IAError("cambio invalido")
        n = cambio.get("renglon")
        if n is None and (accion == "borrar" or len(ultimo) == 1):
            n = None if accion == "borrar" else 1
        elif not isinstance(n, int) or isinstance(n, bool) or not 1 <= n <= len(ultimo):
            raise IAError(f"renglon fuera de rango: {n!r}")
        tipo = cambio.get("tipo")
        if tipo is not None and tipo not in TIPOS:
            raise IAError(f"tipo invalido: {tipo!r}")
        salida["cambio"] = {"renglon": n, "cantidad": _str(cambio.get("cantidad")),
                            "producto": _str(cambio.get("producto")),
                            "sucursal": _sucursal(cambio.get("sucursal")), "tipo": tipo}
        if accion == "corregir" and not any(v for k, v in salida["cambio"].items() if k != "renglon"):
            raise IAError("corregir sin cambios")
    elif accion == "incompleto":
        if datos.get("tipo") not in ("retiro", "vencido"):
            raise IAError("incompleto sin tipo")
        salida["tipo"] = datos["tipo"]
    return salida


async def entender(texto: str, hoy: date, ultimo: list[dict] | None, cliente: httpx.AsyncClient,
                   clave: str) -> dict:
    if not clave:
        raise IAError("Falta DEEP_SEEK_KEY")
    cuerpo = {
        "model": MODELO, "thinking": {"type": "disabled"}, "response_format": {"type": "json_object"},
        "max_tokens": 600, "temperature": 0,
        "messages": [{"role": "system", "content": INSTRUCCIONES},
                     {"role": "user", "content": _contexto(hoy, ultimo) + "\n\nMENSAJE:\n" + texto}],
    }
    try:
        r = await cliente.post(URL, json=cuerpo, headers={"Authorization": f"Bearer {clave}"}, timeout=12)
        r.raise_for_status()
        datos = json.loads(r.json()["choices"][0]["message"]["content"])
    except (httpx.HTTPError, ValueError, KeyError, IndexError, TypeError) as exc:
        raise IAError(f"DeepSeek fallo: {type(exc).__name__}") from exc
    return validar(datos, hoy, ultimo)


ELEGIR = """En una dietetica una persona anoto un producto con sus palabras (con faltas o abreviado). Abajo van
productos de la lista del local que se le parecen, con su codigo. Devolve SOLO un JSON: {"codigo": "<codigo>"} o
{"codigo": null}.
Elegi una opcion SOLO si estas seguro de que es ese producto:
- La marca coincide aunque este abreviada o mal escrita ("laddu" = "LADDUBAR") y el sabor o la variedad tambien.
- Si no nombro la marca, elegi solo si una sola opcion encaja con todo lo que dijo.
- Nunca elijas por coincidir solo en el sabor o en una palabra suelta: "laddu frutos rojos" no es un alfajor ni una
  mermelada de frutos rojos.
- Otra presentacion no es el mismo producto: "maple de huevos" no es "huevo x 1".
- Si dos opciones encajan igual de bien, o ninguna encaja del todo: null. Ante la duda, null (despues lo elige una
  persona).
"""


async def elegir(dicho: str, candidatos: list[dict], cliente: httpx.AsyncClient, clave: str) -> dict | None:
    """El producto de candidatos que es lo dicho, o None si no hay seguridad. Lanza IAError si falla."""
    opciones = [c for c in candidatos if str(c.get("sku") or "").strip() and c.get("nombre")]
    if not opciones:
        return None
    if not clave:
        raise IAError("Falta DEEP_SEEK_KEY")
    lista = "\n".join(f"{c['sku']} | {c['nombre']}" for c in opciones)
    cuerpo = {
        "model": MODELO, "thinking": {"type": "disabled"}, "response_format": {"type": "json_object"},
        "max_tokens": 60, "temperature": 0,
        "messages": [{"role": "system", "content": ELEGIR},
                     {"role": "user", "content": f"LO QUE ANOTO: {dicho}\n\nOPCIONES (codigo | nombre):\n{lista}"}],
    }
    try:
        r = await cliente.post(URL, json=cuerpo, headers={"Authorization": f"Bearer {clave}"}, timeout=6)
        r.raise_for_status()
        datos = json.loads(r.json()["choices"][0]["message"]["content"])
        codigo = datos.get("codigo")
    except (httpx.HTTPError, ValueError, KeyError, IndexError, TypeError, AttributeError) as exc:
        raise IAError(f"DeepSeek fallo al elegir: {type(exc).__name__}") from exc
    if codigo in (None, ""):
        return None
    for c in opciones:
        if str(c["sku"]).strip() == str(codigo).strip():
            return c
    raise IAError(f"codigo que no estaba en las opciones: {codigo!r}"[:200])


async def transcribir(audio: bytes, nombre: str, cliente: httpx.AsyncClient, clave: str) -> str:
    """Audio a texto con Groq whisper. Lanza IAError si falla o no se entiende nada."""
    if not clave:
        raise IAError("Falta GROQ_API_KEY")
    try:
        r = await cliente.post("https://api.groq.com/openai/v1/audio/transcriptions",
                               headers={"Authorization": f"Bearer {clave}"}, timeout=30,
                               data={"model": "whisper-large-v3-turbo", "language": "es", "response_format": "json"},
                               files={"file": (nombre, audio)})
        r.raise_for_status()
        texto = " ".join(str(r.json().get("text", "")).split())
    except (httpx.HTTPError, ValueError) as exc:
        raise IAError(f"Groq fallo: {type(exc).__name__}") from exc
    if not texto:
        raise IAError("audio vacio")
    return texto
