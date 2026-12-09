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


---

## L-009 - La cantidad del pedido puede venir en kilos, no en paquetes

**Origen:** 2026-09-14, corrida real. Error de plata, el mas grave hasta ahora.

El Excel pedia `HARINA DE ALMENDRAS CON PIEL` con cantidad `{"valor": 150, "unidad": "kg"}`.
Se cargaron **150 unidades** de la bolsa de 25 kg: 3.750 kg. Lo correcto eran 6 bolsas.
Lo mismo con avena (30 kg pedidos, 30 bolsas de 30 kg cargadas = 900 kg).

Cuando `cantidad.unidad` esta vacia, el numero ES la cantidad de paquetes. Cuando trae
`kg` / `l`, es una cantidad FISICA y hay que dividirla por el tamaño del pack:

```
paquetes = ceil(cantidad_fisica / package_size_from_title(nombre_proveedor).value)
```

`resolved_requested_amount()` en `app_local/server.py` ya hace esto. El error fue armar
el archivo de carga leyendo `cantidad.valor` directo y saltearse esa funcion.

**Regla:** nunca usar `cantidad.valor` como cantidad de paquetes sin mirar `cantidad.unidad`.
Antes de cargar, revisar el total fisico de cada linea: si da mas de 25 kg, mirarlo.

---

## L-010 - El carrito de Odoo no se puede leer con fetch

**Origen:** 2026-09-14. La verificacion decia que estaba todo bien sin mirar nada.

`fetch('/shop/cart')` devuelve la cascara de la pagina: Odoo dibuja las filas con
JavaScript despues. El lector encontraba 15 productos de 47 y nadie se dio cuenta, porque
el contador de unidades (`.my_cart_quantity`) SI viene en el HTML y parecia coherente.

**Regla:** para leer un carrito hay que navegar de verdad (`Page.navigate`) y leer el DOM
ya dibujado. Si un lector devuelve muchos menos items de los que cargaste, no asumas que
el carrito perdio cosas: primero desconfia del lector.

Lo mismo pasa en WooCommerce (era el pendiente P-006).

---

## L-011 - Subir una cantidad con set_qty puede dejarte en cero

**Origen:** 2026-09-14, al corregir las cantidades de L-009.

Se uso `set_qty` para subir Quinoa Blanca de 5 a 6. No habia stock para 6, y Odoo no dejo
la linea en 5: la puso en **0**. Se perdieron 6 lineas que ya estaban bien cargadas, y al
intentar devolverlas a su valor anterior tampoco entraron, porque ya no habia stock.

**Regla:** `set_qty` sirve para BAJAR una cantidad o para borrar (cero). Para SUBIR, mirar
primero el stock, o subir con `add_qty` de a poco. Y nunca corregir una cantidad sin
guardar antes cuanto habia, porque un fallo te deja peor que como estabas.

---

## L-012 - La rotacion decide, no el precio por kilo

**Origen:** Francisco, 2026-09-14, explicando por que tantas decisiones tienen que ir a Tati.

La pregunta no es "cual pack conviene por kilo". Es **"en cuanto tiempo lo vendo"**.

```
meses_de_stock = tamaño del pack / venta mensual del producto
```

- Ciruelas pasas, se venden varios kg por mes, el pedido pide 2 kg y hay caja de 5:
  **se compra la de 5**. El mes que viene se vende el resto y sale mas barato el kilo.
- Algo que vende 300 g por mes, hay de 500 g y de 5 kg:
  **va la de 500 g**, aunque el kilo salga la mitad. 5 kg son mas de un año de stock.

Los dos casos tienen la MISMA forma ("el pack grande sale mas barato por kilo") y la
decision es opuesta. Por eso ninguna regla de precio ni de tamaño lo resuelve solo.

En verano se achica todo lo que se pone feo (polillas, gorgojos, heladera). Ver C-001.

**Regla mientras no haya datos de venta:** cuando haya que elegir entre dos tamaños del
mismo producto y no se sepa la rotacion, **no elegir**: va a revision de Tati. Medido el
2026-09-14: de 72 productos pendientes, 63 son exactamente esto.

**Lo que destraba esto de verdad** no es un criterio mejor, es el dato: ventas por producto
y por sucursal. Ver P-010.

---

