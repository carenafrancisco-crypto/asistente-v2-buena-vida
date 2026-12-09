# Pendientes para terminal

Lo que el piloto no pudo resolver solo y necesita que alguien meta mano al codigo.
Lo escribe el piloto al final de cada corrida. Se trabaja despues con Claude Code.

Formato por entrada: que paso, que intente, que hace falta.

---

## Abierto

### P-013 - CV Natural: armar.js/carrito-woo.js cargan ids viejos sin mirar la web (2026-12-09)

1. Ni el ensayo ni `carrito-woo.js cargar` comparan el id con el nombre ACTUAL de la web antes de
   cargar: muestran el nombre guardado. El id 1625 hoy es un balsamo labial (L-047). Falta un paso
   previo que consulte /wp-json/wc/store/v1/products/<id> y frene si el nombre no coincide.
2. `preparar-pedido.py` divide las barras Integra 1636-1640 por 10: ahora son cajas de 15.
3. Las planillas otra vez sueltas en el escritorio con la sucursal en el nombre
   ("PEDIDO - CV NATURAL EL TREBOL.xlsx"): se copiaron a mano a una carpeta con fecha (ver P-012.1).

### P-012 - Consciencia: recuadro y armar.js, cuatro fallas (2026-12-08, CV San Jorge)

1. `armar.js` solo busca el Excel en `PEDIDOS ... <SUCURSAL>\<carpeta con fecha>`. Tati dejo el
   pedido suelto en el escritorio: se copio a mano a una carpeta nueva.
2. `resumen-carrito.js` reusa `listas/<clave>-notas.json` viejo: el del 9/11 mostraba "lo busque
   hoy" de cosas que nadie busco. Deberia ignorar notas mas viejas que el pedido.
3. `resumen-carrito.js` compara por NOMBRE: si la web renombra (QU S.A. -> Coco Iogo) dice
   "No esta en el carrito" aunque este. Deberia comparar por product_id como reconciliar.js.
   Se arreglo a mano el nombre en `listas/cv-sj.json`.
4. "Tambien lo tiene: CONSCIENCIA V" sale en productos de Consciencia: no normaliza las
   variantes del nombre del proveedor (CONSCIENCIA V / CONSCIENCIAV).
5. La busqueda de `buscar-odoo.js` corta en 40 resultados: con "Vento" o "Ceral" faltaban
   productos que si estaban (fideos proteicos Ceral). Buscar con una palabra mas rara.

### P-011 - Bensor (WooCommerce): dos falsos avisos (2026-12-01)

1. `foto-carrito.js` saca la foto de la url de Odoo: en Bensor da "Oops, no se encontro la
   pagina". Hace falta que use `/carrito/` cuando el carrito es tipo woo.
2. `carrito-woo.js` marca "entro OTRO producto" cuando el proveedor solo renombro (mismo id).
   Paso con 3 alfajores Doninas. Si el id coincide, deberia ser OK con aviso, no MAL.
   Se corrigio a mano en `listas/bensor-et-resultado.json`.
3. `carrito-woo.js` no tiene accion para BAJAR una cantidad, y la Store API ve el carrito vacio.
   Se bajo a mano con el boton "Reducir la cantidad" de /carrito/ (L-045). Falta una accion
   `bajar <id> <cant>` que haga eso y verifique recargando.
4. Alfajores con calor (criterio `alfajores_en_verano`): preparar-pedido.py todavia los carga.
   Paso de nuevo en Almacen El Trebol 2026-12-04 (10 lineas, $169.000). Vale para TODAS las distribuidoras.

### P-007 - [X CERRADO 2026-09-14] El acceso directo del escritorio

Quedo andando. Lo que se hizo el 14/09:

- **Ya no abre el dashboard viejo.** El backend arranca sin `--open`. Hace falta el backend
  (ahi vive el pedido y las equivalencias), pero la pantalla no.
- **Claude saluda y guia.** El `.bat` le pasa el primer mensaje ya escrito, asi Tati no se
  queda mirando una pantalla en blanco sin saber que escribir.
- **No hay que subir ningun Excel.** Los pedidos ya estan en el escritorio, ordenados por
  sucursal. El piloto los lista numerados y ella elige uno. Esta documentado en CLAUDE.md.
