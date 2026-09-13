# Pendientes para terminal

Lo que el piloto no pudo resolver solo y necesita que alguien meta mano al codigo.
Lo escribe el piloto al final de cada corrida. Se trabaja despues con Claude Code.

Formato por entrada: que paso, que intente, que hace falta.

---

## Abierto

### P-004 - Resolver el product.product de Odoo para poder cargar el carrito

**Que pasa:** `carrito-odoo.js` carga productos equivocados porque manda el ID de la URL
(product.template) y `/shop/cart/update_json` espera el de la variante (product.product).
Verificado el 2026-09-13: 56 items enviados, el carrito quedo con productos que no estaban en
la lista, por $3.992.561. Se vacio.

**Que hace falta:** una forma de obtener el `product.product` de cada producto. Opciones a
probar:
1. Entrar a la ficha del producto y leer el `data-product-id` del boton de agregar, o el
   `input[name=product_id]` del form de `/shop/cart/update`. Es lo que hace la extension
   cuando clickea. Cuesta una carga de pagina por producto.
2. Buscar si Odoo expone el mapeo template -> product en algun JSON del sitio.
3. Guardar el `product.product` en la equivalencia la primera vez que se resuelve, para no
   volver a buscarlo.

**Ademas, arreglar la verificacion de `carrito-odoo.js`** (ver leccion L-008): hoy da OK si la
cantidad sube, sin comparar que producto entro. Tiene que comparar item por item contra la
lista pedida, como hace `carrito-almacen.js` con el codigo.

**Bloquea:** cargar el carrito en Pepino y Consciencia Vegana (los dos Odoo).
Almacen del Celiaco NO esta afectado: su codigo es unico y su verificacion compara por codigo.

---


### P-003 - [RESUELTO 2026-09-13] Equivalencias confirmadas que apuntaban a "sin_match"

**Era:** 10 registros con `estado: "confirmado"` y `sku_proveedor: "sin_match"`. Decian estar
resueltos y no apuntaban a ningun producto. Se detecto al cargar el carrito de Almacen: el
POST salia con `cod=sin_match`.

**Causa:** cuando la IA contesta `nombre: "sin_match"` quiere decir que no encontro nada.
Ese valor se guardaba como si fuera un producto.

**Arreglado en dos partes:**
1. `matcher_store.upsert_equivalence_record` ahora **rechaza** confirmar una equivalencia
   cuyo `producto_proveedor`, `sku_proveedor` o `product_id_proveedor` sea "sin_match",
   "sin match", "ninguno", "none", "null" o "-". Un sku vacio sigue siendo valido: los
   proveedores Odoo no tienen SKU y eso es legitimo.
2. Los 10 existentes pasaron a `pendiente` con `motivo_revision`, para que vuelvan a la cola
   de revision de Tati. **No se borraron.** Registrado en el journal.

**Tests:** `tests/test_sin_match.py`, 6 casos (rechaza producto, rechaza sku, rechaza las 6
variantes de texto, acepta una equivalencia normal, acepta sku vacio si hay producto, y no
valida nada cuando el estado es pendiente). 64 tests pasan en total.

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