## L-013 - La rotacion resuelve el TAMAÑO, no la IDENTIDAD

**Origen:** 2026-09-14, despues de bajar 6 meses de ventas de Dux.

Yo dije que con el dato de ventas se resolvian solos 63 de los 72 productos que esperan a
Tati. **Era falso.** Se resolvian cero.

El dato de rotacion contesta "que tamaño compro":

```
ENTRE NUTS BARRA PROTEICA CHOCO MANI   (vende 7,5 por mes)
   Barritas de Mani y Chocolate blanco x 50grs x 12    0,1 meses de stock
   Barritas de Mani y Chocolate semiamargo x 50grs     0,1 meses de stock
```

Las dos dan lo mismo, porque la pregunta no era el tamaño: era **cual de los dos sabores**.
Eso la rotacion no lo sabe y no lo va a saber nunca.

Medido sobre los 72 pendientes: **ninguno es una decision de tamaño**. Son todos de
identidad (que sabor, que marca, que calibre, light o comun).

**Regla:** antes de prometer que un dato nuevo resuelve un pendiente, mirar de que tipo es
el pendiente. Dos preguntas distintas:

- *que tamaño compro* -> la resuelve la rotacion (C-014)
- *cual de estos productos es* -> la resuelve Tati, o una busqueda mejor

**Donde si sirve la rotacion:** en las decisiones de tamaño que hoy toma el piloto solo con
la regla "va el mas chico". El 2026-09-14 fueron 19; de esas, 4 tenian venta conocida y las
4 estaban bien. O sea que el dato todavia no corrigio nada, pero de ahora en mas cada
eleccion de tamaño se puede verificar en vez de adivinar.

**Cruce con las ventas:** por nombre normalizado cruzan 1257 productos, por `cod_item`
1058. Conviene probar los dos: primero el codigo, y el nombre como respaldo.

---

## L-014 - Si una marca entera no aparece, el problema es la marca, no el producto

**Origen:** 2026-09-14. Se le hicieron a Tati 11 preguntas que eran una sola.

Se preguntaron uno por uno 11 productos Folivora que no aparecian en Consciencia Vegana.
La respuesta fue la misma 11 veces: *"la marca FOLIVORA la trabaja QTV, no Consciencia
Vegana, fue un error mio al designar proveedor de esa marca"*.

**Regla:** antes de armar la lista de preguntas, agrupar por marca (la primera palabra del
nombre Buena Vida). Si NINGUN producto de una marca aparece en ese proveedor, preguntar
una sola vez por la marca: *"no encontre nada de FOLIVORA en Consciencia Vegana, la
trabajan ellos?"*. Once preguntas cansan y es la misma pregunta.

Ver C-016.

---

## L-015 - "No hay" es de hoy, no para siempre

**Origen:** 2026-09-14, Tati, sin que nadie se lo preguntara.

> *"CUANDO EN UN PEDIDO BUSCAS UN PRODUCTO Y NO HAY, ESO NO LO MEMORICES PARA SIEMPRE,
> PORQUE QUIZAS EL PROVEEDOR RENUEVA SU STOCK EL PROXIMO MES Y VUELVE A TENER"*

Que el proveedor no lo tenga hoy no dice nada del mes que viene. Un "no hay" va al informe
de la corrida y nada mas: **nunca** a equivalencias como estado permanente, ni a la lista
de rechazos, ni a un "no pedir mas".

Es lo contrario de un producto discontinuado (C-012), donde Tati lo deshabilita en Dux y
ahi si se deja de pedir. La diferencia la marca ella, no el proveedor.

Ver C-015.

---

## L-016 - "9 alfajores" NO es "9 cajas de 12 alfajores"

**Origen:** 2026-09-14. El error mas caro del dia. Dejo el carrito de Consciencia Vegana
El Trebol en **9 millones de pesos**.

Cuando `cantidad.unidad` viene vacia, el numero son UNIDADES DEL PRODUCTO, no packs del
proveedor. Si el producto del proveedor es "Caja x12 alfajores", hay que dividir:

```
packs = piso(unidades_pedidas / unidades_por_pack)
        + 1 si lo que sobra es >= 60% del pack   (criterio C-013 de Tati)
```

Se cargaron 12 cajas de 12 cuando Tati pedia 12 unidades: 144 en vez de 12. **110 lineas
asi** entre los 4 pedidos.

