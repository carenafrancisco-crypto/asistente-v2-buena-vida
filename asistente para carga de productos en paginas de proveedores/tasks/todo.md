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
