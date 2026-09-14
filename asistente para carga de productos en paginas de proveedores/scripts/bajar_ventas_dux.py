"""Baja las ventas de Dux y las deja resumidas por producto, sucursal y mes.

    python scripts/bajar_ventas_dux.py [meses]        (por defecto 6)

Para que sirve: es el dato que falta para decidir que tamaño de pack comprar.
La cuenta es meses_de_stock = tamaño del pack / venta mensual (criterio C-014 de Tati).
Sin este dato, elegir entre la bolsa de 1 kg y la de 5 kg no se puede resolver solo y
va a revision de Tati: medido el 2026-09-14, eso son 63 de 72 pendientes.

SOLO LEE. Usa GET /v2/facturas y nada mas. No hay ningun POST ni PUT en este archivo.

El resultado queda en datos/ventas_por_producto.json.
"""
from __future__ import annotations

import json
import re
import sys
import time
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path

import httpx

RAIZ = Path(__file__).resolve().parents[1]
ENV = RAIZ.parent / "app web" / ".env"
BASE = "https://erp.duxsoftware.com.ar/WSERP/rest/services"
ID_EMPRESA = 5462  # BUENA VIDA

# Las sucursales en Dux figuran con nombre de persona. El mapeo lo dio Francisco
# el 2026-09-14. OLDIVIA no tiene facturas, por eso no esta.
SUCURSALES = {
    2: "EL TREBOL",
    1: "SAN JORGE",  # CASA CENTRAL TATIANA
    4: "SAN JORGE",  # FRANCISCO GABRIEL CARENA
}

# La API permite 5 llamadas por segundo. Se espacian 250 ms para no rozar el limite:
# un 429 cuesta mas caro que ir un poco mas lento.
ESPERA = 0.25
POR_PAGINA = 50


def leer_token() -> str:
    if not ENV.exists():
        sys.exit(f"No encuentro {ENV}")
    m = re.search(r"(?im)^\s*dux_token\s*=\s*[\"']?([^\"'\n\r ]+)", ENV.read_text(encoding="utf-8", errors="replace"))
    if not m:
        sys.exit("No encuentro dux_token en el .env")
    return m.group(1)


def pedir(cliente: httpx.Client, params: dict) -> dict | None:
    """Un GET, con reintentos. Devuelve None si una pagina no sale despues de insistir.

    El servidor devuelve 400 de vez en cuando sin motivo: el 2026-09-14 corto una bajada
    de 6 meses en el offset 550, y la misma llamada repetida un minuto despues dio 200.
    Por eso se reintenta y, si igual no sale, se saltea esa pagina y se sigue: perder 50
    facturas es mucho mejor que perder toda la descarga.
    """
    for intento in range(6):
        time.sleep(ESPERA)
        try:
            r = cliente.get(f"{BASE}/v2/facturas", params=params, timeout=90.0)
        except httpx.RequestError as e:
            print(f"    red: {str(e)[:60]}, reintento {intento + 1}/6")
            time.sleep(2 * (intento + 1))
            continue
        if r.status_code == 200:
            return r.json()
        if r.status_code == 429:
            espera = float(r.headers.get("Retry-After", 2))
            print(f"    limite alcanzado, espero {espera:g}s")
            time.sleep(espera)
            continue
        if r.status_code in (400, 500, 502, 503, 504):
            print(f"    {r.status_code} en offset {params.get('offset')}, reintento {intento + 1}/6")
            time.sleep(2 * (intento + 1))
            continue
        r.raise_for_status()
    print(f"    NO SALIO el offset {params.get('offset')} despues de 6 intentos, lo salteo")
    return None


def bajar(meses: int) -> dict:
    token = leer_token()
    hasta = date.today()
    desde = hasta - timedelta(days=30 * meses)
    headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}

    # (codigo, sucursal, mes) -> cantidad vendida
    ventas: dict[tuple, float] = defaultdict(float)
    nombres: dict[str, str] = {}
    anuladas = sin_codigo = facturas = 0

    with httpx.Client(headers=headers) as cliente:
        for id_suc, sucursal in SUCURSALES.items():
            base = {
                "id_empresa": ID_EMPRESA,
                "id_sucursal": id_suc,
                "fecha_desde": desde.isoformat(),
                "fecha_hasta": hasta.isoformat(),
                "trae_detalles": "true",
                "limit": POR_PAGINA,
            }
            total = pedir(cliente, {**base, "limit": 1, "offset": 0}).get("paginacion", {}).get("total", 0)
            print(f"  sucursal {id_suc} ({sucursal}): {total} facturas")
            offset = 0
            while offset < total:
                datos = pedir(cliente, {**base, "offset": offset})
                filas = datos.get("datos") or []
                if not filas:
                    break
                for f in filas:
                    facturas += 1
                    if f.get("anulada"):
                        anuladas += 1
                        continue
                    mes = str(f.get("fecha") or "")[:7]
                    for d in f.get("detalles") or []:
                        cod = str(d.get("cod_item") or "").strip()
                        if not cod:
                            sin_codigo += 1
                            continue
                        try:
                            ctd = float(d.get("ctd") or 0)
                        except (TypeError, ValueError):
                            continue
                        ventas[(cod, sucursal, mes)] += ctd
                        if d.get("item"):
                            nombres[cod] = str(d["item"])
                offset += POR_PAGINA
                if offset % 500 == 0:
                    print(f"    {offset}/{total}")

    # se arma el resumen: por producto y sucursal, el promedio mensual
    por_producto: dict[str, dict] = {}
    for (cod, suc, mes), ctd in ventas.items():
        p = por_producto.setdefault(cod, {"nombre": nombres.get(cod, ""), "sucursales": {}})
        s = p["sucursales"].setdefault(suc, {"por_mes": {}, "total": 0.0})
        s["por_mes"][mes] = round(s["por_mes"].get(mes, 0.0) + ctd, 3)
        s["total"] = round(s["total"] + ctd, 3)
    for p in por_producto.values():
        for s in p["sucursales"].values():
            # se promedia sobre los meses en que ESE producto se vendio, no sobre el periodo:
            # un producto que entro hace un mes no tiene que parecer de baja rotacion.
            s["venta_mensual"] = round(s["total"] / max(1, len(s["por_mes"])), 3)
            s["meses_con_venta"] = len(s["por_mes"])

    return {
        "_que_es": "Ventas por producto y sucursal, sacadas de las facturas de Dux. Sirve para "
                   "decidir el tamaño de pack: meses_de_stock = pack / venta_mensual (C-014).",
        "generado_en": date.today().isoformat(),
        "periodo": {"desde": desde.isoformat(), "hasta": hasta.isoformat(), "meses": meses},
        "facturas_leidas": facturas,
        "facturas_anuladas_salteadas": anuladas,
        "renglones_sin_codigo": sin_codigo,
        "productos": por_producto,
    }


if __name__ == "__main__":
    meses = int(sys.argv[1]) if len(sys.argv) > 1 else 6
    print(f"Bajando {meses} meses de ventas de Dux (solo lectura)...")
    arranque = time.time()
    resultado = bajar(meses)
    salida = RAIZ / "datos" / "ventas_por_producto.json"
    salida.write_text(json.dumps(resultado, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\n  facturas leidas   : {resultado['facturas_leidas']}")
    print(f"  anuladas salteadas: {resultado['facturas_anuladas_salteadas']}")
    print(f"  productos distintos: {len(resultado['productos'])}")
    print(f"  tardo             : {time.time() - arranque:.0f}s")
    print(f"  guardado en       : {salida}")