Lo peor: Tati lo habia escrito dos veces antes de que pasara.
- En C-011: *"faltaban 7 unidades de cubanitos y el asistente en lugar de cargar 1 caja de
  10 cubanitos cargo 7 cajas"*.
- En la pregunta 22: *"tendrias que pedir 1 unidad, ya que la unidad trae 12 barritas"*.

**Regla:** antes de cargar, leer del nombre del proveedor cuantas unidades trae el pack
(`Caja x12`, `x 10u`, `x12 barritas`, `Display x 12`) y dividir. Si el nombre no lo dice,
el pack es 1.

---

## L-017 - Mirar el carrito con los ojos, no solo parsearlo

**Origen:** 2026-09-14. Horas de codigo no encontraron lo que una foto mostro en dos minutos.

El lector del carrito sacaba nombre y cantidad. Nunca miro el PRECIO ni el TOTAL. Por eso
un carrito de 9 millones paso como normal: todas las verificaciones daban bien, porque
verificaban lo que el codigo sabia mirar.

Al sacar una captura y mirarla, el error salto solo: "Caja x12 alfajores - CHOCOLATE" x9,
con la foto de la caja al lado.

**Regla:** al terminar de cargar, sacar una foto del carrito (`foto-carrito.js`) y MIRARLA.
Leer el total y las 10 lineas mas caras. Un numero que no cierra se ve; en una lista de
nombres y cantidades, no.

Y correr `gasto_excesivo()` con el total. Estaba escrito ese mismo dia y no se llamo ni
una vez.

---

## L-018 - El proveedor puede tener cantidad minima por producto

**Origen:** 2026-09-14, Pepino San Jorge.

Tati pedia 1 mermelada Beepure y el carrito quedaba en 3. No era un error de cantidad: al
intentar bajarlo, Pepino contesto *"Mermelada de Arandanos x 450grs tiene una cantidad
minima de 3. La cantidad fue ajustada de 1 a 3"*.

El dato viene en el aviso de la respuesta y nadie lo leia.

**Regla:** si la respuesta trae un aviso de cantidad minima, NO es un fallo: la cantidad
quedo ajustada por el proveedor. Va al informe para que Tati lo sepa antes de comprar,
porque le cambia el costo.

---

## L-019 - Dos productos del pedido apuntando al mismo producto del proveedor

**Origen:** 2026-09-14, Pepino San Jorge.

"DURAZNO MEDALLON" y "DURAZNO PELON" apuntaban los dos a "Pelon x 1kg". Tati pedia 1 kg de
cada uno y se llevaba 2 kg de pelon y 0 de medallon. Pepino vende los dos productos por
separado: "Durazno Medallon x 1kg" (1457) y "Pelon x 1kg" (3245).

La equivalencia mala era `confirmado_por_usuario`, asi que NO se pisa (leccion L-007): se
arreglo el carrito y se le avisa a Tati.

**Regla:** es un chequeo de un segundo y hay que hacerlo siempre. Si dos productos
distintos del pedido resuelven al MISMO producto del proveedor, una de las dos
equivalencias esta mal. Salvo que sean el mismo producto escrito de dos formas, que pasa.

---

## L-020 - Cargar dos veces el mismo producto lo DUPLICA

**Origen:** 2026-09-14. Todo el carrito habia quedado al doble.

`/shop/cart/update_json` con `add_qty` **suma** a lo que ya hay. Durante la corrida se
cargo en varias pasadas (la tanda inicial, el rescate de los que fallaron, los que contesto
Tati) y varios productos entraron en mas de una. Pidio 8, quedaron 16. Pidio 1, quedaron 2.

**Regla:** despues de todas las pasadas, NO confiar en la suma. Recalcular desde el pedido
cuanto tiene que haber de cada producto del proveedor, **sumando todas las lineas del
pedido que apuntan a ese mismo producto**, y fijar la cantidad con `set_qty`.

La cuenta se hace por producto del PROVEEDOR, no por linea del pedido: dos productos
distintos de Buena Vida pueden ir al mismo producto del proveedor (a veces bien, porque
Dux lo tiene cargado dos veces; a veces mal, ver L-019). En los dos casos lo que va al
carrito es la suma.

