# Lecciones - reglas que valen para todos los proveedores

Se escribe cuando el piloto se equivoca: la regla que hubiera evitado el error.
Si el mismo error aparece 3 veces, no es error de ejecucion, es problema de especificacion.
Escalarlo a Tati en vez de seguir parchando.

Formato: una leccion por bloque. Corto. Si una leccion ya no aplica, borrarla.

---

## L-001 - Confianza alta no es lo mismo que acierto

**Origen:** medido 2026-09-13 sobre las 1229 equivalencias confirmadas.

Caso: `DELICEL PREMEZCLA PARA PAN 500G`. La heuristica puso primero
`PREMEZCLA PARA PAN INTEGRAL X 500g DELICEL` con **0.870 de confianza**. El correcto era
`POLVO PAN X 500 G DELICEL MIX`, que salio 0.360.

**Regla:** nunca grabar una equivalencia porque la confianza sea alta. Grabar solo con
evidencia objetiva (SKU exacto, o ficha abierta con nombre + pack + precio coincidentes).

---

## L-002 - Un token de mas a veces cambia el producto y a veces no

**Origen:** medido 2026-09-13. Se implemento un filtro que descartaba candidatos que agregaban
una variante no pedida. Resultado: rompio 76 casos para arreglar 9 (balance -67).

El proveedor escribe "sin gluten", "vegano", "sin azucar" donde Buena Vida no lo escribe.
Ahi el token de mas NO cambia el producto. Pero "integral" SI lo cambia.

Tokens que rompen casos que hoy andan bien: vegano (7), azucar (6), gluten (6),
chocolate (4), integral (4).

**Regla:** no hay regla de texto que resuelva esto. Es criterio de producto, caso por caso.
Preguntarse: "esta caracteristica hace que sea otro producto, o es solo como lo describe
este proveedor?"

---

## L-003 - El catalogo guardado miente

**Origen:** medido 2026-09-13. 133 de 1229 equivalencias confirmadas (11%) apuntan a productos
que ya no existen en el catalogo aprendido. QTV al 100%, CV Natural 22%, ConscienciaV 16%.

Causa: un scrape parcial piso un catalogo bueno y no aviso.

**Regla:** cuando navegas en vivo, la pagina del proveedor gana sobre el catalogo guardado.
Si el catalogo dice una cosa y la pagina dice otra, la pagina tiene razon. Y anotalo, porque
significa que ese catalogo hay que refrescarlo.

---

## L-004 - Ante duda, no elegir

**Regla:** si hay dos candidatos parecidos y no hay evidencia que los separe, no elijas.
Mandalo a revision de Tati.

Un "no se" que Tati mira cuesta 30 segundos. Un match confiado y equivocado se graba como
verdad y se repite en todos los pedidos siguientes por el escalon 0, sin que nadie lo mire.

---

## L-005 - Nunca copiar el nombre del producto de una salida de pantalla

**Origen:** 2026-09-13. Al grabar equivalencias de Zucchi tome los nombres Buena Vida de una
tabla que los cortaba a 44 caracteres. Quedaron grabados asi:

```
grabado : LA TRANQUILINA MERMELADA CON STEVIA MARACUYA
real    : LA TRANQUILINA MERMELADA CON STEVIA MARACUYA 250G
```

El lookup del escalon 0 compara el nombre normalizado completo. Con el nombre cortado **la
equivalencia no matchea nunca**: el trabajo queda grabado y es como si no existiera.

**Regla:** el `producto_buena_vida` se toma SIEMPRE del Excel del pedido o del registro de
la base, nunca de algo que se imprimio en pantalla con `[:40]` o similar. Antes de grabar en
lote, verificar que el nombre exista tal cual en el pedido.

**Como se detecta:** despues de grabar, volver a correr el conteo de pendientes. Si un item
que acabas de resolver sigue apareciendo como pendiente, el nombre no coincide.

Relacionado: el mismo dia paso algo parecido con la clave de proveedor (se grabo
'CONSCIENCIA VEGANA' -> clave `conscienciavegana` cuando el sistema usa `conscienciav`).
Los dos errores tienen la misma forma: **grabar con una identidad que el lookup no usa**.

---

## L-006 - Probar el buscador con algo que se sepa que existe

**Origen:** 2026-09-13. Di por roto el buscador de Almacen del Celiaco despues de que
"mandioca", "carilo tostadas" y "chacabuco pastas" devolvieran cero. Eran productos que
justamente no estaban. Al buscar "delicel" aparecieron todos.

