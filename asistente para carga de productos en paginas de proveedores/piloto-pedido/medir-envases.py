# -*- coding: utf-8 -*-
"""Cuenta, proveedor por proveedor, si se puede leer el tamano del envase del nombre.

    python medir-envases.py

Es de solo lectura y tarda segundos. Dice de antemano si un proveedor se puede cargar
solo o si la mayoria de sus lineas van a terminar en el informe para Tati.

Las tres columnas que importan:
    CAJA DE N   el proveedor lo vende en caja: hay que dividir. Aca esta el error caro.
    PESO/VOL    se vende por kilo o litro: se divide por el tamano.
    NO SE LEE   no se puede saber del nombre: se carga como unidades sueltas y se avisa.

El 2026-09-15 esta cuenta, corrida sobre Consciencia Vegana, mostro que 136 de 169
equivalencias tenian el tamano GUARDADO en null aunque el nombre lo dijera. Por eso
tambien se compara lo guardado contra lo que se lee ahora.
"""
import io
import json
import os
import sys
import collections

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.join(AQUI, "..")
sys.path.insert(0, os.path.join(RAIZ, "app_local"))
from matcher_store import package_size_from_title  # noqa: E402

eq = json.load(io.open(os.path.join(RAIZ, "datos", "equivalencias_proveedores.json"), encoding="utf-8"))["equivalencias"]

por_prov = collections.defaultdict(list)
for x in eq:
    por_prov[x.get("proveedor_key")].append(x)

print()
print(f"{'proveedor':22} {'confirm':>7} {'caja de N':>10} {'peso/vol':>9} {'no se lee':>10} {'guardado NULL':>14}")
print("-" * 78)
for prov in sorted(por_prov, key=lambda p: -len(por_prov[p])):
    filas = [x for x in por_prov[prov] if x.get("estado") == "confirmado"]
    if not filas:
        print(f"{str(prov):22} {0:>7}   (ninguna equivalencia confirmada)")
        continue
    caja = peso = nose = nulo = 0
    ejemplos = []
    for x in filas:
        pk = package_size_from_title(x.get("producto_proveedor") or "")
        if not x.get("package_size"):
            nulo += 1
        if not pk:
            nose += 1
            if len(ejemplos) < 3:
                ejemplos.append(str(x.get("producto_proveedor"))[:46])
        elif pk.get("family") == "unidad":
            caja += 1
        else:
            peso += 1
    n = len(filas)
    print(f"{str(prov):22} {n:>7} {caja:>10} {peso:>9} {nose:>10} {nulo:>14}")
    if ejemplos:
        for e in ejemplos:
            print(f"{'':22} sin tamano legible: {e}")
print()
