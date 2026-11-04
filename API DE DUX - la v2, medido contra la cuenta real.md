# La v2 de Dux, medida contra la cuenta real

Medido el 2026-10-16 contra la cuenta de Buena Vida. Complementa
`API DE DUX - que se puede hacer.md`, que se escribio leyendo solo la documentacion.

## Lo que faltaba: la direccion y como se manda el token

```
https://erp.duxsoftware.com.ar/WSERP/rest/services/v2
```

Mismo host que la v1. Lo que cambia es el token:

| | Header |
|---|---|
| v1 (`/items`, lo que usa la app hoy) | `Authorization: <token>` |
| **v2** (`/v2/depositos`, `/v2/compras`) | **`Authorization: Bearer <token>`** |

Con el token pelado, la v2 contesta
`401 {"codigo":"NO_AUTORIZADO","mensaje":"Token ausente o mal formado."}`.
Ese 401 es la pista de que la ruta existe y el token esta bien: lo que falta es el `Bearer`.

## Una trampa que costo tres intentos

`urllib` (la libreria que viene con Python) recibe **403 de Cloudflare, error 1010**, en
todas las rutas, incluso las que funcionan. No es permiso ni token: Cloudflare le bloquea
el cliente por el User-Agent. **Con `requests` anda.** Si alguna vez da 403 con un cuerpo
que menciona cloudflare, es esto y no un problema de la cuenta.

## Los numeros de la cuenta

`id_empresa`: **5462** (BUENA VIDA, monotributista)

### Depositos (`GET /v2/depositos`)

| id_deposito | nombre | habilitado |
|---|---|---|
| **10752** | DEPOSITO SAN JORGE | si |
| **10754** | DEPOSITO EL TREBOL | si |
| 23322 | OLDIVIA S.A | si |
| 12755 | DEPOSITO OLDIVIA | no |

### Sucursales (`GET /v2/sucursales`)

| id_sucursal | nombre |
|---|---|
| 1 | CASA CENTRAL TATIANA |
| 2 | MELANI CARINA HUENS |
| 3 | OLDIVIA |
| 4 | FRANCISCO GABRIEL CARENA |

Las sucursales no se llaman igual que los depositos. Segun `app/dietetica.py` del otro
proyecto, **1 y 4 son el mismo mostrador de San Jorge y 2 es El Trebol**. No esta
verificado desde aca: antes de cargar una boleta hay que confirmar que par sucursal +
deposito corresponde a cada local.

### Personales (`GET /v2/personales`)

7 filas. Las que importan: `6341352` BUENAVIDA TATI ADRI (San Jorge),
`6440418` HUENS MELANI CARINA (El Trebol), `8450363` CARENA FRANCISCO.

## Lo que falta para poder cargar una boleta

`POST /v2/compras` pide, obligatorio: `fecha`, `id_deposito`, `id_empresa`, `id_personal`,
`id_proveedor`, `id_sucursal`, `nro_comprobante`, `productos`, `tipo_comprobante`.
Cada linea de `productos`: `cod_item`, `ctd`, `precio_unitario`.

Ya se tienen `id_empresa`, `id_deposito`, `id_sucursal`, `id_personal`. Faltan:

1. **`id_proveedor`** de cada distribuidora: `GET /v2/proveedores`.
2. **`tipo_comprobante`**: los valores que acepta, y cual usa Tati hoy cuando carga una
   boleta a mano. Lo decide el contador, no nosotros.
3. **Que par sucursal + deposito** es cada local, confirmado.
4. **Si `listar_compras` filtra por proveedor y numero de comprobante**, para el freno de
   duplicados. Si no filtra, se baja por fecha y se compara aca.

## El freno que no se puede olvidar

La API de Dux **no tiene DELETE**. Una compra cargada mal se arregla a mano adentro de Dux.
La primera carga real va con una boleta chica, y se mira en Dux antes de seguir.

Las lecturas (`GET`) no cambian nada: esta todo lo de arriba se saco con GET.

---

