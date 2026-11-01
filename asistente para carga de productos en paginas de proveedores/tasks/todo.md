# Pestaña del asistente para cargar boletas al stock de Dux

Pedido de Francisco el 2026-10-19:

> "que haya una pestaña del asistente solamente para carga de productos cuando llegan las
> boletas o facturas, que quede claro como se hace. Despues tambien ahi que diga el stock
> que hay. Y la verdad que tambien estaria bueno, no se si se puede o no, desde el
> asistente, de ultima tambien, corregir el stock de DUX."

**Decidido: va como pestaña nueva adentro del asistente** (`app_local/server.py`, la pagina
que Tati ya abre con `abrir_asistente.bat`). No se construye una app nueva: ahi ya estan
cargados el catalogo de Dux y las equivalencias, y el token ya vive en esa maquina.

**Falta una respuesta de Francisco antes de construir** (abajo del todo).

## 1. El flujo

1. Llega la foto del papel -> se guarda en `boletas/fotos/` y se anota en `boletas/INDICE.md`.
2. Se arma el renglonaje: cada linea del papel contra `equivalencias_proveedores.json` y el
   catalogo de Dux, con la conversion de unidad (kg del proveedor -> X100G de Dux) y el
   control de que cantidad x precio cierre contra el total impreso.
3. Queda `boletas/pendientes/<fecha>_<proveedor>_<nro>.json` con cabecera, renglones, y el
   estado de cada renglon: `listo`, `dudoso` o `sin-equivalencia`.
4. **Tati abre la pestaña, mira y da el OK.**
5. Recien ahi sale el `POST /v2/compras`, uno solo, y el archivo pasa a `boletas/cargadas/`
   con la respuesta de Dux adentro.

## 2. Lo que muestra la pestaña