**Y la unica forma de estar seguro es mirar.** Este error sobrevivio a todas las
verificaciones automaticas porque cada pasada, por separado, cargaba bien.

---

## L-021 - Si no hay lo que pediste, llevate lo que hay

**Origen:** 2026-09-14. El error mas caro en confianza de todo el dia.

El pedido pedia 4,5 kg de arandanos Ocean Spray. Pepino tenia 4. Ya estaban cargados, 4 en
el carrito. El piloto quiso ajustar a 5 con `set_qty`, Pepino no pudo darle 5, y **dejo la
linea en CERO**. Se perdieron los 4 kg que si estaban.

Francisco: *"un error garrafal pudiendo haber pedido lo que se podia"*.

Un empleado se lleva los 4 y avisa que faltaba medio kilo. Nunca vuelve con las manos vacias
porque no habia el total.

**Reglas:**

1. **Nunca dejar una linea en cero por no poder tener la cantidad completa.** Cargar lo que
   haya y anotar la diferencia en el informe.
2. **Antes de subir una cantidad ya cargada, medir el riesgo contra la ganancia.** Subir de
   4 a 5 arriesga 4 kg para ganar 1. No se hace. Si la diferencia es chica, se deja.
3. Si hay que subir igual, primero mirar el stock. Y si falla, reintentar con el valor
   anterior INMEDIATAMENTE, antes de que otro se lleve las unidades.

**Lo que hace que esta leccion importe mas que las otras:** el error de fondo no fue de
codigo. `set_qty` hizo lo que se le pidio. Lo que falto fue **pensar que pasaba si salia
mal**. La misma falta de razonamiento estuvo atras de casi todo lo del 14/09.

Y despues se informo como "se quedaron sin stock", que era falso: los habia cargado y los
borro el piloto. **Antes de escribir un motivo en un informe, comprobarlo.**

---

## L-022 - Lo que "falta" se mide por id, nunca por nombre

**Origen:** 2026-09-15. El mismo error dos veces en la misma manana.