- **El carrito se mira antes de cargar** y si tiene cosas se le pregunta a ella, en criollo.
- **Bug arreglado**: la rama de respaldo del arranque del backend abria comillas adentro de
  comillas y no corria. Ahora usa `start /d`.

Falta una sola cosa, y la tiene que hacer una persona:

**Copiar `PERMISOS - copiar a punto claude.json` a `piloto-pedido/.claude/settings.local.json`.**

Sin eso, Claude le pregunta permiso a Tati por cada comando y la corta todo el tiempo.
Yo no puedo escribir ese archivo: Claude Code no deja que un agente se escriba sus propios
permisos. Esta bien que sea asi, pero significa que este paso es manual.

### P-006 - El lector de carrito de WooCommerce no ve el contenido

**[ARREGLADO 2026-10-29, falta 1 prueba]** `carrito-woo.js` ahora navega a `/carrito/` y lee la
pagina real, y frena si no hay sesion iniciada. Probado con Zucchi San Jorge logueado: lee
"vacio" y la pagina dice "Tu carrito esta vacio". Falta verlo con un carrito CON productos.

**Que pasa:** `carrito-woo.js` carga bien (36 productos en Bensor, verificado abriendo
`/carrito/` en el navegador) pero al releer reporta 0.

- La Store API (`/wp-json/wc/store/v1/cart`) devuelve SU propia sesion de carrito, distinta de
  la que ve el usuario: reporto 0 items mientras la pagina mostraba 36. Igual sirve para el
  Nonce, que es lo unico que se le pide ahora.
- Leer `/carrito/` con `fetch` tampoco funciona: devuelve algo distinto de lo que se ve al
  NAVEGAR a esa pagina. Se probaron dos lectores (por clase de fila y por input de cantidad)
  y los dos dan 0.

**Que hace falta:** leer el carrito **navegando** a `/carrito/` con `Page.navigate` en vez de
`fetch`, como hace `vercart.js` en Temp, que si lo ve.

**Impacto:** la CARGA funciona y se verifica item por item con la respuesta de `add-item`
(que si devuelve el nombre del producto que entro). Lo que falta es el resumen final y el
aviso de "el carrito ya tiene cosas", que es importante para Zucchi y Bensor porque comparten
cuenta entre sucursales.

---


### P-005 - DECISION PENDIENTE: la extension y los scripts del piloto hacen lo mismo

**Lo pregunto Tati el 2026-09-13:** "mientras vas haciendo esto, estas solucionando los
errores que tenia la extension con cada proveedor?"

**Respuesta honesta: no.** El piloto es un camino paralelo, no un arreglo de la extension.

```
la extension      clickea botones en la pagina
el piloto         le habla a la API HTTP de cada proveedor
```

Lo unico que se toco DENTRO de la extension hoy fue el guard anti-compra (isPurchaseControl).
Todos sus otros problemas siguen igual.

Detalle que juega a favor de la extension: al clickear el boton real usa el product_id que le
da el propio formulario, asi que **no tiene el bug del ID de Odoo** que si sufrio el piloto.

**El riesgo:** terminar con dos sistemas que hacen lo mismo, que es el "choclo" contra el que
advierte el ROADMAP en la seccion 1.4.

**Opciones:**
a) Los scripts reemplazan a la extension para cargar; ella queda para lo visual.
b) Lo aprendido se lleva a la extension y los scripts se tiran.
c) Conviven: la extension cuando carga Tati a mano, los scripts cuando carga el asistente.

**Recomendacion: (c), con una condicion.** Que la logica de DECIDIR (que producto, cuanta
cantidad, que se bloquea por sobre-compra) viva en un solo lado, el backend, y que tanto la
extension como los scripts sean solo brazos que ejecutan lo que el backend decidio. Hoy esa
logica se esta empezando a duplicar: el calculo de unidades y el filtro de cajas viven en los
scripts del piloto, no en `server.py`.

**Bloquea:** nada hoy, pero cuanto mas crezca el piloto mas caro es corregirlo.

---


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

## P-008 - 37 equivalencias confirmadas sin identificador (2026-09-13)

Se grabaron hoy con `origen: ia_navegacion` guardando solo el nombre, sin sku, sin
product_id y sin url. La ficha se miro (eso pide la CONSTITUCION seccion 3), pero al no
quedar el identificador guardado, el cargador tiene que volver a buscarlas por nombre,
que es justo el camino por donde se rompio Ebenezer.