# Agregado el 2026-10-19: stock, renglones de compra y proveedores

## `GET /v2/stock`: el stock en vivo, por deposito

Existe y no estaba en el relevamiento anterior. Es **solo lectura**.

Hay que mandar **exactamente uno** de los dos: `id_deposito` o `cod_item`. Con
`id_deposito` se puede filtrar ademas por `item` (parte del nombre). `limit` maximo 50.

```
GET /v2/stock?id_deposito=10752&item=CHIA SEMILL
```

```json
{"id_deposito": 10752, "cod_item": "340", "item": "CHIA SEMILLLA X100G",
 "ctd_disponible": 31.7, "ctd_minima": 11.0, "ctd_ideal": 90.0,
 "ctd_transito": 0.0, "habilitado": true}
```

Tres cosas que importan:

- **`ctd_minima` y `ctd_ideal` ya existen adentro de Dux**, por deposito. La app tiene sus
  propios `stock_ideal_san_jorge` / `stock_ideal_el_trebol` en el catalogo.
- El stock se mueve solo (ese mismo producto medido el 16/10 tenia 35,7 y el 19/10 tiene
  31,7). **Cualquier pantalla que muestre stock lo tiene que pedir en el momento y decir a
  que hora lo leyo**, no mostrar el catalogo guardado.
- Hay stock negativo de verdad (`RODEZ GALLETAS ... -2.4`).

Pedir `cod_item` solo, sin `id_deposito`, devolvio `404 NO_ENCONTRADO` con el codigo `340`,
que si aparece filtrando por deposito. **Conviene pedir siempre por `id_deposito`.**

## `GET /v2/compras` necesita `incluir_detalle=true`

Sin ese parametro todas las compras vuelven con `items: []`. **No es que las compras no
tengan renglones: es el parametro.** El parametro se llama `incluir_detalle`, no
`trae_detalles` (ese es el de facturas de venta).

Una compra real, entera:

```json
{"id_compra": 6437413, "id_empresa": 5462, "id_sucursal": 2,
 "nro_comprobante": "8888888888888888888890448", "fecha": "2026-10-19",
 "proveedor": {"id_proveedor": 6421936, "razon_social": "DON KEFIR"},
 "personal": {"id_personal": 6440418, "nombre": "HUENS, MELANI CARINA"},
 "montos": {"monto_exento": 7600.0, "total": 7600.0, "monto_pendiente": 7600.0,
            "moneda": "ARS"},
 "estado_recepcion": "RECEPCIONADO",
 "items": [{"cod_item": "494", "ctd": 2.0, "ctd_recepcionada": 2.0,
            "precio_uni": 3800.0, "porc_iva": 0.0}]}
```

Ojo con los nombres: el proveedor viene como `razon_social` (no `proveedor`), el total
cuelga de `montos`, y el renglon usa `precio_uni` (al crear la compra el campo se llama
`precio_unitario`). `tipo_comprobante` no vino en la respuesta.

Filtros utiles para el freno de duplicados: `id_proveedor`, `nro_comprobante`,
`fecha_desde` + `fecha_hasta` (juntas; si no se mandan toma el mes en curso), `estado`
(EMITIDA / ANULADA), `cod_item`, `id_sucursal`. Como el `nro_comprobante` que pone Dux es
automatico, **el duplicado se busca por proveedor + fecha + total**, no por numero.

## `id_proveedor` de los distribuidores (243 proveedores en la cuenta)

| id_proveedor | proveedor |
|---|---|
| 6421916 | ALMACEN DEL CELIACO |
| 6421921 | BENSOR |
| 6421930 | CONSCIENCIA VEGANA |
| 6421934 | DARIDIET |
| 6421936 | DON KEFIR |
| 6421958 | MANDALA RAIZ |
| 6421972 | PEPINO |
| 6421973 | PLACER VEGANO |
| 6421977 | RAIZ |
| 10660786 | ZUCCHI |

**LA FAYETTE esta dos veces**: `9015667` y `9015746`. Antes de cargarle una boleta hay que
preguntar cual usa Tati.

