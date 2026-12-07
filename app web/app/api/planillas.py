"""Unir nuestros productos con los renglones de la planilla de Tahona y Vitalia. Solo guarda lo que confirma una persona."""
from typing import Literal

from fastapi import APIRouter, HTTPException, Request, UploadFile
from pydantic import BaseModel

from app.api.pedidos import persona
from app.repositories import sheets_orders as so
from app.services import pedidos_store as store
from app.services.planillas import plantillas
from app.services.planillas.llenar import leer_productos, sugerir

router = APIRouter(prefix="/api/planillas")

Proveedor = Literal["TAHONA", "VITALIA"]


def nuestros(proveedor: str) -> list[dict]:
    """Productos de la hoja Stock que tienen a este distribuidor como proveedor 1 o 2."""
    si = so.asegurar_columna_codigo(so._read(so.SHEET_STOCK))
    out = []
    for _, r in si.iterrows():
        provs = {str(r.get("Proveedor", "")).strip().upper(), str(r.get("Proveedor 2", "")).strip().upper()}
        sku = str(r.get("CODIGO", "")).strip()
        if proveedor in provs and sku and sku.lower() != "nan":
            out.append({"sku": sku, "producto": str(r.get("Producto", "")).strip(), "cantidad": 0})
    return out


@router.get("/{proveedor}")
def estado(proveedor: Proveedor) -> dict:
    data = plantillas.leer(proveedor)
    productos = leer_productos(data, proveedor) if data else []
    hechos = store.codigos_planilla(proveedor)
    mios = nuestros(proveedor)
    faltan = [i for i in mios if i["sku"] not in hechos]
    nombres = {i["sku"]: i["producto"] for i in mios}
    return {
        "plantilla": plantillas.info(proveedor),
        "total": len(mios),
        "faltan": sugerir(faltan, productos) if productos else [dict(i, candidatos=[]) for i in faltan],
        "unidos": sorted(({**h, "producto": nombres.get(sku, sku)} for sku, h in hechos.items() if sku in nombres),
                         key=lambda h: h["producto"]),
        "productos": [{k: p[k] for k in ("codigo", "descripcion", "presentacion")} for p in productos],
    }


class Unir(BaseModel):
    sku: str
    codigo: str = ""  # vacio = el distribuidor no lo tiene
    descripcion: str = ""


@router.post("/{proveedor}/unir")
def unir(proveedor: Proveedor, body: Unir, request: Request) -> dict:
    quien = persona(request)
    if body.codigo:
        data = plantillas.leer(proveedor)
        if not data or body.codigo not in {p["codigo"] for p in leer_productos(data, proveedor)}:
            raise HTTPException(400, "Ese codigo no esta en la planilla")
    store.unir_planilla(proveedor, body.sku, body.codigo, body.descripcion, quien)
    return {"ok": True}


class Olvidar(BaseModel):
    sku: str


@router.post("/{proveedor}/olvidar")
def olvidar(proveedor: Proveedor, body: Olvidar, request: Request) -> dict:
    persona(request)
    store.olvidar_planilla(proveedor, body.sku)
    return {"ok": True}


@router.post("/{proveedor}/plantilla")
def subir(proveedor: Proveedor, archivo: UploadFile, request: Request) -> dict:
    persona(request)
    try:
        n = plantillas.guardar(proveedor, archivo.file.read(20_000_000))
    except ValueError as e:
        raise HTTPException(400, str(e)) from e
    return {"productos": n, "plantilla": plantillas.info(proveedor)}


@router.post("/TAHONA/bajar")
def bajar(request: Request) -> dict:
    persona(request)
    try:
        n = plantillas.actualizar_tahona()
    except Exception as e:  # noqa: BLE001
        raise HTTPException(502, "No se pudo bajar la planilla de Tahona. Proba en un rato.") from e
    return {"productos": n, "plantilla": plantillas.info("TAHONA")}
