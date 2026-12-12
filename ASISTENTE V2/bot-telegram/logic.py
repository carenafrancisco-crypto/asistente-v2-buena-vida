import re
import unicodedata

import httpx

SALUDOS = {"hola", "buenas", "buen dia", "buenos dias", "buenas tardes", "buenas noches", "hey", "holis"}
VAGOS = {"", "algo", "algunas cosas", "unas cosas", "cosas", "mercaderia", "mercaderia del local", "productos"}
_RETIRO = re.compile(r"^(?:(?:hola|buenas|buen dia)\W+)?(?:me lleve|me llevo|nos llevamos|nos llevemos)\b\W*(.*)$")
_VENCIDO = re.compile(r"^(?:se (?:me )?(?:vencio|vencieron)|vencid[oa]s?:?)\b\W*(.*)$")
_CANTIDAD = re.compile(r"^(\d+(?:[.,]\d+)?\s*(?:kg|g|gr|grs|gramos|kilos?|l|lt|litros?|cc|u)?)\s+(?:de\s+)?(.+)$")
_ALEXA = re.compile(r"\b(falta|faltan|no hay|no queda|se acabo|se termino|pagar|comprar|hay que)\b")
TIPO_LISTA = {"retiro": "retiros", "vencido": "vencidos", "faltante": "faltantes", "compra": "compras",
              "pago": "pagos", "tarea": "tareas"}
LISTA_TIPO = {v: k for k, v in TIPO_LISTA.items()}


def _limpio(texto: str) -> str:
    sin_tildes = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()
    return " ".join(sin_tildes.lower().split())


def es_saludo(texto: str) -> bool:
    return _limpio(texto).strip("!.,?") in SALUDOS


def leer_retiro(texto: str) -> str | None:
    """None si no es "me lleve ..."; "" si no dice que; si no, lo que se llevo (sin tildes, en minuscula)."""
    m = _RETIRO.match(_limpio(texto))
    if not m:
        return None
    resto = m.group(1).strip()
    return "" if resto.strip("!.,?") in VAGOS else resto


def _renglon(tipo: str, resto: str) -> dict:
    m = _CANTIDAD.match(resto)
    cantidad, producto = (m.group(1), m.group(2)) if m else (None, resto)
    return {"tipo": tipo, "producto": producto.strip(" .!"), "cantidad": cantidad, "sucursal": None, "fecha": ""}


def reglas(texto: str) -> dict | None:
    """Respaldo sin IA, con la misma forma que ia.entender. None = no se sabe que es (preguntar con botones).
    accion "alexa" = que lo ordene la app con las reglas de Alexa."""
    limpio = _limpio(texto)
    if es_saludo(texto):
        return {"accion": "saludo", "renglones": [], "cambio": None, "tipo": None}
    for tipo, patron in (("retiro", _RETIRO), ("vencido", _VENCIDO)):
        m = patron.match(limpio)
        if m:
            resto = m.group(1).strip(" .!")
            if resto in VAGOS:
                return {"accion": "incompleto", "renglones": [], "cambio": None, "tipo": tipo}
            return {"accion": "anotar", "renglones": [_renglon(tipo, resto)], "cambio": None, "tipo": None}
    if _ALEXA.search(limpio):
        return {"accion": "alexa", "renglones": [], "cambio": None, "tipo": None}
    return None


def elegir_producto(candidatos: list[dict]) -> dict | None:
    """Producto de la planilla ({sku, nombre}) solo si no hay dudas; si no, None (queda como lo dijeron)."""
    dentro = [c for c in candidatos if c.get("puntos", 0) >= 1]
    if len(dentro) == 1:
        return dentro[0]
    if dentro or not candidatos:
        return None
    primero, segundo = candidatos[0]["puntos"], candidatos[1]["puntos"] if len(candidatos) > 1 else 0
    return candidatos[0] if primero >= 0.9 and segundo < primero - 0.1 else None


def cantidad_real(cantidad: str | None, nombre: str) -> str | None:
    """"250" + "EL NOGAL MIEL 250G": el 250 era el tamano del envase, no 250 unidades -> "1"."""
    if not cantidad or not cantidad.strip().isdigit():
        return cantidad
    n = cantidad.strip()
    tamano = re.compile(rf"(?:x\s*{n}(?!\d)|(?<![\d.,]){n}\s*(?:g|gr|grs|cc|ml|kg|l|lt)\b)")
    return "1" if tamano.search(_limpio(nombre)) else cantidad


def armar_texto(tipo: str, nombre: str, cantidad: str | None) -> str:
    nombre = nombre[:1].upper() + nombre[1:]
    if tipo in ("retiro", "vencido"):
        return f"{cantidad or '1'} {nombre}"
    return f"{nombre} ({cantidad})" if cantidad else nombre


class ApiError(Exception):
    pass


def permitido(user_id: int, chat_type: str, ids: set[int]) -> bool:
    return chat_type == "private" and user_id in ids


class PendientesAPI:
    def __init__(self, cliente: httpx.AsyncClient):
        self.cliente = cliente

    async def _pedir(self, metodo: str, ruta: str, **kwargs) -> dict:
        try:
            respuesta = await self.cliente.request(metodo, ruta, **kwargs)
            respuesta.raise_for_status()
            return respuesta.json()
        except (httpx.HTTPError, ValueError) as exc:
            raise ApiError("La app no respondio") from exc

    async def anotar(self, texto: str, lista: str = "", sucursal: str = "", origen: str = "telegram",
                     quien: str = "", fecha: str = "", revisar: bool = False, sku: str = "", producto: str = "",
                     llevo: str | None = None) -> dict:
        """sku/producto: el de la planilla, si se encontro sin dudas. llevo "" = no es dueno; None = que decida la app."""
        cuerpo = {"texto": texto, "origen": origen, "quien": quien}
        if revisar:
            cuerpo["revisar"] = True
        if sku and producto:
            cuerpo.update(sku=sku, producto=producto)
        if llevo is not None:
            cuerpo["llevo"] = llevo
        if lista and sucursal:
            cuerpo.update(lista=lista, sucursal=sucursal)
        if fecha:
            cuerpo["fecha"] = fecha
        return await self._pedir("POST", "/api/pendientes", json=cuerpo)

    async def editar(self, item_id: int, **cambios) -> dict:
        return await self._pedir("POST", f"/api/pendientes/{item_id}/editar", json=cambios)

    async def deshacer(self, item_id: int) -> dict:
        return await self._pedir("POST", f"/api/pendientes/{item_id}/deshacer")

    async def buscar(self, q: str) -> list[dict]:
        """Candidatos de la planilla. Si falla, lista vacia: se anota como lo dijeron."""
        try:
            return (await self._pedir("GET", "/api/productos/buscar", params={"q": q}))["items"]
        except ApiError:
            return []

    async def listar(self, sucursal: str = "", limite: int = 40, lista: str = "") -> dict:
        parametros = {"estado": "abierto", "limite": limite}
        if lista:
            parametros["lista"] = lista
        if sucursal:
            parametros["sucursal"] = sucursal
        return await self._pedir("GET", "/api/pendientes", params=parametros)

    async def hecho(self, item_id: int, quien: str) -> dict:
        return await self._pedir("POST", f"/api/pendientes/{item_id}/hecho", json={"quien": quien})

    async def corregir(self, item: dict, lista: str, sucursal: str) -> dict:
        resultado = await self.editar(item["id"], lista=lista, sucursal=sucursal)
        return {"item": resultado["item"], "nuevo": True}
