"""Ficha de proveedores frescos (pantalla Calibrar). Leer: cualquiera con acceso (el piloto tambien).
Cambiar: solo una persona con sesion."""
from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from app.api.pedidos import persona
from app.services import pedidos_store as store

router = APIRouter(prefix="/api/frescos")


class Ficha(BaseModel):
    proveedor: str = Field(max_length=80)
    dias_pide: list[int] = []
    hora_limite: str = Field("", max_length=5)
    dias_llega: list[int] = []
    dura_dias: int | None = None


@router.get("")
def ver() -> dict:
    return {"fichas": store.fichas(), "historial": store.historial_fichas()}


@router.post("")
def guardar(body: Ficha, request: Request) -> dict:
    quien = persona(request)
    try:
        return {"ficha": store.guardar_ficha(body.proveedor, body.dias_pide, body.hora_limite, body.dias_llega,
                                             body.dura_dias, quien)}
    except ValueError as e:
        raise HTTPException(422, str(e))


@router.post("/sacar")
def sacar(body: Ficha, request: Request) -> dict:
    return {"sacado": store.sacar_ficha(body.proveedor, persona(request))}