Para saber que faltaba en el carrito se comparaban NOMBRES. El proveedor le habia cambiado
el nombre a varios productos ya cargados ("Semillas de Chia x 1kg x 1u" paso a "Semillas de
Chia x 1kg"), asi que figuraban como faltantes y se cargaron de nuevo. Con `add_qty` eso
suma: **12 productos quedaron al doble** (chia 7 -> 14, tutucas 15 -> 30).

Despues, armando la misma lista para Pepino El Trebol pero comparando por `product_id` del
carrito: de 28 "faltantes", **14 ya estaban**, con la misma cantidad en 13 de los 14.

El nombre es del proveedor y lo cambia cuando quiere. El id no.

**Regla: la unica clave para decidir si algo esta en el carrito es el `product.product` id.**
El nombre sirve para mostrar y para chequear que no entro otra cosa, nunca para decidir.

---

## L-023 - El carrito se deja como dice una lista escrita antes, y se corre dos veces

**Origen:** 2026-09-15, despues de L-021 y L-022.

Cargar es peligroso porque no es repetible: `add_qty` suma, y si algo se corta en el medio
no se sabe donde quedo. La forma de sacarle el filo es no cargar sino **dejar el carrito
igual a una lista escrita de antemano**: una fila por id, con la cantidad que tiene que
haber. Se lee el carrito, se compara, y se toca solo lo que difiere.

Asi, correrlo de nuevo no hace dano: si ya esta bien, no hay nada que tocar.

**El chequeo que hace que esto valga: correrlo DOS VECES. La segunda tiene que decir cero
diferencias.** Si no dice cero, algo no es repetible y aparece en dos minutos, en vez de
aparecer cuando Tati mira el carrito. Medido en Pepino El Trebol: 15 diferencias la primera
pasada, 9 la segunda (las sin stock), cero la tercera.

**Lo que rompe la convergencia y hay que tratar aparte:** las cantidades que manda el
proveedor y no nosotros.

- No hay stock para lo pedido -> entra lo que hay.
- No hay NADA -> entra cero.
- El proveedor impone un minimo de compra -> entra el minimo.

En los tres casos se anota como `aceptado` en la lista y no se vuelve a pelear. Si no, cada
corrida lo reintenta y la lista nunca da igual al carrito, que es justo la senal que avisa
si algo quedo mal. Esto **no** se guarda como que el producto no existe: el mes que viene
puede volver a haber (C-015).

---

## L-024 - La foto no alcanza para mirar un carrito largo

**Origen:** 2026-09-15.

`window.scrollTo` no mueve la pagina del carrito de Odoo. Las tres fotos de Pepino El Trebol
salieron **identicas**: se miraron 22 lineas de 68 creyendo que se habian mirado todas.
Arreglado sacando la foto con `clip` + `captureBeyondViewport` en vez de scrollear.

Pero aun arreglado, la pagina solo pinta las primeras lineas. **Una foto sirve para el total,
para la cuenta de arriba a la derecha y para las primeras lineas. No sirve como chequeo
completo de un carrito de 68 lineas.**

Lo que si alcanza: leer el DOM con los precios. El lector ahora saca de cada fila el
subtotal (`div[name="website_sale_cart_line_price"]`) y la suma de las 68 lineas dio
$1.508.473, **el mismo total que muestra la pantalla**. Eso es lo que prueba que se leyo
todo el carrito y no un pedazo.

Y de yapa: el input de cantidad trae `data-max`, que es el stock que el proveedor dice que
tiene. Se puede saber que no va a alcanzar ANTES de pedirlo.

---

## L-025 - Un 403 en la ficha se confirma en las dos cuentas

**Origen:** 2026-09-15.

De 42 productos a recuperar en Pepino El Trebol, 14 daban 403 al abrir la ficha. Un 403
puede ser el producto (no publicado) o la cuenta (no habilitada para esa sucursal), y decir
"no hay" cuando en realidad es un problema de cuenta es mentirle a Tati.

Se comprobo abriendo los mismos productos con la cuenta de San Jorge: **daban 403 tambien**.
Entonces es del producto, y "no hay" es verdad.

**Regla: antes de escribir "no hay" por un 403, probarlo con la otra sucursal.** Vale para
cualquier motivo que vaya a un informe (L-021).

## L-030 a L-033 - Primera carga real de Zucchi (2026-10-30)

- L-030: Un numero pelado en el pedido son paquetes DE BUENA VIDA. "MIX TROPICALISIMO X100" pedia 10
  (= 1 kg) y se cargaron 10 bolsas de 1 kg. Si lo de Buena Vida es fraccionado (la bolsa del
  proveedor es 2x o mas), se pasa a kilos. Si es un envasado de otro tamano, va por unidad.
- L-031: "x 10 sobres", "x2u" puede ser el CONTENIDO de un paquete, no una caja. Si el nombre de
  Buena Vida dice lo mismo, el numero son paquetes (milanesas x2u se pedian a la mitad).
- L-032: La Store API devuelve nombres con &#8220; y los guardados viejos tienen mojibake (â€œ):
  comparar nombres sin decodificar dio 32 "entro OTRO producto" falsos. Comparar por id primero.
- L-033: La foto del carrito destapo los tres errores en un minuto; los numeros del script no.
  Total de la prueba: $1.169.000 -> $951.112 despues de arreglar.

## L-034 a L-036 - Almacen aprendido y probado (2026-10-30)

- L-034: La equivalencia apunta al producto SUELTO. Si existe suelto y en caja, cual se pide lo
  decide la cantidad (C-013), no la equivalencia. Amadda apuntaba a la caja de 12 y se pedian 6.
- L-035: 38 equivalencias "confirmadas" de Almacen apuntaban a codigos que ya no existen y 13 al
  nombre de la tienda. Antes de cargar, cruzar cada codigo contra la web bajada ese dia.
- L-036: Almacen: la lista completa sale de galeria.php (menu=1, 138 paginas de 15). El tope de 5
  por producto es solo de la pantalla: add_carrito.php acepta mas (prueba real: 12 y 13 entraron).
  Total del pedido ET del 3/10: $1.323.010 con IVA, sin cajas infladas: era un pedido grande.

## L-037 (2026-11-02) Si esta en el pedido y en la web, se carga. No se pregunta.
Tati: "hace el carrito en base a los pedidos, si en el pedido estan, agregalos al carrito! no entiendo porque me lo preguntas".
El piloto encontro en la web dos productos del pedido (granola Integra 700 g, barras proteicas) y pregunto en vez de cargarlos.
Regla: todo lo que va a "revisar" se busca en la web en vivo ANTES de entregar el carrito; si esta, se carga y se graba
la equivalencia (aprender-proveedor.py). A Tati se le informa solo lo que de verdad no se consigue.
Tambien: el aviso "no pude leer el envase" en barras/displays (10U, 12U) cargo cajas en vez de barras (CV $1.238.446).
Antes de entregar, mirar el total (C-011) y las lineas caras.

## L-038 (2026-11-02) Si el nombre no dice el envase, mirar la ficha antes de cargar
"Cubanito Pasta de Mani Proteico" (Bensor 14116) no dice que es caja de 10: el aviso "no pude leer el envase"
cargo 10 cajas por 10 cubanitos. Lo corrigio Tati. Ahora el tamano queda en package_size de la equivalencia con
"confirmado_por" y preparar-pedido.py lo usa. Regla: todo aviso "no pude leer el envase" con cantidad > 2 se abre
la ficha y se mira antes de entregar el carrito.

## L-039 (2026-11-09) Pepino: "x 50grs x 12u" son cajas, y el armado no lo dividio
Pepino El Trebol quedo en $1.628.460: 6 barritas (Que lo Paleo "x 50grs x 12u", Entrenuts "x 46grs x 10u x 1 caja")
se cargaron como cajas por la cantidad de barritas (11 cajas de 12 por 11 barritas). Corregido a 1 caja cada una:
$792.493. preparar-pedido.py puso "10 unidades sueltas" sin leer el "x 12u" del final. Lo vio el chequeo de lineas caras.
Regla: despues de armar, mirar las 8 lineas mas caras SIEMPRE, aunque el total parezca normal.
Ademas: `login-proveedor.js --verificar` antes del ensayo. Sin sesion, el carrito "vacio" del ensayo no prueba nada.

## L-040 (2026-11-09) Por que tardo 2 horas lo que tarda 5 minutos
Cargar los 3 carritos Odoo tardo 3,5 a 5 minutos cada uno (medido). El resto se fue en:
1. El Chrome de El Trebol no estaba abierto y Pepino/Consciencia no tenian sesion en NINGUNA sucursal.
   Se vio recien despues de un ensayo que dio "carrito vacio" falso. Arrancar SIEMPRE con:
   abrir los dos Chrome con abrir-chrome-pedidos.bat y `login-proveedor.js <prov> <suc>` SOLO de los que se van
   a armar. NO usar `--verificar` (abre todas las distribuidoras, Babka incluida, y asusta a Tati).
2. Ensayo + carga = todo dos veces. Con sesion verificada, ir directo a `armar.js <clave>`; reconciliar ya frena solo.
3. 130 productos sin equivalencia confirmada: la vez pasada se cargaron a mano pero quedaron como "sugerido",
   no confirmados, y no se usaron. Al terminar cada pedido, grabar con aprender-proveedor.py TODO lo que se
   cargo a mano (hoy: 53). Asi la proxima vuelve a ser de 5 minutos.
4. Bugs nuevos: cajas de barritas de Pepino (L-039) y el recuadro que no leia Odoo (arreglado).
Regla: Tati no ve el proceso. Mostrar % de avance en cada paso (pedido de Francisco).
Y C-017: producto repetido en dos proveedores -> uno solo, el mas barato.

## L-041 (2026-11-11) El Excel puede pedir algo que sobra: codigo de la planilla "Stock" que en Dux es otro
Tati: "los alfajores Arbanit de pistacho en el Trebol hay 38 y cargaste una caja" (idem dulce de leche Trini, Kony Life).
El piloto cargo lo que decia el Excel; el error viene de antes. El generador cruza la hoja "Stock" (stock ideal) con
"Stock real y codigos de product" (Dux) por CODIGO y si no lo encuentra pone stock 0 sin avisar (sheets_orders.py:201).
- ARBANI ALFAJOR BANADO CHOCOLATE DE PISTACHO [8887548887] no existe en Dux -> 0 -> pide 6. El real es
  ARBANIT ALFAJOR RELLENO DE PISTACHO [500011], 38 en ET. Producto duplicado en la planilla.
- TRINI DULCE DE LECHE CON STEVIA X400G [5139]: en Dux 5139 es la de 200G (0 en ET). La de 440G es [,42], 7 en ET.
- KONY EDULCORANTE LIFE 200ML [416515]: en Dux es el CLASICO 200ML. KONY STEVIA LIQUIDA 500ML [4624] = CLASICO 500ML.
Escaneo del 11/11: 154 filas de "Stock" con codigo que no existe en Dux (siempre se piden como si hubiera 0) y ~10
con codigo de otro tamano/variedad. Script: stock-scan.py / stock-scan2.py (scratchpad de la sesion 705f4228).
Tati: "si el producto esta deshabilitado de Dux es porque no se quiere pedir. Si vuelve a aparecer, se vuelve a
pedir. Eso lo manejan las chicas." ARREGLADO en el generador (merge how="inner" en app_buena_vida_v4_17.py y
sheets_orders.py): lo que no esta en Dux no se pide. No tocar la planilla Stock por esto.
Siguen pidiendose mal los codigos que en Dux son OTRO producto (Trini X400G=200G, Kony Life=Clasico): esos si los
corrige Tati en la planilla.
Ademas: con calor baja mucho la venta de alfajores (Tati). Un alfajor que falta no es urgente en verano.

