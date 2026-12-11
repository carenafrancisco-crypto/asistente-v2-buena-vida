"""Corre las frases de prueba contra DeepSeek real y dice cuales no salen como la tabla del diseno.

    python probar_ia.py   (clave DEEP_SEEK_KEY en .env o en la carpeta turnero/telegram/.env del sandbox)
Cada frase cuesta menos de un centavo de dolar.
"""
import asyncio
import os
import sys
import unicodedata
from datetime import date
from pathlib import Path

import httpx
from dotenv import load_dotenv

from ia import IAError, entender

HOY = date(2026, 12, 11)  # viernes
ULTIMO = [{"lista": "retiros", "sucursal": "san-jorge", "texto": "2 Yogur griego"}]
ULTIMO_2 = [{"lista": "retiros", "sucursal": "san-jorge", "texto": "2 Yogur griego"},
            {"lista": "faltantes", "sucursal": "el-trebol", "texto": "avena"}]


def R(tipo, producto, cantidad=None, sucursal=None, fecha=""):
    return {"tipo": tipo, "producto": producto, "cantidad": cantidad, "sucursal": sucursal, "fecha": fecha}


# (frase, lo ultimo anotado, accion, renglones esperados | cambio esperado | tipo)
# producto: alcanza con que el esperado este dentro de lo que devuelve (sin tildes ni mayusculas).
FRASES = [
    # 16 frases reales dichas a Alexa (servidor, 11/12), tal cual quedaron
    ("falta prueba de alexa", None, "anotar", [R("faltante", "prueba de alexa")]),
    ("falta avena de prueba", None, "anotar", [R("faltante", "avena")]),
    ("para el trebol no queda miel de prueba", None, "anotar", [R("faltante", "miel", sucursal="el-trebol")]),
    ("hay que pagar la luz de prueba", None, "anotar", [R("pago", "luz")]),
    ("hay que comprar bolsas de prueba", None, "anotar", [R("compra", "bolsas")]),
    ("pagar la luz", None, "anotar", [R("pago", "luz")]),
    ("falta avena", None, "anotar", [R("faltante", "avena")]),
    ("falta preservativo", None, "anotar", [R("faltante", "preservativo")]),
    ("para el trebol no queda miel", None, "anotar", [R("faltante", "miel", sucursal="el-trebol")]),
    ("san jorge poroto a duki", None, "anotar", [R("faltante", "poroto a duki", sucursal="san-jorge")]),
    ("falta por otro a duki", None, "anotar", [R("faltante", "duki")]),
    ("falta por otro a duki en el trébol", None, "anotar", [R("faltante", "duki", sucursal="el-trebol")]),
    ("falta avena prueba", None, "anotar", [R("faltante", "avena")]),
    ("para san jorge falta poroto prueba", None, "anotar", [R("faltante", "poroto", sucursal="san-jorge")]),
    ("para san jorge falta prueba", None, "anotar", [R("faltante", "prueba", sucursal="san-jorge")]),
    ("falta mantequilla de totora", None, "anotar", [R("faltante", "mantequilla")]),
    # las 2 de Francisco (11/12)
    ("me llevé algo", None, "incompleto", "retiro"),
    ("me llevé 2 yogures griegos y una tarta de verdura, ah y en el trebol falta avena", None, "anotar",
     [R("retiro", "yogur", "2"), R("retiro", "tarta de verdura", "1"), R("faltante", "avena", sucursal="el-trebol")]),
    # tabla del diseno
    ("me llevé 2 yogures", None, "anotar", [R("retiro", "yogur", "2")]),
    ("me llevé mercadería", None, "incompleto", "retiro"),
    ("me llevé 2 yogures y falta avena", None, "anotar", [R("retiro", "yogur", "2"), R("faltante", "avena")]),
    ("me llevé yogur", None, "anotar", [R("retiro", "yogur")]),
    ("ayer me llevé 2 budines", None, "anotar", [R("retiro", "budin", "2", fecha="2026-12-10")]),
    ("se vencieron 3 yogures en San Jorge", None, "anotar", [R("vencido", "yogur", "3", "san-jorge")]),
    ("comprar bolsas", None, "anotar", [R("compra", "bolsas")]),
    ("hola", None, "saludo", None),
    ("no, eran 3", ULTIMO, "corregir", {"renglon": 1, "cantidad": "3"}),
    ("borrá lo último", ULTIMO, "borrar", None),
    # variantes con faltas, abreviaturas y mezclas
    ("me yeve 2 alfajores", None, "anotar", [R("retiro", "alfajor", "2")]),
    ("nos llevamos 1kg de almendras del trebol", None, "anotar", [R("retiro", "almendra", "1 kg", "el-trebol")]),
    ("saque 3 barritas de cereal para casa", None, "anotar", [R("retiro", "barrita", "3")]),
    ("se vencio el tofu", None, "anotar", [R("vencido", "tofu")]),
    ("tire 2 leches de almendras vencidas", None, "anotar", [R("vencido", "leche", "2")]),
    ("se pudrieron las bananas en el trebol", None, "anotar", [R("vencido", "banana", sucursal="el-trebol")]),
    ("se acabo la yerba en sanjorge", None, "anotar", [R("faltante", "yerba", sucursal="san-jorge")]),
    ("hay q llamar al plomero", None, "anotar", [R("tarea", "plomero")]),
    ("el martes me lleve medio kilo de mani", None, "anotar", [R("retiro", "mani", "500 g", fecha="2026-12-08")]),
    ("anteayer se vencieron 4 yogures", None, "anotar", [R("vencido", "yogur", "4", fecha="2026-12-09")]),
    ("me lleve una docena de huevos", None, "anotar", [R("retiro", "huevo", "12")]),
    ("era del trebol", ULTIMO, "corregir", {"renglon": 1, "sucursal": "el-trebol"}),
    ("no era yogur, era kefir", ULTIMO, "corregir", {"renglon": 1, "producto": "kefir"}),
    ("la avena era para san jorge", ULTIMO_2, "corregir", {"renglon": 2, "sucursal": "san-jorge"}),
    ("gracias!", None, "saludo", None),
    ("cuanto hay de almendras en san jorge?", None, "no_entiendo", None),
]