Arriba, grande: **distribuidor, numero del papel y deposito con nombre** ("DEPOSITO SAN
JORGE"), nunca el numero del deposito.

Una fila por renglon, con estas columnas:

| Lo que dice el papel | Lo que entra a Dux | Stock ahora | Stock despues | Costo |
|---|---|---|---|---|
| Semillas de Chia x 1kg, vienen 8 | CHIA SEMILLLA X100G (cod 340) | 31,7 | 111,7 | 522,39 |

- La conversion escrita en palabras: *"8 bolsas de 1 kg = 80 paquetes de 100 g"*.
- El stock sale de `GET /v2/stock?id_deposito=...` **pedido en el momento, con la hora al
  lado** ("leido 10:42"). Nunca del catalogo guardado: el stock se mueve mientras se vende.
- En rojo y aparte, los renglones que **no** se cargan y por que: sin equivalencia, nombre
  ambiguo, o conversion que no da entera.
- Marcar en rojo el costo si cambia mucho contra el costo actual del producto (ver seccion 5).
- Arriba: "la suma de los renglones da igual que el total del papel: SI / NO".
- Una sola advertencia: *"Esto no se puede borrar desde aca. Si sale mal, se arregla a mano
  adentro de Dux"*.
- El boton dice lo que hace: **"Cargar 22 productos a San Jorge"**. Queda apagado mientras
  quede un renglon dudoso sin resolver o excluir.
- Despues de cargar: el antes y el despues, releidos de Dux.

## 3. Corregir el stock de Dux desde el asistente

**La API no tiene ningun endpoint de ajuste de stock.** Medido y confirmado contra la
documentacion: la seccion Stock de la v2 tiene un solo recurso y es de lectura.

Lo que se evaluo:

| Camino | Veredicto |
|---|---|
| `PUT /v2/items/{cod_item}` con el array `stock` | Existe el campo, pero **no esta documentado si pisa el stock**. Ese PUT pide 9 campos obligatorios: si reemplaza el producto entero, un PUT incompleto le borra el costo o las listas de precio a un producto real. Solo se prueba contra un producto descartable. |
| Compra de ajuste con la diferencia | Solo sirve para **subir**. Y una compra con precio inventado puede pisar el costo, que es de donde salen los precios de gondola. |
| `POST /v2/remitos_venta` para bajar | Inventa ventas que no existieron. **No.** |
| `POST /v2/facturas` | **Nunca.** Emite comprobante real en AFIP con CAE. |

**Decidido por Francisco el 2026-10-19: la boleta pisa el stock.** Si Dux dice -3 y llegan
10, tiene que quedar **10**, no 7. Una vez cargado el papel con el que llego la mercaderia,
ese numero es el definitivo.

### Medido el 2026-10-19: no se puede. Dux no deja escribir la cantidad de stock.

Se creo el producto de prueba `ZZPRUEBAAPI1` y se probo contra ese. Mandar `ctd_disponible`
o `ctd_inicial` en el array `stock` del PUT devuelve siempre
`400 "El registro que desea eliminar posee otros registros asociados."`. Mandar solo
`ctd_minima` y `ctd_ideal` devuelve 200 y **si** se escriben.

O sea: **lo unico que mueve la cantidad de stock es una compra, y solo hacia arriba.**
Fijar un numero o bajarlo se hace a mano adentro de Dux.

**Entonces la pestaña hace esto:** carga la compra con lo que dice el papel (Dux pasa de -3
a 7), y despues muestra en grande:

> *"Dux quedo en 7. Segun el papel tendria que decir 10. Faltan 3: corregilo adentro de Dux."*

con el codigo del producto listo para copiar. Dos pasos en vez de uno, pero sin inventarle
cantidades a la compra ni falsear el total contra el papel.

**Lo que no se va a hacer:** cargar 13 en la compra para que quede 10. Eso rompe el control
de que la suma cierre contra el total del papel y le mete deuda de mas al proveedor.

### El riesgo de pisar, escrito para no olvidarlo

Entre que se lee el stock y se escribe el numero nuevo puede haber una venta en el
mostrador. Si se lee 12, se venden 2 y despues se escribe 12, esas 2 ventas desaparecen.
La pestaña tiene que leer el stock, escribir y releer **en el momento**, y mostrar el antes
y el despues.

El negativo no es basura: un `-0,25` en granel es el error normal de pesar, pero un `-3`
entero en algo envasado es una boleta que no se cargo o un 8 cargado donde iban 80. Sirve
como lista de "productos a revisar".

## 4. Freno de duplicados

`GET /v2/compras` filtra por `id_proveedor`, `fecha_desde`/`fecha_hasta` y `nro_comprobante`.
Como el numero que pone Dux es automatico (`8888...`), **el duplicado se busca por proveedor
+ fecha + total**, no por numero.

## 5. Control antes de la primera carga real

Las listas de precio de Buena Vida son "SOBRE COSTO" (costo 1660 -> precio 2490). Si el
`precio_unitario` de la compra pisa el costo del producto, mandar un precio por kilo a un
producto que en Dux esta en X100G mueve el precio de gondola diez veces.

Antes de la primera carga: anotar costo y precio de un producto en Dux, cargar **una sola
compra de un renglon**, y comparar. La API **no tiene DELETE**: lo que se carga mal se
arregla a mano adentro de Dux.

## Pendientes

- [ ] **Francisco:** si Dux dice -3 de un producto y llegan 10, ¿en la gondola hay 10, o
      puede haber mas? (define si la boleta suma sobre el negativo o lo pisa)
- [ ] LA FAYETTE esta dos veces en Dux (`9015667` y `9015746`): preguntar cual usa Tati
- [ ] Confirmar que `id_sucursal` es San Jorge (de El Trebol ya se sabe: 2)
- [ ] `tipo_comprobante`: la documentacion no trae la lista de valores, solo el ejemplo
      "FACTURA A". Hay que ver cual usa Tati hoy al cargar una compra a mano
- [ ] Medir una compra real de un renglon: ¿pisa el costo?, ¿suma bien con decimales?
- [ ] Recien despues: construir la pestaña

## Para limpiar adentro de Dux (no se puede desde la API)

Quedo creado el producto de prueba **`ZZPRUEBAAPI1` - "ZZZ PRUEBA API - NO USAR - BORRAR"**.
No tiene stock ni precio. `habilitado: false` por API devuelve 200 **y no hace nada**, y no
hay DELETE: hay que borrarlo o apagarlo a mano adentro de Dux.

---

# Mañana arranca por aca (sesion del 2026-10-19, cortada)

Francisco dijo OK a construir la pestaña. **No se escribio nada de codigo todavia.**

## Como se arma, decidido

- Logica nueva en `app_local/boletas_store.py`. En `server.py` solo las lineas de ruta.
- Paginas: `static/boletas.html` + `static/boletas.js`, reusando `styles.css`.
- Rutas: `GET /boletas` (la pagina), `GET /api/boletas` (lista), `GET /api/boletas/<id>`
  (una, con el stock pedido en vivo), `POST /api/boletas/cargar`.
- Los renglones los escribo yo leyendo la foto, en `boletas/pendientes/<archivo>.json`.
  **La pagina no lee fotos.**

## Orden de trabajo

1. **Primero solo lo que lee**: lista, detalle y stock en vivo con la hora de lectura.
2. Probarlo con PLACER VEGANO 21135 (id_proveedor 6421973, 3 renglones, San Jorge).
3. Recien despues enchufar el `POST`.
4. La lista de los 327 negativos va al final, despues de la primera carga real.

## Lo que hay que medir antes del POST (todo lectura, no escribe nada)

- [ ] **Que sucursal es San Jorge**: `GET /v2/compras?id_sucursal=1` y `=4` con
      `incluir_detalle=true`, ultimos 30 dias. La que traiga personal TATI es la buena.
      (El Trebol ya se sabe: sucursal 2, personal HUENS MELANI.)
- [ ] **`tipo_comprobante`**: filtrar `GET /v2/compras?tipo_comprobante=X` probando
      "FACTURA A", "FACTURA C", "REMITO". Si devuelve filas, ese valor existe.
- [ ] **¿La 21135 ya se cargo?**: `GET /v2/compras?id_proveedor=6421973` alrededor del
      09/10, buscando total 67.400.
- [ ] **Con que cliente HTTP habla el server con Dux.** `server.py` importa
      `urllib.request`, pero urllib come 403 de Cloudflare. Si el refresh de Dux anda hoy,
      copiar ese patron; si hace falta `requests`, confirmar que lo tenga el Python que
      levanta `abrir_asistente.bat` (Python313, si no `py -3`).

## Tres cosas que no se pueden olvidar al escribir el codigo

1. **Freno de doble carga.** Dux no tiene DELETE: un doble click, un F5 o un POST que se
   corta despues de que Dux ya creo la compra dejan un duplicado que no se borra.
   El server marca el archivo como "enviando" **en el disco** antes de mandar, y se niega si
   ya esta marcado o ya esta en `cargadas/`. Si se corta, **no reintentar solo**: primero
   `GET /v2/compras` por proveedor y fecha, comparar el total, y recien ahi dejar reintentar.

2. **El control de la suma hay que hacerlo bien.** Solo se probo contra Pepino, que no tiene
   IVA ni descuentos. Zucchi tiene descuentos de 5 y 10% mas IVA 21%, Raiz tiene IVA, el
   Almacen del Celiaco tiene 10% de bonificacion. Hay que llevar `porc_descuento` y
   `porc_iva` por renglon (los dos son campos del POST) y comparar neto y total por separado.

3. **La cuenta de la conversion la hace el server, no el archivo.** En cada renglon se
   guardan solo los valores del papel y el factor. El server calcula
   `ctd = ctd_papel x factor` y `precio_unitario = precio_papel / factor`.
   Asi no puede pasar que el stock quede bien y la plata quede x10.

## Lo que todavia necesita OK de Francisco

- Una compra de prueba de 1 renglon contra `ZZPRUEBAAPI1` para ver **si el
  `precio_unitario` pisa el `costo` del producto** (de ahi salen los precios de gondola).
  Esa compra queda en la cuenta de algun proveedor y no se borra. **Preguntarle antes.**
- Cual de las dos LA FAYETTE usa Tati (`9015667` o `9015746`).
- Borrar a mano adentro de Dux el producto `ZZPRUEBAAPI1`.

## Para que llegue a otra computadora

Todo esto son commits locales, adelante de `origin`. La notebook corre un ZIP de `847360e`.
La pestaña le llega a Tati recien despues de un push y una descarga nueva.

---

# Estado al 2026-10-20

## Hecho

- **La pestaña existe y anda**: `/boletas` adentro del asistente. Lista, detalle, stock en
  vivo con la hora, conversion explicada, dudosos aparte, boton apagado con el motivo.
  Codigo en `app_local/boletas_store.py` + `static/boletas.{html,css,js}`; en `server.py`
  solo tres lineas de ruta.
- Probada con una boleta real (`boletas/pendientes/2026-10-07_raiz_00001-00024034.json`).
  El control del total cierra por IVA con 0,01 de diferencia, y los dos renglones dudosos
  quedan marcados y fuera de la carga.
- Medido contra la cuenta: **sucursal 4 es la de Tati (San Jorge)**, sucursal 2 El Trebol.
- **LA FAYETTE es la `9015667`** (tiene 3 compras; la `9015746` tiene cero).
- **La boleta de PLACER VEGANO 21135 ya estaba cargada** (14/10, total 67.400 exacto),
  aunque el papel diga "Falta cargar" a mano. El control por proveedor + total la encontro.
  De los 8 papeles con distribuidor, es la unica que ya estaba.

## Lo que sigue

1. Enchufar el `POST`. Antes hay que medir una compra de prueba de un renglon contra
   `ZZPRUEBAAPI1`: **falta el OK de Francisco**, porque esa compra queda en la cuenta de un
   proveedor y no se puede borrar. Lo que hay que mirar: si el `precio_unitario` pisa el
   `costo` del producto, y como se porta con decimales.
2. `tipo_comprobante`: filtrar `GET /v2/compras` por "FACTURA A", "FACTURA C" y "REMITO"
   devolvio **cero filas en los tres**, y la respuesta de una compra no trae el campo. No se
   puede averiguar leyendo: hay que ver que elige Tati en la pantalla de Dux.
3. Resolver los dos dudosos de la boleta de Raiz (pistachos con cascara, baño de reposteria
   Alpino) para tener una boleta que se pueda cargar entera.
4. La lista de los 327 negativos de San Jorge y 188 de El Trebol, ordenada por el peor
   primero, para ir contando y corrigiendo a mano.

---

# Bug encontrado de casualidad el 2026-10-20 (NO es de la pestaña de boletas)

Levantar `app_local/server.py` **degrada equivalencias confirmadas a mano**.

Despues de arrancar el asistente dos veces para probar la pestaña, una equivalencia quedo
asi:

| | antes | despues de arrancar |
|---|---|---|
| `proveedor` | BENSOR | BENSOR_DISTRIBUIDORA |
| `producto_buena_vida` | ENTRE NUTS ACEITE DE COCO NEUTRO **360CC** | ...**200CC** |
| `origen` | **confirmado_por_usuario** | catalogo_bensordistribuidora_aprendido |
| `estado` | **confirmado** | sugerido_medio |
| `usable_directo` | **True** | False |

Es exactamente lo que el CLAUDE.md prohibe: pisar un `origen: confirmado_por_usuario`.
Y el producto que quedo no es el mismo (360cc contra 200cc).

Se restauro desde git y quedo copia en `_backup_2026-10-20/`. El resto del archivo solo
cambio timestamps y orden: 5883 equivalencias antes y 5883 despues, ninguna perdida, y
**una sola** con cambios de contenido.

**No lo causa la pestaña de boletas**: `boletas_store.py` no escribe equivalencias nunca.
Es el refresco de arranque del asistente, que ya estaba.

Hay que mirarlo aparte, porque cada vez que Tati abre el asistente puede estar perdiendo
trabajo confirmado. Lo que habria que revisar: por que al re-aprender el catalogo de Bensor
machaca el registro viejo cuyo `proveedor` se llama distinto (BENSOR contra
BENSOR_DISTRIBUIDORA) en vez de dejarlo quieto.

---

# Piloto-pedido: sumar los proveedores que faltan a `armar.js` (2026-10-29)

Pedido de Tati: "Que funcione ya. Con los proveedores que quedaron pendientes".
ESPERA OK antes de tocar codigo.

## Lo que se puede hoy (es codigo)

- [ ] 1. `carritos.json`: campo `tipo` (odoo / almacen / woo) y `cuenta_compartida`. Los 4 de Odoo quedan igual.
- [ ] 2. `preparar-pedido.py`: para Almacen sacar `cod` del `sku`; para Woo el `product_id` (ya esta guardado).
- [ ] 3. `armar.js`: elegir resolver y cargador segun `tipo`. Salida 2 del cargador = FRENO (carrito con cosas).
- [ ] 4. ALMACEN DEL CELIACO: enchufar `carrito-almacen.js`. 121 de 182 lineas tienen codigo confirmado. Cuenta por sucursal.
- [ ] 5. P-006: `carrito-woo.js` lee el carrito navegando a `/carrito/` (hoy da 0). Sin esto NO se carga Zucchi/Bensor: comparten cuenta y no veria el pedido de la otra sucursal.
- [ ] 6. ZUCCHI (10 de 41 con id) y BENSOR (35 de 43): una sucursal por vez, nunca `todos` con las dos.
- [ ] 7. Pedido por sucursal: los pedidos de estos proveedores no dicen la sucursal en el nombre. Tomarlo de la carpeta del escritorio.
- [ ] 8. Backup fechado de `datos/` antes de la primera corrida real.

## Verificacion

- [ ] `node armar.js cv-sj --ensayo` da lo mismo que antes del cambio.
- [ ] `--ensayo` de cada proveedor nuevo, se le muestra a Tati ANTES de cualquier `--confirmar`.
- [ ] Carga real de uno, mirando el carrito con captura.

## Lo que NO es codigo (lo tiene que dar Tati) -> ROADMAP seccion 6

- QTV: las 18 equivalencias apuntan a productos que ya no existen. Hay que rehacerlas.
- BABKA: 0 equivalencias.
- CV NATURAL y NUTRER: no hay usuario/clave cargados.
- DARIDIET, RAIZ, TAHONA, FL DISTRIBUIDORA: aparecen en pedidos, no hay nada armado.

## Donde quedamos (2026-10-29, corte de Tati)

- Logins OK en todos (ambas sucursales) menos Nutrer, que Tati dijo que no importa.
  Se corrigieron mails mal tipeados en .env (QTV, Pepino SJ). CV Natural es WooCommerce.
- SIGUIENTE: buscar en la web las equivalencias que faltan (Bensor SJ 13, Zucchi SJ 33) y
  decidirlas el piloto, no Tati. La busqueda por Store API en Bensor dio 0 para todo:
  probar el buscador de la pagina (/?s=) antes de concluir que no estan.
- Despues: sumar QTV, Babka y CV Natural a carritos.json.
- El backend se apago por falta de memoria: prenderlo al arrancar.

## 2026-10-30
- Zucchi aprendido: 118 equivalencias desde la web (piloto_web), 24 viejas con id completado.
  Pedido Zucchi SJ 24/10: 48 de 53 se cargan solos; 5 Zucchi no los vende (rechazos_matcheo_zucchi.jsonl).
- Pedido de Francisco: app de celu para que Tati resuelva las dudas que solo ella puede. Pendiente,
  despues de que salga el primer carrito de Zucchi.

# Mañana arranca por aca (corte del 2026-10-31)

## Hecho hasta hoy
- Aprendidos desde la web: Zucchi, Almacen, Bensor, CV Natural (ver tabla en lecciones L-030 a L-036).
- Pruebas de carga reales OK y carritos vaciados: Zucchi SJ ($951.112) y Almacen ET ($1.323.010).
- `piloto-pedido/PARA CORREGIR EN DUX.md`: arriba los 45 para borrar en Dux. Los borra Tati a mano.
  Tati decidio NO borrar las obleas Santa Maria ni los chips Nuestros Sabores.
  No se puede desde la API: la conexion con Dux solo lee productos y carga compras.

## Siguiente (en este orden, de a uno)
1. QTV y Babka (Odoo). Se llego a probar:
   - QTV: `https://distribuidoraqtv.com.ar/shop?ppg=6000` trae los 2187 productos en una sola pagina, sin login.
   - Babka: `/shop` viene de a 20 y `ppg` no anda; hay que recorrer `/shop/page/N` hasta que no aparezcan productos nuevos.
   - Hay que guardar `listas/qtv-web.json` y `listas/babka-web.json` con id (template), nombre y url `/shop/<slug>-<id>`.
   - Despues: candidatos-proveedor.py -> el piloto decide -> aprender-proveedor.py -> sumar qtv-sj/et y babka-sj/et a carritos.json (cuenta compartida).
   - La descarga se corto el 31/10 sin querer: seguir directo, no hace falta preguntar.
2. Pepino y Consciencia: revisar las equivalencias muertas contra la web de hoy.
3. Antifragilidad de armar.js: login antes de cargar, leer total y tope C-011, foto automatica.
4. Documentar en COMO ARMAR UN PEDIDO.md el flujo para productos nuevos.

## Antes de cargar algo
- Prender Chrome (abrir-chrome-pedidos.bat) y loguear: `node login-proveedor.js <prov> <sj|et>`.
- Prender el backend: `python app_local/server.py` (puerto 8765). Hoy esta apagado.