## L-042 (2026-12-01) Renglon duplicado en la planilla: no se suma, se saltea
Bensor ET: "ARBANI ALFAJOR BANADO CHOCO CON DDL" (pide 6, stock 0) y "ARBANIT ALFAJOR RELLENO DE DDL"
(pide 4) iban al mismo producto y se sumaron: 2 cajas. Tati: "BAJA A UNA CAJA Y TENELO EN CUENTA PARA LA
PROXIMA". Es el mismo producto anotado dos veces; el de stock 0 es el fantasma (mismo caso que L-041).
Ahora: `memoria/duplicados.json` lista esos renglones y preparar-pedido.py los saltea con aviso.
Regla: si dos renglones BV van al mismo producto del proveedor y uno tiene stock 0 siempre, preguntar a
Tati si es duplicado; con su si, se agrega a duplicados.json (nunca sin su palabra).

## L-043 (2026-12-01) "Entro OTRO producto" puede ser solo un cambio de nombre
Bensor ET: carrito-woo.js marco MAL a 3 alfajores Doninas ("12 x 40 grs" paso a " x 40 grs"). Mismo id.
Mirando el carrito con precios: $780 c/u, eran sueltos y estaban bien. Si se informaba "no entraron",
era mentira (regla 4). Regla: ante un "entro OTRO", comparar id y PRECIO antes de escribirlo en el
informe. Mismo id + precio coherente con lo pedido = cargado bien, avisar el nombre nuevo.
Y al reves: el nombre viejo decia "12 x" y era suelto. El envase se confirma con el precio, no con el nombre.

