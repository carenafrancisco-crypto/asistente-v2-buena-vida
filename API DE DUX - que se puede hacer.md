# La API de Dux: que da y que deja hacer

Relevado el 2026-09-14 leyendo la documentacion publica
(https://developers.duxsoftware.com.ar). **No se consulto la cuenta real de Buena Vida.**

Son 59 endpoints. Abajo esta todo, y despues las tres conclusiones que importan.

---

## 1. Lo que se puede LEER

### Ventas (lo que hacia falta para los pedidos)

| Endpoint | Que trae |
|---|---|
| `GET /v2/facturas` | Facturas de venta |
| `GET /v2/pedidos` | Pedidos |
| `GET /v2/presupuestos` | Presupuestos |
| `GET /v2/remitos_venta` | Remitos de venta |
| `GET /v2/facturas/{id}/validacion` | Estado de validacion en AFIP |

**`GET /v2/facturas` es el que sirve para saber la rotacion.** Acepta:

- `fecha_desde` y `fecha_hasta` (yyyy-MM-dd)
- `id_sucursal` -> **se puede pedir por sucursal por separado**
- `trae_detalles=true` -> **devuelve los renglones de cada factura**
- `estado` (EMITIDA / ANULADA / VENCIDA), `anulada`, `id_cliente`
- `offset` y `limit` (maximo 50 por llamada)

Con `trae_detalles=true`, cada factura trae un array `detalles` con:
`cod_item`, `item`, `descripcion`, `ctd` (la cantidad), `precio_uni`, `porc_desc`, `porc_iva`.

`cod_item` + `ctd` + la sucursal + la fecha es exactamente lo que falta para calcular
cuanto se vende de cada producto por mes en cada sucursal.

### Compras y gastos

| Endpoint | Que trae |
|---|---|
| `GET /v2/compras` | Comprobantes de compra |
| `GET /v2/ordenes_compra` | Ordenes de compra |
| `GET /v2/gastos` | Comprobantes de gasto |
| `GET /v2/gastos_servicios` | Gastos y servicios |

### Plata

| Endpoint | Que trae |
|---|---|
| `GET /v2/cobros` | Cobros de clientes |
| `GET /v2/pagos` | Pagos a proveedores |

### Productos, clientes, proveedores

| Endpoint | Que trae |
|---|---|
| `GET /v2/items` | Productos y stock (es el unico que usamos hoy) |
| `GET /v2/clientes` | Clientes |
| `GET /v2/proveedores` | Proveedores |

### Tablas de referencia

`depositos`, `empresas`, `sucursales`, `personales`, `provincias`, `localidades`,
`rubros`, `sub_rubros`, `percepciones_impuestos`, `listas_precio_venta`,
`etiquetas_pedido`, `etiquetas_venta`.

---

## 2. Lo que se puede ESCRIBIR

Esto contesta lo del otro proyecto. **La API no es solo de lectura: crea y modifica.**

| Accion | Endpoint |
|---|---|
| Crear factura de venta | `POST /v2/facturas` |
| Crear pedido | `POST /v2/pedidos` |
| Crear presupuesto | `POST /v2/presupuestos` |
| Modificar presupuesto | `PUT /v2/presupuestos` |
| Crear remito de venta | `POST /v2/remitos_venta` |
| Registrar compra | `POST /v2/compras` |
| Crear orden de compra | `POST /v2/ordenes_compra` |
| Modificar orden de compra | `PUT /v2/ordenes_compra` |
| Registrar gasto | `POST /v2/gastos` |
| Crear gasto o servicio | `POST /v2/gastos_servicios` |
| Modificar gasto o servicio | `PUT /v2/gastos_servicios` |
| Registrar cobro de cliente | `POST /v2/cobros` |
| Registrar pago a proveedor | `POST /v2/pagos` |
| Crear cliente | `POST /v2/clientes` |
| Modificar cliente | `PUT /v2/clientes` |
| Crear proveedor | `POST /v2/proveedores` |
| Modificar proveedor | `PUT /v2/proveedores` |
| Crear producto | `POST /v2/items` |
| Modificar producto | `PUT /v2/items/{cod_item}` |
| **Alta masiva de productos** | `POST /v2/items/batch` |
| Estado del alta masiva | `GET /v2/items/batch/{id_proceso}` |

**Lo que NO hay:** ningun `DELETE`. Nada se borra por API. Para anular una factura esta el
filtro `anulada`, asi que la anulacion existe como estado, pero no como borrado.

**Facturar emite en AFIP de verdad.** `POST /v2/facturas` devuelve CAE/CAI y hay un endpoint
aparte para consultar el estado de validacion. Eso no es una prueba: es un comprobante fiscal.

**El batch de items es lo mas interesante para migrar o actualizar catalogos**: se encola y
se consulta el estado con el `id_proceso`, en vez de mandar miles de llamadas sueltas.

---

## 3. Lo que NO hay

**No hay endpoints de informes.** No existe "dame el ranking de productos vendidos" ni
"ventas por mes". Los informes que se ven en la pantalla de Dux no estan expuestos.

Eso no es un problema para lo que necesitamos: se arma solo, bajando `facturas` con
`trae_detalles=true` y sumando por `cod_item`. Pero significa que el calculo lo hacemos
nosotros y lo guardamos nosotros.

---

## 4. Limites

**API v2 (la actual): 5 llamadas por segundo.** El cupo se reinicia cada segundo.
Devuelve tres headers utiles: `X-RateLimit-Limit`, `X-RateLimit-Remaining`,
`X-RateLimit-Reset`. Si te pasas: `429` con un header `Retry-After` que dice cuantos
segundos esperar. Recomiendan espaciar 200 ms.

**API v1 (la vieja): 150 llamadas cada 30 minutos**, y un intervalo minimo entre llamadas
que depende del token (el ejemplo de la documentacion son 5 segundos).

---

## 5. Las tres conclusiones

### a) Si, se puede saber la rotacion. Encaja exacto.

`GET /v2/facturas` con `fecha_desde`, `fecha_hasta`, `id_sucursal` y `trae_detalles=true`
da producto, cantidad, sucursal y fecha. Es literalmente el dato que falta para C-014.

Cuenta gruesa de cuanto tarda: el maximo por llamada son 50 facturas. Con 5 llamadas por
segundo, 6 meses de facturas se bajan en minutos, no en horas. **No esta medido contra la
cuenta real**, porque no se cuantas facturas por dia hace Buena Vida.

### b) Estamos usando la API vieja

`app web/app/services/dux_sync_service.py` apunta a
`https://erp.duxsoftware.com.ar/WSERP/rest/services` y llama al endpoint `items`.
Esa es la **v1**: 150 llamadas cada 30 minutos.

La v2 permite 5 por segundo. Migrar el sync de stock a v2 lo haria muchisimo mas rapido,
y es cambiar la URL base y revisar el formato de la respuesta.

**Verificar antes de tocar**: la documentacion nueva no muestra la URL base de v2, solo las
rutas `/v2/...`. Hay que confirmarla contra la cuenta real o preguntarle a Dux.

### c) Se puede escribir, y eso abre otra cosa

Hoy el asistente arma el carrito en la web del proveedor y Tati compra a mano. Con
`POST /v2/ordenes_compra` se podria ademas **dejar la orden de compra cargada en Dux**,
asi el pedido queda registrado en el sistema del negocio sin cargarlo dos veces.

Eso es una decision de Francisco y Tati, no mia. Lo anoto como posibilidad, no como plan.

---

## 6. Antes de escribir algo en Dux, leer esto

Escribir en Dux no es como cargar un carrito. **Un carrito se vacia; una factura emitida
va a AFIP.** Las reglas que me pongo:

1. **Nunca un POST ni un PUT sin que Francisco o Tati lo pidan para ese caso concreto.**
   No alcanza con "ya me diste permiso para Dux".
2. **Probar primero contra algo que no sea una venta real.** Un presupuesto o una orden de
   compra se puede revisar; una factura ya tiene CAE.
3. **No hay DELETE.** Lo que se crea mal, se arregla a mano en Dux.
4. La lectura es segura: ningun `GET` cambia nada.

---

Fuentes:
- https://developers.duxsoftware.com.ar/llms.txt (indice completo)
- https://developers.duxsoftware.com.ar/reference/listar_facturas.md
- https://developers.duxsoftware.com.ar/reference/rate-limit.md
