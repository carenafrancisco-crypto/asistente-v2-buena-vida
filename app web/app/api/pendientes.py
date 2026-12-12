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
    sku: str = ""  # producto de la planilla que encontro el bot (sin dudas)
    producto: str = ""
    llevo: str | None = None  # None = por el nombre de quien anoto; "" = no es dueno (lo sabe el bot por el rol)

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
    llevo: str | None = None  # dueno que se lo llevo ("" = sin elegir)
    texto: str | None = None
    lista: Lista | None = None
    sucursal: Sucursal | None = None
    fecha: date | None = None
    revisar: bool | None = None
    sku: str | None = None  # el bot corrigio el producto ("" = ya no se sabe cual es)
    producto: str | None = None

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
                              quien=body.quien, fecha=body.fecha.isoformat() if body.fecha else "", revisar=body.revisar,
                              sku=body.sku.strip(), producto=body.producto.strip(), llevo=body.llevo)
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


class Producto(BaseModel):
    sku: str
    nombre: str

    @field_validator("sku", "nombre")
    @classmethod
    def no_vacio(cls, v: str) -> str:
        v = " ".join(v.split())
        if not v:
            raise ValueError("vacio")
        return v


class Dueno(BaseModel):
    nombre: str
    sucursal: Sucursal

    @field_validator("nombre")
    @classmethod
    def no_vacio(cls, v: str) -> str:
        v = " ".join(v.split())
        if not v:
            raise ValueError("nombre vacio")
        return v


@router.get("/duenos")
def ver_duenos() -> dict:
    return {"items": store.duenos()}


@router.post("/duenos", status_code=201)
def sumar_dueno(body: Dueno) -> dict:
    return {"item": store.agregar_dueno(body.nombre, body.sucursal)}


@router.delete("/duenos/{dueno_id}")
def sacar_dueno(dueno_id: int) -> dict:
    if not store.sacar_dueno(dueno_id):
        raise HTTPException(404, "No existe")
    return {"ok": True}


@router.post("/{item_id}/producto")
def elegir_producto(item_id: int, body: Producto) -> dict:
    """Que producto de la planilla es; la app lo aprende para la proxima vez."""
    item = store.elegir_producto(item_id, body.sku, body.nombre)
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
def buscar(q: str = "", limite: int = 8, todos: bool = False) -> dict:
    """Nombres reales de la planilla parecidos a q. Si la planilla no se lee, lista vacia (el bot sigue igual).
    todos=True (buscador de la pantalla): lo aprendido va primero pero se ven los demas, para poder corregirlo."""
    if not q.strip():
        return {"items": []}
    limite = max(1, min(limite, 20))
    try:
        aprendido = store.aprendido(q)
    except Exception:  # la base no deja a la busqueda sin respuesta
        log.exception("No se pudo leer lo aprendido")
        aprendido = None
    primero = [{**aprendido, "puntos": 9, "aprendido": True}] if aprendido else []
    if primero and not todos:  # ya lo eligieron a mano: va solo, asi el bot lo toma sin dudar
        return {"items": primero}
    try:
        productos = sheets_orders.list_product_names()
    except Exception:
        log.exception("No se pudo leer la planilla de productos")
        return {"items": primero}
    resto = [p for p in buscar_productos(q, productos, limite) if not aprendido or p["sku"] != aprendido["sku"]]
    return {"items": (primero + resto)[:limite]}
