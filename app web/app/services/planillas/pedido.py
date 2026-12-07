"""Suma al zip del pedido la planilla del distribuidor llena (Tahona, Vitalia). El Excel de siempre no se toca.

Solo carga lo que una persona confirmo en la pantalla Planillas (lo propuesto por la IA sin OK no); lo demas se avisa.
"""
import io
import zipfile
from datetime import datetime

from app.services import pedidos_store as store
from app.services.planillas import plantillas
from app.services.planillas.llenar import llenar

SUCURSAL = {"san-jorge": "San Jorge", "el-trebol": "El Trebol"}


def sumar(zip_bytes: bytes, payload: dict) -> tuple[bytes, str]:
    """Devuelve el zip con las planillas agregadas y un aviso corto para la pantalla ('' si no hay nada que decir)."""
    por_prov: dict[str, list[dict]] = {}
    for it in payload.get("items", []):
        prov = str(it.get("supplier", "")).strip().upper()
        qty = float(it.get("qty", 0) or 0)
        if prov in plantillas.PROVEEDORES and qty > 0:
            por_prov.setdefault(prov, []).append(
                {"sku": str(it.get("sku") or "").strip(), "producto": str(it.get("product", "")), "cantidad": qty})
    if not por_prov:
        return zip_bytes, ""
    avisos = []
    buf = io.BytesIO(zip_bytes)
    with zipfile.ZipFile(buf, "a", zipfile.ZIP_DEFLATED) as zf:
        for prov, items in por_prov.items():
            nombre = plantillas.PROVEEDORES[prov]
            if prov in plantillas.URLS:  # precios del dia: se baja en cada pedido; si Google no contesta, va la ultima
                try:
                    plantillas.actualizar(prov)
                except Exception:  # noqa: BLE001
                    pass
            plantilla = plantillas.leer(prov)
            if not plantilla:
                avisos.append(f"{nombre}: todavia no hay planilla en la app, va solo el Excel de siempre.")
                continue
            hechos = store.codigos_planilla(prov, solo_confirmados=True)
            mapa = {sku: h["codigo"] for sku, h in hechos.items() if h["codigo"]}
            # kilos -> bolsas del distribuidor (ej. bolsa de 500 g: factor 2)
            items = [dict(i, cantidad=round(i["cantidad"] * hechos[i["sku"]]["factor"], 3)) if i["sku"] in mapa else i
                     for i in items]
            r = llenar(plantilla, prov, items, mapa, cliente=f"Buena Vida {SUCURSAL.get(payload.get('location'), '')}".strip(),
                       fecha=datetime.now().strftime("%d/%m/%Y"))
            zf.writestr(f"PLANILLA {nombre.upper()} - para mandar.xlsx", r["xlsx"])
            afuera = [i["producto"] for i in r["sin_mapa"] + r["no_esta"]]
            if afuera:
                avisos.append(f"{nombre}: {len(afuera)} de {len(items)} productos no se cargaron en la planilla "
                              f"(estan en el Excel de siempre). Unilos en Planillas.")
            if any("mismo codigo" in a for a in r["avisos"]):
                avisos.append(f"{nombre}: dos productos nuestros van al mismo renglon de la planilla y se sumaron, revisalo.")
            if any("decimales" in a for a in r["avisos"]):
                avisos.append(f"{nombre}: hay cantidades con decimales en la planilla, revisalas.")
    return buf.getvalue(), " ".join(avisos)