**Regla:** antes de declarar roto un buscador, probar con un termino que exista con certeza
(una marca que este en el catalogo aprendido del proveedor). Cero resultados no es lo mismo
que buscador roto.

---

## L-007 - NUNCA buscar el nombre del producto por prefijo o parecido

**Origen:** 2026-09-13. Peor version de L-005. Para recuperar el nombre exacto del pedido
use una busqueda por prefijo (`frag[:34]`). Con estos tres items del pedido de Zucchi:

```
EBENEZER ACEITE DE OLIVA AGROECOLOGICO 2LT     <- ya estaba resuelto por Tati
EBENEZER ACEITE DE OLIVA AGROECOLOGICO 1LT
EBENEZER ACEITE DE OLIVA AGROECOLOGICO 500ML
```

los 34 primeros caracteres son iguales en los tres. El prefijo matcheo siempre el primero,
asi que grabe el aceite de 1 litro Y el de 500cc encima del de **2 litros**, que era una
equivalencia `confirmado_por_usuario`. Destrui trabajo de Tati con dos escrituras seguidas.

Se recupero del backup `_backup_2026-09-13/`, que existia justamente por esto.

**Reglas:**
1. El `producto_buena_vida` se escribe **literal**, copiado del Excel o de la base. Nunca
   reconstruido por prefijo, `startswith`, `in`, ni similitud.
2. Antes de grabar en lote, imprimir la lista de pares (bv -> proveedor) y verificar que no
   haya un `bv` repetido. Si un nombre aparece dos veces, hay un bug.
3. Antes de pisar un record existente, mirar su `origen`. Si es `confirmado_por_usuario` o
   `manual_tati`, **no se toca**: eso lo decidio Tati.
4. Backup de `datos/` antes de cualquier sesion de escritura. Hoy salvo el dia.


---

## L-008 - En Odoo, el ID de la URL NO es el ID del carrito

**Origen:** 2026-09-13. Al cargar el carrito de Pepino se mandaron 56 productos usando el
numero que aparece en la URL (`/shop/producto-1544`). Odoo tiene DOS identificadores:

```
product.template   el de la URL y del catalogo
product.product    la variante concreta, que es la que quiere /shop/cart/update_json
```

Al mandar el de template, Odoo cargo **productos distintos**: aparecieron castañas de caju de
22,68 kg ($627.918), arroz yamani de 25 kg, azucar negra de 5 kg y otros que nunca se pidieron.
El carrito quedo con $3.992.561 de mercaderia equivocada.

**Y la verificacion no lo detecto**, que es lo mas grave. El chequeo era:

```
if (quantity > 0) -> OK
```

El carrito efectivamente sumaba algo, asi que decia OK. Nunca comparaba **que producto** habia
quedado adentro.

Se detecto mirando el carrito en la web con los ojos, no por los logs.

**Reglas:**
1. Despues de cargar, comparar el carrito final **item por item** contra la lista pedida:
   mismo identificador y misma cantidad. Que el total suba no prueba nada.
2. Antes de usar un identificador para cargar, confirmar que sea el que espera ESE endpoint.
   En Odoo hay que resolver el `product.product` (por ejemplo leyendo el `data-product-id`
   del boton de agregar en la ficha del producto, no el numero de la URL).
3. El carrito de Almacen no tuvo este problema porque su codigo es unico y la verificacion
   compara por codigo. Esa es la forma correcta.

**Como se arregla un carrito mal cargado:** `/shop/cart/update_json` con `set_qty: 0` por cada
`data-product-id` de la pagina del carrito. Probado, deja el carrito en 0.

**RESUELTO el mismo dia.** El ID bueno esta en la ficha del producto, en
`input[name="product_id"]`, que es lo que manda el formulario de agregar al carrito. El de la
URL es `product_template_id`. Medido sobre 45 productos de Pepino: **en 28 los dos numeros son
distintos**, o sea que mas de la mitad se cargaba mal. Ejemplos:

```
la url dice 2513  ->  el carrito quiere 2502   Arandanos Ocean Spray
la url dice 3657  ->  el carrito quiere 3603   Avena instantanea 30kg
la url dice 3245  ->  el carrito quiere 3216   Pelon x 1kg
```

Cuidado con la trampa que casi me hace descartar la teoria: probe con el producto 1544 y
funciono, porque en ESE los dos numeros coinciden por casualidad. Un solo caso que anda no
prueba nada cuando la falla es intermitente.

Herramienta: `resolver-id-odoo.js`. Ademas compara el nombre de la ficha con el guardado en la
equivalencia, asi que de paso detecta equivalencias podridas.