## Escribir stock: lo que hay y lo que no

**No existe ningun endpoint de ajuste de stock, movimiento ni transferencia entre
depositos.** La seccion Stock de la v2 tiene un solo recurso, el `GET` de arriba.

`PUT /v2/items/{cod_item}` si acepta un array `stock` por deposito, con `id_deposito`,
`ctd_disponible`, `ctd_minima`, `ctd_ideal`, `ctd_inicial`. **No esta documentado si pisa el
stock o si solo sirve al crear el producto.** Ademas ese PUT pide obligatorios `cod_item`,
`costo_compra`, `id_moneda`, `id_personal`, `id_unidad_medida`, `item`, `porc_iva`,
`sucursales_habilitadas` y `tipo_producto`: si reemplaza el producto entero, un PUT
incompleto puede borrarle el costo o las listas de precio a un producto real.

**Si alguna vez se prueba, se prueba contra un producto descartable, nunca contra uno que
este a la venta.**

## Escribir stock: medido el 2026-10-19 contra un producto de prueba

Con el OK de Francisco se creo `ZZPRUEBAAPI1` ("ZZZ PRUEBA API - NO USAR - BORRAR") con
`POST /v2/items` y se probo contra ese. **Ningun producto real se toco.**

### El alta: el ejemplo minimo de la documentacion anda, agregarle campos no

```json
POST /v2/items
{"cod_item": "...", "item": "...", "tipo_producto": "SIMPLE", "id_personal": 8450363,
 "id_moneda": 1, "id_unidad_medida": 1, "porc_iva": 0, "costo_compra": 100.0,
 "sucursales_habilitadas": [{"id_sucursal": 1}]}
```

Eso devuelve `201`. Agregarle `id_rubro`, `descripcion` o `precios` devuelve
`400 ERROR_VALIDACION "Debe completar todos los campos requeridos."` sin decir cual falta.
El formato de `precios` que figura en el esquema (`importe` + `id_lista_precio_venta` +
`id_moneda`) **fue rechazado**; el formato bueno no se encontro.

### La cantidad de stock NO se puede escribir. El minimo y el ideal si.

| Lo que se mando en el array `stock` | Resultado |
|---|---|
| `ctd_disponible` | **400** `"El registro que desea eliminar posee otros registros asociados."` |
| `ctd_inicial` | **400**, el mismo error |
| los dos juntos, con todos los depositos listados | **400**, el mismo error |
| **solo `ctd_minima` y `ctd_ideal`** | **200, y se escribieron** (se leyeron despues con `GET /v2/stock`: minima 2, ideal 20) |
| `stock: []` | 200, no hace nada |

**Conclusion: Dux no deja fijar la cantidad de stock desde la API.** Lo unico que mueve la
cantidad es `POST /v2/compras`, y solo hacia arriba. Para bajar o para fijar un numero no
hay camino por API: se hace a mano adentro de Dux.

**Hallazgo aparte que sirve:** `ctd_minima` y `ctd_ideal` por deposito **si se pueden
escribir**. La app tiene sus propios `stock_ideal_san_jorge` / `stock_ideal_el_trebol` en el
catalogo; se podrian subir a Dux.

### El PUT no borra lo que no se manda

Un `PUT` con solo los 9 campos obligatorios devolvio 200 y el producto conservo sus 5 listas
de precio y sus 3 depositos. **No es un reemplazo total.** El error de arriba no es que borre
el producto: es que al mandar una cantidad de stock intenta rehacer los renglones de stock y
se lo frenan.

Igual: la documentacion no dice si el PUT de items es reemplazo o no (para clientes y
proveedores si lo dice: "Actualiza solo los campos que envies"). Lo de arriba es medido, no
documentado.

### `habilitado: false` no apaga el producto

El `PUT` con `habilitado: false` devuelve **200 y no hace nada**: el producto sigue
habilitado. Como tampoco hay `DELETE`, **el producto de prueba queda en el catalogo** y hay
que borrarlo o apagarlo a mano adentro de Dux.