## L-044 (2026-12-01) Ranking "a que distribuidora le pido" (lo pidio Tati, primera vez)
Tati quiere saber a QUIEN pedirle, no solo armar el pedido que ya eligio. Se hizo para San Jorge.
Herramientas en `prioridad/` (correr en orden):
1. `bajar_ventas_dux.py 6` (scripts/ del modulo): ventas al dia. Pisa datos/ventas_por_producto.json:
   copiar antes a `_backup_<fecha>/` (el freno no deja escribir en ninguna ruta que diga datos/).
2. `prioridad/bajar_stock_sj.py <salida>` con cwd "app web": lee Stock / Stock real / proveedores (Sheets).
3. `prioridad_sj.py hojas ventas "<3 ultimos meses>" filas` y `ranking_sj.py filas ranking`.
Criterio: urgente = menos de 1 semana de venta, pronto = 1 a 2. Orden = venta mensual a costo Dux de
esos productos (asi un proveedor con pocos productos de mucha salida gana a uno con 70 de poca).
Unidades: en los X100G stock, ideal y ventas vienen TODOS en paquetes de 100 g (comparables directo,
/10 para kg). Usar los ultimos 3 meses: la temporada cambia la rotacion (alfajores, helados).
Cuidados antes de informar: (a) pedidos de los ultimos 7 dias pueden no haber llegado (mirar las
carpetas del escritorio); (b) hay stocks rotos en Dux (9.942 huevos, 938 kg mascabo): avisar;
(c) la fecha de la planilla de stock no se sabe: decirlo. Resultado 1/12 SJ: Zucchi, Alvaro Artesanal,
Pepino, Consciencia, Tahona, Daridiet, Almacen, Bensor, CV Natural, Raiz.

