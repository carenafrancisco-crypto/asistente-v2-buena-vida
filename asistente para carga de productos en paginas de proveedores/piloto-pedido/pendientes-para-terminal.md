# Pendientes para terminal

Lo que el piloto no pudo resolver solo y necesita que alguien meta mano al codigo.
Lo escribe el piloto al final de cada corrida. Se trabaja despues con Claude Code.

Formato por entrada: que paso, que intente, que hace falta.

---

## Abierto


### P-002 - [RESUELTO 2026-09-13] El buscador de Almacen del Celiaco

**Era:** las busquedas en Almacen devolvian cero productos.

**Causa real:** no era el sitio, era mi extractor. La URL `/index.php?bus=<termino>` funciona
perfecto (es la misma que usa el adaptador de la extension, `createAlmacenDelCeliacoAdapter`).
Lo que pasa es que **los productos de Almacen no tienen enlaces**: los 557 `<a>` de la grilla
tienen href vacio y el codigo del producto viene en el TEXTO de la pagina, no en el HTML:

```
AGREGAR
COD: 02078
Cookies Sabor Naranja X 200g Delicel
$2,450
Sin Impuestos Nacionales:
$2,024.79
```

Buscar `a[href*="cod="]` daba cero siempre. Hay que parsear el bloque de texto.

**Resuelto en** `piloto-pedido/buscar-almacen.js`. Verificado con busquedas reales
(mandioca, julicroc, carilo, chacabuco, kapac): devuelve codigo, nombre, precio y precio sin
impuestos nacionales, que es el que paga Buena Vida.

**Leccion:** antes de dar por roto un sitio, probar con un termino que se SEPA que existe.
Yo probe con productos que justamente no estaban y confundi "no hay resultados" con
"el buscador no anda".

---



### P-001 - El endpoint de equivalencias no verifica la evidencia, confia en quien llama

**Que pasa:** `assign_manual_equivalence` (`app_local/server.py`) acepta un nombre y una URL
"override" sin chequear nada contra una pagina real. Hoy esa puerta esta pensada para que la
abra Tati a mano, donde la confianza esta justificada. Un piloto autonomo que se auto-evalua
la evidencia puede grabar cualquier cosa.

**Que hace falta:** que el servidor exija, cuando quien llama NO es Tati, o bien un match real
de catalogo (`lookup.found == true`), o bien un campo de evidencia (URL leida + nombre + pack +
precio) que el servidor pueda cotejar antes de escribir. Toca `server.py` y `matcher_store.py`.

**Bloquea:** el punto 5 de la spec (que el piloto confirme equivalencias solo). Hasta que esto
exista, el piloto propone y Tati confirma.

---

## Resuelto

_(se mueven aca con la fecha y el commit que lo arreglo)_