## Cargar una compra: medido el 2026-10-20 con una compra de verdad

Con el OK de Francisco se creo un proveedor de prueba (`POST /v2/proveedores`, pide **solo**
`apellido_razon_social`) y se cargaron compras contra el producto `ZZPRUEBAAPI1`. Ningun
proveedor real recibio nada.

### Lo que contesta `tipo_comprobante`

| Valor mandado | Respuesta |
|---|---|
| `FACTURA A`, `FACTURA B`, `FACTURA C`, `FACTURA M`, `FACTURA E` | 400 `"Comprobante no reconocido."` |
| **`FACTURA`** | **aceptado** |

**La letra no va en `tipo_comprobante`: va adelante del `nro_comprobante`.**

Con un proveedor sin categoria fiscal, cualquier numero entra (`"PRUEBA-API-1"` entro). Con
un proveedor **RESPONSABLE_INSCRIPTO** y un numero sin letra, contesta
`400 "La letra ingresada para el comprobante es incorrecta"`. Con
`nro_comprobante: "A 0001-00000001"` entra.

Entonces, para una factura A de un distribuidor: `tipo_comprobante: "FACTURA"` y
`nro_comprobante: "A 00001-00024034"`, con la letra y el numero tal como figuran en el papel.

### La compra NO pisa el costo del producto

Es lo que habia que averiguar antes de cargar nada, porque las listas de precio de Buena
Vida son "SOBRE COSTO" y pisar el costo moveria los precios de gondola.

| | antes | despues |
|---|---|---|
| `costo` del producto | 100,00 | **100,00** |
| listas de precio | las 5 en 0 | **las 5 en 0** |
| stock en San Jorge | 0 | **2,5** |

Se repitio dos veces mas (2,5 -> 4,5 -> 7,5): **el stock suma exacto, los decimales andan,
y el costo no se mueve.** El riesgo del precio x10 no existe por este lado.

### Como queda la compra

```json
{"id_compra": 6443065, "id_sucursal": 4, "nro_comprobante": "PRUEBA-API-1",
 "fecha": "2026-10-20", "estado_recepcion": "RECEPCIONADO",
 "montos": {"monto_exento": 308.625, "total": 308.625, "monto_pendiente": 308.625},
 "items": [{"cod_item": "ZZPRUEBAAPI1", "ctd": 2.5, "ctd_recepcionada": 2.5,
            "precio_uni": 123.45}]}
```

- El `nro_comprobante` queda **tal como se manda**. El `8888888888888888888890448` que se ve
  en las compras viejas es lo que pone Dux cuando se carga desde su pantalla sin numero.
- `estado_recepcion` sale `RECEPCIONADO` solo.
- El IVA sale del `porc_iva` del producto: el de prueba tiene 0, por eso todo fue exento.

### Dos cosas sueltas que conviene tener anotadas

- **`GET /v2/proveedores?id_proveedor=X` ignora el filtro**: devuelve la primera pagina
  entera. Para encontrar un proveedor por id hay que recorrer la lista. El filtro
  `id_proveedor` de `GET /v2/compras` **si** funciona.
- `PUT /v2/proveedores/{id}` con `habilitado: false` devuelve
  `400 "Categoria Fiscal invalida"` si no se manda tambien
  `categoria_fiscal: "RESPONSABLE_INSCRIPTO"` (en mayusculas con guion bajo, no como lo
  devuelve el GET, que dice "Responsable Inscripto"). Con los dos campos, apaga.

### Lo que quedo en la cuenta y hay que borrar a mano

- Producto **`ZZPRUEBAAPI1`**, con 7,5 de stock en San Jorge. No se puede apagar por API.
- Proveedor **`29293856` "ZZZ PRUEBA API - NO USAR - BORRAR"**, ya **apagado**.
- **Cuatro compras de prueba** a ese proveedor, del 2026-10-20, por 308,63 / 100 / 100 /
  173,25. No hay DELETE: se borran adentro de Dux.