## L-045 (2026-12-01) Bajar una cantidad en WooCommerce y los frenos
- La Store API (/wp-json/wc/store/v1/cart) devuelve un carrito VACIO aunque la pagina tenga 45 lineas
  (P-006). No sirve para corregir. Lo que anda: en /carrito/ apretar el boton cuyo aria-label dice
  "Reducir la cantidad de ..." y recargar para verificar. carrito-woo.js no tiene "corregir".
- El freno anti-compra lee el TEXTO del script: si el codigo menciona "comprar/finalizar/pagar"
  (aunque sea para evitarlos) lo bloquea. Elegir el boton por lista blanca ("reducir"), no por lista negra.
- El freno de datos/ bloquea cualquier ruta que contenga "datos\", tambien _backup_x\datos\.
  Los backups van a `_backup_<fecha>/` sin subcarpeta datos.

## L-046 (2026-12-01) Despues de entregar el carrito, el carrito es de Tati
Tati compro el Bensor ET despues de sacar ella todos los alfajores. El piloto vio el total bajar y
salio a investigar; Tati corto la herramienta. Regla: una vez avisado "listo, compralo", si el carrito
cambia es porque ella lo esta tocando. No leerlo ni tocarlo sin que lo pida. Preguntar, no investigar.

## L-047 (2026-12-09) En WooCommerce el id guardado puede ser hoy OTRO producto: mirar antes de cargar
CV Natural: "INTEGRA BARRA BANANA Y NUEZ" (confirmado_por_usuario) apuntaba al id 1625, que hoy es un
BALSAMO LABIAL. El ensayo de armar.js lo mostraba con el nombre viejo guardado y lo hubiera cargado en
las dos sucursales. Se vio pidiendo cada id a /wp-json/wc/store/v1/products/<id> y comparando nombre.
Regla: antes de cargar un Woo, pasar TODOS los ids de la lista por la Store API y comparar con el nombre
guardado. Si no coincide, no se carga y va a Tati. Mismo dia: AFA SELECCION = mismas barras comunes,
discontinuadas (Tati): anotadas en duplicados.json.

## L-048 (2026-12-09) Dejarle el pedido preparado a Tati en la app web (borrador)
Despues de repasar una sucursal (L-044), el pedido se deja EN LA APP WEB, no en un txt:
armar un JSON y correr (cwd "app web") `python -I scripts/subir_borrador.py borrador.json https://erp.buenavidaonline.com`.
Formato y reglas en el encabezado del script. Por cada producto: qty + motivo corto en criollo (que vio:
ventas recientes, ultima compra, stock). qty 0 = "no lo pediria" con el porque. Lo que hay que preguntarle
a Tati va en "duda" (tamano distinto, regla de verano, no lo trae el proveedor); notas por proveedor en "notas".
week = la semana que va a ver Tati en /orders (misma sucursal y semana; el borrador vale 7 dias).
Tati arma de a UN proveedor (modo por proveedor): ahi ve el borrador de ese proveedor sin importar la semana.
Antes de armar: mirar en el servidor que ya genero ella (pedidos estado generado/mandado) y las carpetas PEDIDOS
EXTRAORDINARIOS del escritorio (ultimos 8 dias) y saltear esos proveedores. Las cantidades fraccionadas van en kg
(como la app), las ventas de Dux de los X100G vienen en paquetes de 100 g: /10.
Si el script dice SALTEADO: Tati ya genero o mando ese proveedor; no insistir, contarlo en el resumen.
Tati lo ve en /orders con las cantidades puestas, cambia y genera; al generar queda el id del borrador en
pedidos.reemplaza: la diferencia borrador vs generado es lo que hay que leer el lunes siguiente para aprender.
PAGINA /asistente (09/12): Tati entra ahi primero. En el MISMO json mandar "resumen" (texto corto en criollo:
que repaso y con que ventas, cuantos prepare; "salteados" con el porque de cada uno; "preguntas" para Tati).
ANTES de armar el lunes: `python -I scripts/subir_borrador.py notas https://erp.buenavidaonline.com` = lo que
Tati le escribio al asistente por proveedor (y en general). Obedecerlo y contarlo en el resumen.
