import re
import unicodedata

import httpx

SALUDOS = {"hola", "buenas", "buen dia", "buenos dias", "buenas tardes", "buenas noches", "hey", "holis"}
VAGOS = {"", "algo", "algunas cosas", "unas cosas", "cosas", "mercaderia", "mercaderia del local", "productos"}
_RETIRO = re.compile(r"^(?:(?:hola|buenas|buen dia)\W+)?(?:me lleve|me llevo|nos llevamos|nos llevemos)\b\W*(.*)$")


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

    async def anotar(self, texto: str, lista: str = "", sucursal: str = "", origen: str = "telegram") -> dict:
        cuerpo = {"texto": texto, "origen": origen}
        if lista and sucursal:
            cuerpo.update(lista=lista, sucursal=sucursal)
        return await self._pedir("POST", "/api/pendientes", json=cuerpo)

    async def listar(self, sucursal: str = "", limite: int = 40) -> dict:
        parametros = {"estado": "abierto", "limite": limite}
        if sucursal:
            parametros["sucursal"] = sucursal
        return await self._pedir("GET", "/api/pendientes", params=parametros)

    async def hecho(self, item_id: int, quien: str) -> dict:
        return await self._pedir("POST", f"/api/pendientes/{item_id}/hecho", json={"quien": quien})

    async def corregir(self, item: dict, lista: str, sucursal: str, quien: str) -> dict:
        resultado = await self.anotar(item["texto"], lista, sucursal)
        if resultado["item"]["id"] != item["id"]:
            await self.hecho(item["id"], quien)
        return resultado
