"""Lista de pendientes para la habilidad de Alexa y el bot de Telegram."""
import logging
from datetime import date
from typing import Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, field_validator

from app.services import pendientes_store as store
from app.repositories import sheets_orders
from app.services.pendientes_reglas import buscar_productos, clasificar

router = APIRouter(prefix="/api/pendientes")
productos_router = APIRouter(prefix="/api/productos")
log = logging.getLogger(__name__)

# retiros = lo que se lleva la familia, vencidos = lo que se vencio (bot). Son internas: ver store.INTERNAS
Lista = Literal["faltantes", "compras", "pagos", "tareas", "retiros", "vencidos"]
Sucursal = Literal["san-jorge", "el-trebol"]


class Anotar(BaseModel):
    texto: str
    lista: Lista | None = None
    sucursal: Sucursal | None = None
    origen: str = "alexa"
    quien: str = ""
    fecha: date | None = None  # dia en que paso, si no es hoy ("ayer me lleve...")
    revisar: bool = False  # el bot no encontro el producto exacto en la planilla

    @field_validator("texto")
    @classmethod
    def no_vacio(cls, v: str) -> str:
        v = " ".join(v.split())
        if not v:
            raise ValueError("texto vacio")
        return v


class Cerrar(BaseModel):
    quien: str


class Editar(BaseModel):
    texto: str | None = None
    lista: Lista | None = None
    sucursal: Sucursal | None = None
    fecha: date | None = None
    revisar: bool | None = None

    @field_validator("texto")
    @classmethod
    def no_vacio(cls, v: str | None) -> str | None:
        if v is None:
            return v
        v = " ".join(v.split())
        if not v:
            raise ValueError("texto vacio")
        return v


@router.post("", status_code=201)
def anotar(body: Anotar) -> dict:
    if body.lista and body.sucursal:
        datos = {"texto": body.texto, "lista": body.lista, "sucursal": body.sucursal}
    else:
        datos = clasificar(body.texto)
    item, nuevo = store.crear(datos["texto"], datos["lista"], datos["sucursal"], body.origen, frase=body.texto,
                              quien=body.quien, fecha=body.fecha.isoformat() if body.fecha else "", revisar=body.revisar)
    return {"item": item, "nuevo": nuevo}


@router.get("")
def leer(lista: Lista | None = None, sucursal: Sucursal | None = None,
         estado: Literal["abierto", "hecho"] = "abierto", limite: int = 50) -> dict:
    items, total = store.listar(lista, sucursal, estado, max(1, min(limite, 200)))
    return {"items": items, "total": total}


@router.post("/{item_id}/hecho")
def hecho(item_id: int, body: Cerrar) -> dict:
    item = store.cerrar(item_id, body.quien)
    if not item:
        raise HTTPException(404, "No existe")
    return {"item": item}


@router.post("/{item_id}/deshacer")
def deshacer(item_id: int) -> dict:
    item = store.anular(item_id)
    if not item:
        raise HTTPException(404, "No existe")
    return {"item": item}


@router.post("/{item_id}/editar")
def editar(item_id: int, body: Editar) -> dict:
    cambios = body.model_dump(exclude_none=True)
    if "fecha" in cambios:
        cambios["fecha"] = cambios["fecha"].isoformat()
    if "revisar" in cambios:
        cambios["revisar"] = int(cambios["revisar"])
    item = store.editar(item_id, **cambios)
    if not item:
        raise HTTPException(404, "No existe")
    return {"item": item}


@productos_router.get("/buscar")
def buscar(q: str = "", limite: int = 8) -> dict:
    """Nombres reales de la planilla parecidos a q. Si la planilla no se lee, lista vacia (el bot sigue igual)."""
    if not q.strip():
        return {"items": []}
    try:
        productos = sheets_orders.list_product_names()
    except Exception:
        log.exception("No se pudo leer la planilla de productos")
        return {"items": []}
    return {"items": buscar_productos(q, productos, max(1, min(limite, 20)))}
