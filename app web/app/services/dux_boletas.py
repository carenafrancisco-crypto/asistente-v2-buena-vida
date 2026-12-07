"""Cruce de un pedido mandado con las boletas de compra cargadas en Dux (solo lectura).

Medido 07/12 contra la cuenta real: San Jorge son las sucursales 1 y 4, El Trebol la 2. El "recibido" de Dux
no sirve (solo difiere en compras anuladas): lo que falto sale de comparar lo pedido con la boleta.
La app no cierra nada sola: muestra lo que encontro y Tati confirma con "Llego".
"""
import time
import unicodedata
from datetime import datetime, timedelta

import httpx

from app.core.config import get_settings

SUCURSALES = {"san-jorge": {1, 4}, "el-trebol": {2}}
CACHE_SEG = 600
_cache: dict[str, tuple[float, list[dict]]] = {}


def _norm(s: str) -> str:
    s = unicodedata.normalize("NFD", str(s or "")).encode("ascii", "ignore").decode()
    return " ".join(s.upper().replace(",", " ").split())


def mismo_proveedor(nuestro: str, dux: str) -> bool:
    a, b = _norm(nuestro), _norm(dux)
    return bool(a and b) and (a == b or (len(a) >= 4 and a in b) or (len(b) >= 4 and b in a))


def bajar_compras(desde: str, hasta: str) -> list[dict]:
    """Compras de Dux entre dos fechas (AAAA-MM-DD), con renglones. Cache de 10 minutos."""
    clave = f"{desde}|{hasta}"
    hit = _cache.get(clave)
    if hit and time.time() - hit[0] < CACHE_SEG:
        return hit[1]
    s = get_settings()
    url = f"{s.dux_base_url}/v2/compras"
    headers = {"Authorization": f"Bearer {s.dux_token}"}
    todas, offset = [], 0
    with httpx.Client(timeout=60) as cli:
        for _ in range(100):  # tope: 2000 compras
            r = cli.get(url, headers=headers, params={"fecha_desde": desde, "fecha_hasta": hasta,
                                                      "incluir_detalle": "true", "offset": offset, "limit": 20})
            if r.status_code == 429:
                time.sleep(5)
                continue
            r.raise_for_status()
            d = r.json()
            datos = d.get("datos") or []
            todas.extend(datos)
            if not (d.get("paginacion") or {}).get("hay_mas") or not datos:
                break
            offset += len(datos)
            time.sleep(0.4)
    _cache[clave] = (time.time(), todas)
    return todas


def cruzar(pedido: dict, compras: list[dict]) -> dict:
    """Boletas del mismo proveedor y sucursal, del dia antes de mandarlo a 10 dias despues. Varias boletas se suman."""
    mandado = datetime.strptime(pedido["mandado"][:10], "%Y-%m-%d")
    desde = (mandado - timedelta(days=1)).strftime("%Y-%m-%d")
    hasta = (mandado + timedelta(days=10)).strftime("%Y-%m-%d")  # que no se mezcle con el pedido de la semana siguiente
    sucs = SUCURSALES.get(pedido["sucursal"], set())
    boletas = [c for c in compras
               if not c.get("anulada") and c.get("id_sucursal") in sucs and desde <= (c.get("fecha") or "") <= hasta
               and mismo_proveedor(pedido["proveedor"], (c.get("proveedor") or {}).get("razon_social", ""))]
    recibido: dict[str, float] = {}
    for b in boletas:
        for it in b.get("items") or []:
            cod = str(it.get("cod_item") or "").strip()
            recibido[cod] = recibido.get(cod, 0.0) + float(it.get("ctd") or 0)
    faltan, menos, sin_codigo = [], [], []
    if boletas:
        for it in pedido["items"]:
            if not it["sku"]:
                sin_codigo.append(it["id"])
            elif recibido.get(it["sku"], 0) <= 0:
                faltan.append(it["id"])
            elif recibido[it["sku"]] < it["cantidad"] * 0.9:  # 10% de tolerancia por los kilos
                menos.append({"id": it["id"], "vino": recibido[it["sku"]]})
    return {
        "boletas": [{"fecha": b.get("fecha"), "nro": b.get("nro_comprobante"),
                     "total": (b.get("montos") or {}).get("total"), "renglones": len(b.get("items") or [])} for b in boletas],
        "faltan": faltan, "menos": menos, "sin_codigo": sin_codigo,
    }


def boletas_de(pedidos: list[dict]) -> dict:
    """Para la pantalla: {pedido_id: cruce}. Si no hay token de Dux, no hace nada."""
    if not get_settings().dux_token or not pedidos:
        return {"disponible": False, "pedidos": {}}
    desde = min(p["mandado"][:10] for p in pedidos)
    desde = (datetime.strptime(desde, "%Y-%m-%d") - timedelta(days=1)).strftime("%Y-%m-%d")
    compras = bajar_compras(desde, datetime.now().strftime("%Y-%m-%d"))
    return {"disponible": True, "pedidos": {p["id"]: cruzar(p, compras) for p in pedidos}}
