# Subida de boletas: instrucciones para esta carpeta

Esta carpeta existe para una sola cosa: **que alguien abra una sesion aca, mande fotos de
las boletas que llegaron, y queden listas para cargar al stock de Dux.**

Si la sesion arranca aca, hace falta leer solo esto. Lo demas esta linkeado al final.

---

## Que es una boleta

Lo que manda el distribuidor junto con la mercaderia: remito, boleta, nota de pedido,
presupuesto o factura. **No importa como se llame el papel.** Es lo que llego de verdad, y
eso es lo que tiene que mover el stock.

**El papel gana siempre sobre el pedido que se habia hecho.** A veces mandan lo pedido, a
veces mandan lo que hay. Las cantidades salen del papel, nunca del pedido generado.

No son documentos fiscales. **No preguntar por facturas, ARCA, contador ni duplicados con la
factura que llegue despues.** Ya se pregunto y no importa: esto es reposicion de stock.

---

## Que hacer cuando Francisco o Tati mandan fotos

### 1. Guardar la foto

Las fotos que llegan al chat quedan en el disco (el harness dice la ruta de cada una).
Copiarlas a `../boletas/fotos/` con este nombre:

```
<fecha>_<distribuidor>_<numero>.jpg
2026-10-07_raiz_factura-A-00001-00024034.jpg
```

Si el papel tiene dos paginas, `_p1` y `_p2`. Anotarla en `../boletas/INDICE.md`.

### 2. Leer el papel y escribir el archivo

Un archivo por boleta en `../boletas/pendientes/`, con este formato exacto:

```json
{
  "schema_version": 1,
  "papel": {
    "distribuidor": "RAIZ",
    "id_proveedor": 6421977,
    "numero": "A 00001-00024034",
    "tipo": "FACTURA A",
    "fecha": "2026-10-07",
    "sucursal": "SAN JORGE",
    "total_impreso": 205104.46,
    "foto": "boletas/fotos/2026-10-07_raiz_factura-A-00001-00024034.jpg"
  },
  "renglones": [
    {
      "texto_papel": "LENTEJAS TURCAS (2,5 kg)",
      "cantidad_papel": 2.5,
      "precio_papel": 3579.69,
      "importe_papel": 8949.22,
      "porc_descuento": 0,
      "porc_iva": 21,
      "cod_item": "843",
      "item_dux": "LENTEJAS TURCAS X100G",
      "factor": 10,
      "motivo_factor": "el papel va por kilo y en Dux el producto es de 100 g",
      "estado": "listo"
    }
  ]
}
```

**Reglas del archivo:**

- `numero`: **con la letra adelante**, tal como figura en el papel (`A 00001-00024034`). Si
  el proveedor es responsable inscripto y falta la letra, Dux rechaza la carga.
- `sucursal`: `SAN JORGE` o `EL TREBOL`, con esas palabras exactas.
- `cantidad_papel`, `precio_papel` e `importe_papel`: **tal cual estan impresos**, sin
  convertir nada.
- `factor`: cuantas unidades de Dux entran por cada unidad del papel. Un kilo contra un
  producto `X100G` es `10`. La misma unidad es `1`.
  **La cuenta la hace el asistente**: nunca escribir la cantidad ya convertida.
- `porc_descuento`: la bonificacion de ese renglon, si la hay.
- `estado`: `listo`, `dudoso` o `sin-equivalencia`.

### 3. Encontrar el producto de Dux

El codigo que imprime el proveedor **no es** el codigo de Dux. Hay tres saltos:

```
codigo del proveedor -> ../datos/equivalencias_proveedores.json (por sku_proveedor)
                     -> producto de Buena Vida
                     -> cod_item de Dux (por nombre)
```

Si no hay equivalencia, buscar por nombre en el catalogo de Dux (`../datos/`, o
`GET /v2/items?item=<parte del nombre>`).

**Si hay mas de un candidato, o ninguno claro: `estado: "dudoso"` con una `nota` que diga
por que.** Nunca elegir solo. Un renglon dudoso no se carga y la pantalla lo muestra aparte.

Ojo con el tamano: Dux le pega el tamano al final del nombre
(`MAIZ FRITO MOSTAZA Y MIEL X100G`), asi que conviene comparar por prefijo.

### 4. Controlar las cuentas

Multiplicar cantidad x precio en cada renglon, restar la bonificacion, sumar todo y
comparar contra el total impreso. **Si no cierra, hay un numero mal leido: avisar y no
inventar.** El asistente hace este mismo control y frena la carga si no da.

### 5. Decir que esta listo

Avisar en el chat: cuantos renglones quedaron listos, cuantos dudosos y por que.
Despues **la persona abre el asistente y da el OK ahi**. 

---

## Lo que NO hay que hacer

- **No cargar la compra desde la terminal.** El OK se da en la pantalla del asistente, mirando
  lo que va a pasar. Esa es toda la idea.
- **No tocar `../datos/equivalencias_proveedores.json`** sin que lo pidan, y nunca pisar un
  registro con `origen: confirmado_por_usuario` o `manual_tati`.
- **No inventar un producto de Dux** para que el renglon quede "listo".
- **La API de Dux no tiene DELETE.** Una compra cargada mal se arregla a mano adentro de Dux.
  Por eso todo el cuidado va antes.

---

## Datos que siempre hacen falta

| | |
|---|---|
| Deposito SAN JORGE / EL TREBOL | 10752 / 10754 |
| Sucursal SAN JORGE / EL TREBOL | 4 / 2 |
| `tipo_comprobante` | siempre `FACTURA` (lo pone el asistente) |

`id_proveedor` de los distribuidores: estan en
`../../../API DE DUX - la v2, medido contra la cuenta real.md`. Si falta uno,
`GET /v2/proveedores` y recorrer la lista (el filtro `id_proveedor` no funciona).

## Para leer si hace falta mas detalle

- `../BOLETAS - lo medido con la boleta de Pepino del 28-09.md` - las conversiones de unidad
  y donde se rompe la cadena.
- `../../../API DE DUX - la v2, medido contra la cuenta real.md` - todo lo medido de la API.
- `../tasks/todo.md` - en que estado esta esto.
