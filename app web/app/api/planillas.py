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
    por_codigo = {p["codigo"]: p for p in productos}
    hechos = store.codigos_planilla(proveedor)
    mios = nuestros(proveedor)
    nombres = {i["sku"]: i["producto"] for i in mios}
    faltan = [i for i in mios if i["sku"] not in hechos]
    con_nombre = [{**h, "producto": nombres[sku]} for sku, h in hechos.items() if sku in nombres]
    dudas = sorted((h for h in con_nombre if h["estado"] == "propuesto" and h["duda"]), key=lambda h: h["producto"])
    if productos:  # en las dudas: primero lo que eligio la IA, despues otras opciones
        for h, sug in zip(dudas, sugerir([{"sku": h["sku"], "producto": h["producto"], "cantidad": 0} for h in dudas], productos)):
            otros = [c for c in sug["candidatos"] if c["codigo"] != h["codigo"]]
            ia = por_codigo.get(h["codigo"])
            h["candidatos"] = ([{**{k: ia[k] for k in ("codigo", "descripcion", "presentacion")}, "ia": True}] if ia else []) + otros
    return {
        "plantilla": plantillas.info(proveedor),
        "total": len(mios),
        "faltan": sugerir(faltan, productos) if productos else [dict(i, candidatos=[]) for i in faltan],
        "propuestos": sorted((h for h in con_nombre if h["estado"] == "propuesto" and not h["duda"]), key=lambda h: h["producto"]),
        "dudas": dudas,
        "unidos": sorted((h for h in con_nombre if h["estado"] == "confirmado"), key=lambda h: h["producto"]),
        "productos": [{k: p[k] for k in ("codigo", "descripcion", "presentacion")} for p in productos],
    }


class Propuesta(BaseModel):
    sku: str
    codigo: str = ""
    descripcion: str = ""
    duda: str = ""  # vacio = la IA esta segura
    factor: float = 1  # nuestra cantidad x factor = cantidad en la planilla


class Propuestas(BaseModel):
    propuestas: list[Propuesta]
    quien: str = "IA"


@router.post("/{proveedor}/propuestas")
def propuestas(proveedor: Proveedor, body: Propuestas) -> dict:
    """La IA (o el piloto, con su token) propone. No confirma nada: eso lo hace una persona con el boton."""
    data = plantillas.leer(proveedor)
    if not data:
        raise HTTPException(400, "Primero hay que tener la planilla del distribuidor")
    validos = {p["codigo"] for p in leer_productos(data, proveedor)}
    malos = [p.sku for p in body.propuestas if p.codigo and p.codigo not in validos]
    if malos:
        raise HTTPException(400, f"Codigos que no estan en la planilla para: {', '.join(malos[:10])}")
    return {"guardadas": store.proponer_planilla(proveedor, [p.model_dump() for p in body.propuestas], body.quien)}


@router.post("/{proveedor}/confirmar")
def confirmar(proveedor: Proveedor, request: Request) -> dict:
    return {"confirmados": store.confirmar_seguros_planilla(proveedor, persona(request))}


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


@router.post("/{proveedor}/bajar")
def bajar(proveedor: Proveedor, request: Request) -> dict:
    persona(request)
    try:
        n = plantillas.actualizar(proveedor)
    except Exception as e:  # noqa: BLE001
        raise HTTPException(502, f"No se pudo bajar la planilla de {plantillas.PROVEEDORES[proveedor]}. Proba en un rato.") from e
    return {"productos": n, "plantilla": plantillas.info(proveedor)}