def _n(s):
    s = unicodedata.normalize("NFKD", str(s or "")).encode("ascii", "ignore").decode().lower()
    return " ".join(s.split())


def _cantidad_igual(esperada, dada):
    if esperada is None:
        return dada in (None, "1")  # sin cantidad: el bot pone 1
    return _n(esperada).replace(" ", "") == _n(dada).replace(" ", "").replace("gr", "g").replace("gramos", "g")


def revisar(frase, accion, esperado, r) -> list[str]:
    errores = []
    if r["accion"] != accion:
        return [f"accion {r['accion']} (esperaba {accion})"]
    if accion == "anotar":
        if len(r["renglones"]) != len(esperado):
            return [f"{len(r['renglones'])} renglones (esperaba {len(esperado)}): {r['renglones']}"]
        for e, d in zip(esperado, r["renglones"]):
            if e["tipo"] != d["tipo"]:
                errores.append(f"tipo {d['tipo']} (esperaba {e['tipo']})")
            if _n(e["producto"]) not in _n(d["producto"]):
                errores.append(f"producto {d['producto']!r} (esperaba que diga {e['producto']!r})")
            if not _cantidad_igual(e["cantidad"], d["cantidad"]):
                errores.append(f"cantidad {d['cantidad']!r} (esperaba {e['cantidad']!r})")
            if e["sucursal"] != d["sucursal"]:
                errores.append(f"sucursal {d['sucursal']} (esperaba {e['sucursal']})")
            if e["fecha"] != d["fecha"]:
                errores.append(f"fecha {d['fecha']!r} (esperaba {e['fecha']!r})")
    elif accion == "corregir":
        for k, v in esperado.items():
            dado = r["cambio"].get(k)
            if (k == "cantidad" and not _cantidad_igual(v, dado)) or (k != "cantidad" and _n(v) not in _n(dado)):
                errores.append(f"cambio {k}={dado!r} (esperaba {v!r})")
    elif accion == "incompleto" and r["tipo"] != esperado:
        errores.append(f"tipo {r['tipo']} (esperaba {esperado})")
    return errores


async def main():
    load_dotenv()
    for carpeta in Path(__file__).resolve().parents:  # la clave del Turnero, sin copiarla
        if (carpeta / "turnero" / "telegram" / ".env").exists():
            load_dotenv(carpeta / "turnero" / "telegram" / ".env")
            break
    clave = os.getenv("DEEP_SEEK_KEY", "")
    malas = 0
    async with httpx.AsyncClient() as cliente:
        for frase, ultimo, accion, esperado in FRASES:
            try:
                r = await entender(frase, HOY, ultimo, cliente, clave)
                errores = revisar(frase, accion, esperado, r)
            except IAError as exc:
                errores = [f"IAError: {exc}"]
            malas += bool(errores)
            print(("MAL " if errores else "ok  ") + frase + ("\n     " + "; ".join(errores) if errores else ""))
    print(f"\n{len(FRASES) - malas}/{len(FRASES)} bien")
    sys.exit(1 if malas else 0)


if __name__ == "__main__":
    asyncio.run(main())
