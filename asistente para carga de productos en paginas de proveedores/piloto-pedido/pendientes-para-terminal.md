# Pendientes para terminal

Lo que el piloto no pudo resolver solo y necesita que alguien meta mano al codigo.
Lo escribe el piloto al final de cada corrida. Se trabaja despues con Claude Code.

Formato por entrada: que paso, que intente, que hace falta.

---

## Abierto

### P-003 - 10 equivalencias confirmadas apuntan a "sin_match"

**Que pasa:** hay 10 registros en `datos/equivalencias_proveedores.json` con
`estado: "confirmado"` y `sku_proveedor: "sin_match"`. Son equivalencias que dicen estar
confirmadas y no apuntan a ningun producto.

Ejemplos (todos de almacendelceliaco):
```
DIMAX GALLETITAS QUESITAS
KAPAC KIDS GALLETAS FRUTILLAS SIN TACC 150G
KETSAL NACHOS SABOR CHILE Y LIMON PICANTE X70G
NATURALRROZ MEDALLONES DE LENTEJAS
NATUZEN ALMIDON DE MAIZ 1KG
NATUZEN HARINA DE ARROZ 1KG
SANA MUNDI REBOZADOR DE GARBANZO Y SEMILLAS   (duplicado)
```

**Como se detecto:** al cargar el carrito, el POST salia con `cod=sin_match`.

**Causa probable:** cuando la IA responde `nombre: "sin_match"` (o sea "no encontre nada"),
ese valor se guardo como si fuera un producto real en vez de dejarlo como no resuelto.

**Que hace falta:**
1. Que `confirm_batch_decisions` y `upsert_equivalence_record` **rechacen** guardar un
   record confirmado cuyo sku/product_id/nombre sea "sin_match", "ninguno", "none" o vacio.
   Ya existe esa lista de valores en `server.py` (se usa para contar `sin_match_ia`), solo
   hay que usarla tambien como validacion al escribir.
2. Limpiar los 10 que ya estan: pasarlos a `pendiente` para que vuelvan a la cola de
   revision, sin borrarlos.

**Bloquea:** que esos 10 productos se puedan cargar nunca. Hoy fallan en silencio.

---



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