De las 71 que estaban asi, 34 se rellenaron desde el catalogo aprendido por nombre exacto
(conscienciav 10, pepino 4, zucchi 20). Las otras 37 no estan en el catalogo:

- conscienciav 24, pepino 7, bensordistribuidora 4, almacendelceliaco 2

La lista completa quedo en `piloto-pedido/sin-identificador.json`.

**Como se cierra**: con el Chrome de la sucursal abierto y logueado, correr
`resolver-id-odoo.js` / `resolver-id-woo.js` sobre esa lista y grabar el id que devuelve.
Se puede hacer durante la proxima corrida de pedido, no hace falta una tarea aparte.
Hasta entonces siguen `confirmado`: son matcheos correctos, lo que falta es el identificador.

## P-009 - Tres criterios de Tati que piden cambiar codigo (2026-09-14)

Tati contesto los 13 criterios. Tres no se pueden dejar solo escritos, hay que tocar codigo:

**C-004 - Redondeo.** Dijo: *"redondea siempre hacia el peso que este mas cercano"*.
Hoy `resolved_requested_amount()` en `app_local/server.py` y los scripts de carga usan
`ceil` (siempre para arriba). Medido: cambia 2 lineas de los 4 pedidos del 14/09, las dos
comprando de mas (35 kg de avena -> 2 bolsas de 30 = 60 kg, cuando va 1). Ya se corrigio a
mano en los carritos, falta cambiarlo en el codigo. Minimo 1, nunca 0.

**C-011 - Tope de gasto.** Dijo que arriba de $1.000.000 un pedido es un exceso y hay que
revisar si algo esta mal cargado. Falta: sumar el total del carrito al terminar y avisar.
Su ejemplo es exactamente el bug de L-009: *"faltaban 7 unidades de cubanitos y el asistente
cargo 7 cajas de 10"*.

**C-005 - El sufijo R.** `CACAO AMARGO ALCALINO R` tiene una R suelta que queda cuando el
sistema le borra el `X100G` al nombre. Falta ignorarla en `normalize_product_key()`.

Los 13 criterios con la cita textual estan en `memoria/criterios.json`.

## P-010 - Traer las ventas de Dux: es lo que mas destraba (2026-09-14)

Francisco: *"seria importante que el sistema pueda leer perfectamente via API de Dux los
movimientos de mercaderia en el negocio y aprenda"*. Y Tati, en C-001 y C-002, dice lo
mismo dos veces: *"tendrias que ingresar a los informes de ventas de dux por sucursal,
seria un golazo que puedas analizar ventas del mes anterior para saber que comprar"*.

**Por que importa mas que cualquier otra mejora:** de los 72 productos que hoy esperan a
Tati, **63 son elegir entre dos tamaños del mismo producto**. Esa decision es
`meses_de_stock = pack / venta_mensual` (L-012, C-014). Con el dato de venta se resuelven
solos. Sin el dato, no hay criterio que los resuelva: la misma situacion se decide al reves
segun el producto.

**La mitad del camino ya esta hecha.** En `app web/app/services/dux_sync_service.py`:

- `settings.dux_base_url` = `https://erp.duxsoftware.com.ar/WSERP/rest/services`
- `settings.dux_token` ya configurado
- `_dux_get(settings, endpoint, params, cancel_flag)` resuelve auth, timeout y el 429
  (espera 6 segundos y reintenta)
- `_dux_importar_stock()` ya pagina de a 50 con offset

Hoy se llama a UN solo endpoint: `items` (productos y stock). Falta el de ventas.

**Lo que falta, en orden:**

1. Averiguar el endpoint de comprobantes/facturas de la API de Dux (no esta en el codigo).
2. Traer las ventas de los ultimos 3 a 6 meses, por producto y **por sucursal** (Tati fue
   explicita: el criterio NO es el mismo en las dos, C-010).
3. Guardarlo como `datos/ventas_por_producto.json`: codigo BV, sucursal, unidades y kg por
   mes.
4. Usarlo en la eleccion de pack: calcular meses_de_stock y aplicar C-014.
5. Recien ahi bajar a revision de Tati solo lo que siga siendo dudoso.

