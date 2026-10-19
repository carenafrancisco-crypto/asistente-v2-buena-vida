# Cargar boletas de proveedor al stock de Dux: lo que se midio

Medido el 2026-10-16 sobre una boleta real de Pepino (Nro 00052779, 28/09/2026, San Jorge,
2 paginas, 25 renglones, total $638.490,17) y contra la cuenta real de Dux.

Nada se escribio en Dux. Todo lo de abajo salio de `GET`.

---

## 1. El freno de las cuentas funciona

Se leyo la foto, se multiplico cantidad x precio en cada renglon y se sumo todo:

- 25 renglones, **los 25 dan**
- suma de los totales: **638.490,17**
- total impreso en la boleta: **638.490,17**
- diferencia: **0,00**

Sirve como control de lectura: si un digito se lee mal, la suma no cierra y se frena.

## 2. La boleta trae el codigo del proveedor

Pepino imprime su SKU entre corchetes en cada renglon: `[SECHIBS001]`, `[VABICSBS1]`.
Eso saca la adivinanza por nombre del primer salto.

**Pero el codigo de Pepino NO es el codigo de Dux.** Dux usa los suyos (`340`, `1583`,
`,1`). Son tres saltos:

```
[SECHIBS001]  lo que imprime la boleta
   -> equivalencias_proveedores.json   (por sku_proveedor, exacto)
   -> producto de Buena Vida
   -> cod_item de Dux                  (por nombre)
```

### Cuanto llega, medido sobre los 24 productos de esta boleta

| | |
|---|---|
| Llegan hasta el `cod_item` de Dux | **15** |
| Sin equivalencia guardada | 5 |
| Nombre ambiguo (2 candidatos en Dux) | 3 |
| No esta en Dux | 1 |

**El nombre de Dux lleva el tamano pegado al final** y el de las equivalencias no:
`MAIZ FRITO MOSTAZA Y MIEL` contra `MAIZ FRITO MOSTAZA Y MIEL X100G`. Comparando solo
exacto llegaban 8; aceptando que Dux agregue el tamano al final, llegan 15. Cuando hay mas
de un candidato se marca ambiguo y no se carga: nunca se elige solo.

## 3. Lo mas importante: Pepino vende por kilo, Dux tiene el producto en X100G

Este es el problema de verdad, y es el mismo de las cajas que ya costo caro en los carritos.

| Renglon de la boleta | Vienen | **Entran a Dux** | Costo por unidad |
|---|---|---|---|
| Semillas de Chia x 1kg | 8 | **80** | 522,39 |
| Tutucas x 200grs | 20 | **40** | 596,17 |
| Castanas de Caju enteras x 1kg | 3 | **30** | 1.519,43 |
| Bicarbonato de sodio x 1kg | 2 | **20** | 302,82 |
| Pasas de Uva Jumbo x 1kg | 4 | **40** | 592,93 |
| Zapallo AA x 1kg | 4 | **40** | 1.945,50 |
| Mani con Cascara x 1kg | 1 | **10** | 422,46 |
| Bananas Chips x 1kg | 2 | **20** | 1.077,25 |
| Maiz frito mostaza y miel x 1kg | 1 | **10** | 1.089,54 |
| Maiz frito barbacoa x 1kg | 1 | **10** | 1.171,07 |
| Aceite de Oliva 500ml x 1u | 3 | 3 | 12.124,56 |
| Aceite de Oliva 1L x 6u | 1 | **6** | 6.622,49 |

Cargar "8" en vez de "80" deja el stock diez veces abajo, y el stock es lo que alimenta el
pedido siguiente. La conversion la calcula `package_size_from_title` leyendo los dos
titulos: el de la boleta y el de Dux. 12 de 14 salen limpias.

**Las dos que no, se marcan y no se cargan:**

- *Pasta de Mani x 360grs* contra `NUTZ PASTA DE MANI 380G`: da 2,84, no es entero.
  O el renglon de Dux dice mal el tamano, o son dos productos distintos.
- *Barritas de Caju 50grs x 12u x 1 caja*: el renglon de Dux
  (`QUE LO PALEO CASTANAS DE CAJU Y CHOCO SEMIAMARGO`) no dice tamano, asi que no hay con
  que dividir.

### Un error propio, anotado para no repetirlo

`package_size_from_title` devuelve `value` **ya multiplicado** por el pack: para
"1L x 6u" devuelve `value 6, multiplier 6`. Multiplicar `value * multiplier` da 36 en vez
de 6: seis veces el stock, en silencio. **El factor es `value / value_de_dux`, el
`multiplier` no se toca.**

## 4. Los numeros de Dux que hacian falta

| | |
|---|---|
| `id_proveedor` PEPINO | **6421972** |
| `id_proveedor` CONSCIENCIA VEGANA | **6421930** |
| `id_empresa` | 5462 |
| Deposito SAN JORGE / EL TREBOL | 10752 / 10754 |

**`id_sucursal` 2 = El Trebol**, confirmado contra una compra real (su `personal` dice
"BUENA VIDA, EL TREBOL"). San Jorge todavia no esta confirmado del mismo modo.

## 5. Esto es reposicion de stock, no contabilidad

**Resuelto por Francisco el 2026-10-19.** Estos papeles no son facturas de ARCA y no hay
que tratarlos como tales:

- Son lo que el distribuidor **mando de verdad**, dias despues del pedido. A veces manda lo
  pedido, a veces manda lo que hay. **El papel gana siempre sobre el pedido generado**: las
  cantidades salen del papel, nunca del pedido.
- Se cargan **como compra**, con el numero que trae el papel en `nro_comprobante`.
- Ninguno de los 59 endpoints de Dux es un ajuste de stock. `POST /v2/compras` con
  `id_deposito` es la unica forma de que la mercaderia entre al deposito, asi que por ahi va.

**No volver a frenar la carga** por que el papel diga "Pedido" o "Documento no valido como
factura". Ya se pregunto y no importa.

### Correccion: las compras de Dux SI tienen renglones

Lo que decia antes este documento ("ninguna de las 20 compras trae items") era un error mio
de parametro, no un dato de la cuenta. `GET /v2/compras` **necesita `incluir_detalle=true`**
para devolver los renglones. Sin ese parametro vienen `items: []` siempre.

Medido el 2026-10-19 sobre una compra real de ese mismo dia (DON KEFIR, El Trebol): trae
`items` con `cod_item`, `ctd`, `ctd_recepcionada`, `precio_uni`, `porc_iva`.
**Hoy las compras ya se cargan con detalle de productos.** Cargar con renglones no es una
practica nueva: es la que ya usan.

El `nro_comprobante` automatico (`8888888888888888888890448`) es lo que pone Dux cuando se
carga desde su pantalla sin numero. Para el freno de duplicados sirve filtrar
`GET /v2/compras` por `id_proveedor` + `fecha_desde`/`fecha_hasta` y comparar el total.

### Lo unico que si frena

**Un papel sin nombre de distribuidor no se carga.** Sin proveedor no hay `id_proveedor`, y
sin eso Dux rechaza la compra. Varios de los papeles escritos a mano no dicen de quien son:
en ese caso **se pregunta**, no se adivina. El indice de `boletas/INDICE.md` los tiene
separados por eso.

## 6. El freno que no se puede olvidar

La API de Dux **no tiene DELETE**. Una compra cargada mal se arregla a mano adentro de Dux.
La primera carga real va con una boleta chica, y se mira en Dux antes de seguir.
