"""Lista de pendientes para la habilidad de Alexa y el bot de Telegram."""
from datetime import date
from typing import Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, field_validator

from app.services import pendientes_store as store
from app.services.pendientes_reglas import clasificar

router = APIRouter(prefix="/api/pendientes")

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
                              quien=body.quien, fecha=body.fecha.isoformat() if body.fecha else "")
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


@router.post("/{item_id}/editar")
def editar(item_id: int, body: Editar) -> dict:
    cambios = body.model_dump(exclude_none=True)
    if "fecha" in cambios:
        cambios["fecha"] = cambios["fecha"].isoformat()
    item = store.editar(item_id, **cambios)
    if not item:
        raise HTTPException(404, "No existe")
    return {"item": item}
