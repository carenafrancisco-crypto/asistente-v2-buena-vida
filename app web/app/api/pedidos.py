"""Pedidos guardados: generado -> lo mande -> llego. Solo personas con sesion (el token del piloto no marca nada)."""
from typing import Literal

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from app.core.auth import COOKIE, session_user
from app.core.config import get_settings
from app.services import dux_boletas
from app.services import pedidos_store as store

router = APIRouter(prefix="/api/pedidos")

Sucursal = Literal["san-jorge", "el-trebol"]


def persona(request: Request) -> str:
    s = get_settings()
    if not s.auth_enabled:
        return "local"
    quien = session_user(s, request.cookies.get(COOKIE))
    if not quien:
        raise HTTPException(403, "Esto lo marca una persona desde la app")
    return quien


class Item(BaseModel):
    supplier: str
    product: str
    qty: float
    sku: str = ""
    original_qty: float | None = None
    alt_supplier: str = ""
    es_frac: bool = False
    stock_real: float | None = None
    stock_ideal: float | None = None


class Generado(BaseModel):
    mode: str = ""
    location: Sucursal
    week: str | int = ""
    stock_fecha: str = ""
    items: list[Item]


class ItemBorrador(Item):
    motivo: str = ""
    duda: str = ""


class Salteado(BaseModel):
    proveedor: str
    porque: str = ""


class Resumen(BaseModel):
    texto: str = Field("", max_length=4000)
    salteados: list[Salteado] = []
    preguntas: list[str] = []


class Borrador(BaseModel):
    location: Sucursal
    week: str | int = ""
    stock_fecha: str = ""
    notas: dict[str, str] = {}
    items: list[ItemBorrador] = []
    resumen: Resumen | None = None


class Nota(BaseModel):
    sucursal: Sucursal
    proveedor: str = Field("", max_length=80)
    texto: str = Field("", max_length=1000)


class Llego(BaseModel):
    faltaron: list[int] = []


@router.post("/generados", status_code=201)
def generados(body: Generado, request: Request) -> dict:
    quien = persona(request)
    pedidos = store.guardar_generado(body.location, body.mode, str(body.week), [i.model_dump() for i in body.items],
                                     quien=quien, stock_fecha=body.stock_fecha)
    return {"pedidos": pedidos}


@router.post("/borradores", status_code=201)
def subir_borrador(body: Borrador) -> dict:
    """El piloto deja el pedido preparado. No pisa lo que Tati ya genero o mando (vuelve en 'salteados').
    Con 'resumen' deja tambien lo que le cuenta a Tati (se puede mandar solo el resumen, sin items)."""
    res = store.guardar_borrador(body.location, str(body.week), [i.model_dump() for i in body.items],
                                 stock_fecha=body.stock_fecha, notas=body.notas)
    if body.resumen:
        ya = {s.proveedor.strip().upper() for s in body.resumen.salteados}
        salteados = [s.model_dump() for s in body.resumen.salteados] + [
            {"proveedor": s["proveedor"], "porque": "ya lo generaste vos"} for s in res["salteados"]
            if s["proveedor"].strip().upper() not in ya]
        store.guardar_resumen(body.location, body.resumen.texto, salteados, body.resumen.preguntas)
    return res


@router.get("/borradores")
def ver_borradores(sucursal: Sucursal) -> dict:
    return {"pedidos": store.borradores(sucursal)}


@router.get("/asistente")
def ver_asistente(sucursal: Sucursal) -> dict:
    return store.asistente(sucursal)


@router.get("/notas")
def ver_notas(sucursal: Sucursal | None = None) -> dict:
    """Lo que Tati le escribio al asistente. El piloto lo lee el lunes antes de armar."""
    return {"notas": store.notas(sucursal)}


@router.post("/notas")
def guardar_nota(body: Nota, request: Request) -> dict:
    return {"nota": store.guardar_nota(body.sucursal, body.proveedor, body.texto, persona(request))}


@router.get("")
def leer(sucursal: Sucursal | None = None) -> dict:
    try:
        store.mandar_faltantes()  # termina lo que haya quedado a medias si la app se corto al tocar Llego
    except Exception:  # noqa: BLE001 - Pendientes ocupado: se reintenta en la proxima carga
        pass
    return store.listar(sucursal)


@router.get("/faltaron")
def faltaron(sucursal: Sucursal) -> dict:
    return {"items": store.faltaron_hace_poco(sucursal)}


@router.get("/boletas")
def boletas(sucursal: Sucursal | None = None) -> dict:
    """Lo que dice Dux de los pedidos en camino. Solo muestra; Tati confirma con Llego."""
    try:
        return dux_boletas.boletas_de(store.listar(sucursal)["mandados"])
    except Exception:  # noqa: BLE001 - Dux caido o lento: la pantalla sigue a mano
        return {"disponible": False, "pedidos": {}, "error": "No se pudo leer Dux"}


def _existe(pedido: dict | None) -> dict:
    if not pedido:
        raise HTTPException(404, "No existe")
    return pedido


YA_CAMBIO = "Otra persona ya lo marco. Mira como quedo."


@router.post("/{pedido_id}/mandado")
def mandado(pedido_id: int, request: Request) -> dict:
    try:
        return {"pedido": _existe(store.marcar_mandado(pedido_id, persona(request)))}
    except store.YaCambio:
        raise HTTPException(409, YA_CAMBIO)


@router.post("/{pedido_id}/descartar")
def descartar(pedido_id: int, request: Request) -> dict:
    try:
        return {"pedido": _existe(store.descartar(pedido_id, persona(request)))}
    except store.YaCambio:
        raise HTTPException(409, YA_CAMBIO)


@router.post("/{pedido_id}/llego")
def llego(pedido_id: int, body: Llego, request: Request) -> dict:
    try:
        pedido, pendientes = store.marcar_llego(pedido_id, persona(request), body.faltaron)
    except store.YaCambio:
        raise HTTPException(409, YA_CAMBIO)
    return {"pedido": _existe(pedido), "pendientes": pendientes}
