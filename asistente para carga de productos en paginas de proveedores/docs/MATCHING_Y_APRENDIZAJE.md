# Matching y aprendizaje de productos

El problema principal no es hacer clic: es saber que producto Buena Vida corresponde a que producto del proveedor.

Ejemplo:

```text
Producto interno: ABEJA REAL MIEL PURA 1K
Producto Pepino:  Miel Liquida x 1 kg - Abeja Real
Busqueda util:   MIEL abeja
```

## Estrategia por proveedor

Cada proveedor debe tener:

- catalogo conocido del proveedor;
- equivalencias confirmadas;
- reglas de busqueda;
- productos pendientes de resolver.

La base de productos Buena Vida se importa desde Dux/Stock, no desde un pedido puntual.

La conversación con Codex no es fuente de verdad del sistema. La fuente de verdad es lo guardado en `datos/` y el codigo que lo interpreta.

## Capas del matching

1. **Equivalencia confirmada**
   Si ya sabemos que producto usar, se usa directo.

2. **Catalogo del proveedor**
   Se busca en un catalogo extraido de la web del proveedor.

3. **Busqueda inteligente**
   Si no hay match exacto, se genera una busqueda mas corta con palabras distintivas.

4. **Correccion manual**
   Si sigue sin encontrarse, Tati o quien cargue puede escribir la busqueda correcta.

5. **Aprendizaje confirmado**
   El aprendizaje no debe ocurrir automaticamente al agregar al carrito. La persona puede estar probando,
   equivocarse de producto o revisar una pagina. Solo se guarda cuando aprieta el boton explicito
   **Confirmar equiv.**.

   Cuando se confirma una equivalencia, se guarda:

```json
{
  "codigo_buena_vida": "5510",
  "producto_buena_vida": "ABEJA REAL MIEL PURA 1K",
  "proveedor": "PEPINO",
  "sku_proveedor": "MILSPT1KG001",
  "producto_proveedor": "Miel Solida x 1kg - Abeja Real",
  "url_proveedor": "https://distribuidorapepino.com.ar/..."
}
```

La proxima vez, el asistente usa esa equivalencia antes de buscar.

La base estable queda en:

```text
datos/equivalencias_proveedores.json
```

## Catalogos por proveedor

Cada proveedor tiene su propio catalogo aprendido:

- `catalogo_pepino_aprendido.json`
- `catalogo_qtv_aprendido.json`
- `catalogo_zucchi_aprendido.json`
- `catalogo_<proveedor>_aprendido.json`

El motor tecnico no es identidad. QTV, Babka y Consciencia V pueden ser Odoo, pero no comparten memoria de productos.

Cuando se toca **Actualizar catalogo**, el asistente guarda productos del proveedor activo. Cuando se toca
**Traer pedido desde asistente**, el servidor cruza el pedido con:

- equivalencias confirmadas;
- sugerencias ya guardadas;
- candidatos nuevos calculados desde el catalogo aprendido de ese proveedor.

Las sugerencias nuevas se guardan en `equivalencias_proveedores.json` con `proveedor_key`, `estado`,
`confianza` y `requiere_revision`. La confirmacion manual convierte esa sugerencia en aprendizaje firme.

## Regla operativa

No se debe pedir a Tati que resuelva todos los productos. Solo debe intervenir cuando:

- no hay match confiable;
- hay varias presentaciones posibles;
- el producto esta agotado;
- el proveedor cambio el nombre o la presentacion.

La regla para Tati es:

1. Si el sugerido es correcto, puede abrirlo y cargar cantidad.
2. Si busca manualmente, primero entra a la ficha exacta del producto.
3. **Preparar cantidad**, **Agregar carrito** y **Confirmar equiv.** no deben usarse desde una lista de resultados.
4. Si quiere dejarlo aprendido para siempre, toca **Confirmar equiv.** estando en la pagina correcta.
5. **Agregar carrito** no aprende nada por si solo.

## Cantidades y presentaciones

El pedido interno puede decir `3.5 kg`, pero la web del proveedor puede vender una bolsa cerrada de `3kg`.
En ese caso el campo de cantidad del proveedor no siempre representa kilos: representa unidades de esa presentacion.

Regla inicial del asistente:

- Si el pedido no tiene unidad, usa el numero como unidades.
- Si el pedido no tiene unidad pero el producto confirmado del proveedor es un pack (`x 3u`, `x 6u`, etc.),
  interpreta el numero del pedido como unidades internas y carga la cantidad de packs necesaria.
- Si el pedido tiene unidad (`kg`, `g`, `l`, `ml`) y la ficha del proveedor indica una presentacion, convierte a unidades.
- Si la conversion no es exacta, prepara la cantidad redondeada y pide confirmacion antes de agregar desde el asistente.

Regla comercial confirmada por Tati:

- Cuando el pedido requiere mas de una unidad o varios kilos, y existe una presentacion mayor confirmada
  como equivalente, se usa la presentacion mayor porque suele tener mejor precio por kilo/unidad.
- La equivalencia confirmada manualmente manda sobre el parecido textual. Si Tati confirma un pack de 3
  como equivalencia, el asistente debe preparar packs, no unidades sueltas.

Ejemplo:

```text
Pedido Buena Vida: ARANDANOS ROJOS | 3.5 kg
Producto Pepino: Arandanos Ocean Spray USA x 3kg
Cantidad a cargar en Pepino: 1 unidad
```

```text
Pedido Buena Vida: MACA KALLPA X500 | 3
Producto Pepino: Maca x 500grs x 3u
Cantidad a cargar en Pepino: 1 pack
```

```text
Pedido Buena Vida: MANI CON CHOCOLATE | 3
Producto Pepino: Mani con chocolate semi amargo x 1kg x 3u
Cantidad a cargar en Pepino: 1 pack
```

## Pedido automatico

El pedido automatico existe solo para productos ya confirmados.

Reglas:

- **Pedido automatico** no usa sugerencias automaticas ni matches medios.
- Solo toma productos con equivalencia confirmada por una persona.
- Si la cantidad no se puede convertir de forma exacta a unidades del proveedor, queda pendiente.
- Si no encuentra campo de cantidad o boton de agregar, queda pendiente.
- La compra final siempre se revisa desde el carrito.

## Datos que se guardan

Cuando el proveedor los expone, el sistema conserva tambien:

- `sku`
- `precio`
- `descripcion`
- `url`