**Ojo con el paso 2:** hay que mirar cuanto tarda y cuantas llamadas son antes de meterlo en
el flujo del pedido. Si tarda, se corre aparte y se deja cacheado, no en vivo mientras Tati
espera.

## Estado al cerrar el 2026-09-14

**Los 4 carritos estan armados, verificados mirandolos, y SIN COMPRAR.**

| Carrito | Productos | Total | Cuenta |
|---|---|---|---|
| Pepino San Jorge | 59 | $1.599.228 | Tatiana Cañeti |
| Pepino El Trebol | 63 | $1.358.617 | Melani Huens |
| Consciencia V San Jorge | 136 | $1.636.342 | Tatiana Cañeti |
| Consciencia V El Trebol | 134 | $1.777.240 | Melani |

Consciencia Vegana El Trebol venia de $9.079.856 antes de corregir las cantidades.

Lo que falta de cada pedido son productos sin stock, discontinuados, o que Tati dijo que
no van. Las 72 preguntas de producto las contesto todas y estan aplicadas.

### Lo que hay que arreglar en el codigo (no se toco todavia)

1. **El calculo de packs no esta en el codigo.** Se hizo a mano en esta corrida. Tiene que
   estar en `_compute_units_from_pack()`: leer las unidades por pack del NOMBRE del
   proveedor ("Caja x12", "x 10u") y dividir. Hoy solo divide cuando la cantidad viene en
   kilos. Es el error de los 9 millones (L-016).

2. **`gasto_excesivo()` existe y nadie la llama.** Esta en `app_local/server.py` con tests.
   Hay que correrla con el total del carrito al terminar de cargar (C-011).

3. **El lector del carrito no lee precios.** `carrito-odoo.js` saca nombre y cantidad. Sin
   el precio no se puede detectar un carrito inflado (L-017).

4. **13 equivalencias confirmadas cuyo "producto del proveedor" es el nombre de la tienda**
   ("El Almacen del Celiaco"), sin codigo ni SKU. Son `confirmado_por_usuario`, asi que no
   se pisan: hay que preguntarle a Tati si las pasa a pendiente.

5. **"DURAZNO MEDALLON" apunta a "Pelon x 1kg"** en Pepino, y son productos distintos
   (Pepino vende los dos). La equivalencia es `confirmado_por_usuario`. El carrito ya se
   arreglo a mano; la equivalencia no.

6. **P-010 sigue siendo lo que mas destraba**: las ventas de Dux ya se bajan con
   `scripts/bajar_ventas_dux.py` (14.286 facturas, 4 minutos). Falta usarlas para decidir
   tamaño de pack con C-014, en vez de la regla floja "va el mas chico".

## P-020 - Bensor SJ 09/12: cuatro fallas del armado que se arreglaron a mano

1. **`armar.js` no encuentra un Excel suelto en el escritorio.** Tati dejo `PEDIDO - BENSOR.xlsx`
   en el escritorio; armar.js solo busca en `PEDIDOS GENERADOS/EXTRAORDINARIOS <SUC>\<carpeta fechada>`.
   Se copio a `PEDIDOS EXTRAORDINARIOS SAN JORGE\Pedido extraordinario - Semana Puntual-BENSOR - 2026-12-09 19.16`.
2. **`preparar-pedido.py` no aplica C-013 en cajas:** 6 cubanitos con display de 12 (50%) dio "1 cajas".
   C-013 dice que con 5 o 6 faltantes de 12 no se pide. Tampoco aplica la regla de alfajores en verano.
   Se sacaron a mano de la carga (5023, 8720).
3. **`carrito-woo.js` marca "entro OTRO producto" por cambio de nombre** (Boccone agrego "130gr", mismo id
   y precio). Y `resumen-carrito.js` lo pasa al recuadro como "La web metio otro producto y lo saque":
   falso (L-043). Se corrigio `listas/bensor-sj-resultado.json` a mano. Arreglo: si el id coincide, es ok.
4. **`resumen-carrito.js` -> `otrasDistribuidoras()` lista al mismo proveedor**: "Tambien lo tiene: BENSOR
   DISTRIBUIDORA" en el recuadro de Bensor (`normProv("BENSOR (SAN JORGE)")` no coincide con "BENSOR DISTRIBUIDORA").
