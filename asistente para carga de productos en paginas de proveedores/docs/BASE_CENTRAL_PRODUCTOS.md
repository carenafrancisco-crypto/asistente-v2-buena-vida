# Base central de productos y proveedores

El asistente debe tener una base propia, separada de cada pedido puntual.

## Fuente de productos Buena Vida

Los productos propios salen de Dux.

El generador local ya actualiza Excel/Google Sheets desde la API de Dux:

- productos habilitados;
- codigos internos;
- stock real por deposito/localidad;
- costo Dux;
- configuracion manual de proveedor;
- stock ideal por sucursal.

Para el asistente, esa informacion se convierte en un catalogo interno Buena Vida.

## Fuente viva por API

El asistente puede leer Dux directamente usando el `DUX_TOKEN` que ya existe en:

```text
app local\.env
```

El token no debe mostrarse, imprimirse ni guardarse en archivos del asistente.

Script inicial:

```text
scripts/importar_catalogo_dux.py
```

## Entidades principales

### Producto Buena Vida

Representa como existe el producto dentro del negocio.

Campos esperados:

- `codigo`
- `producto`
- `proveedor`
- `proveedor_2`
- `stock_ideal_san_jorge`
- `stock_ideal_el_trebol`
- `origen`: Dux / Stock sheet / Excel

### Catalogo de proveedor

Representa como figura un producto en la pagina del proveedor.

Campos esperados:

- `proveedor`
- `product_id`
- `sku`
- `nombre`
- `url`
- `precio`
- `moneda`
- `imagen`
- `pagina_origen`

### Equivalencia

Une un producto Buena Vida con un producto del proveedor.

Campos esperados:

- `proveedor`
- `codigo_buena_vida`
- `producto_buena_vida`
- `proveedor_product_id`
- `proveedor_sku`
- `proveedor_nombre`
- `proveedor_url`
- `busqueda_usable`
- `confianza`
- `estado`: confirmado / sugerido / pendiente / descartado
- `actualizado_en`

## Flujo correcto

```text
Dux
  -> Generador de pedidos actualiza Stock/Google Sheets
  -> Asistente importa catalogo Buena Vida

Proveedor web
  -> Extension recolecta catalogo del proveedor
  -> Asistente guarda catalogo del proveedor

Catalogo Buena Vida + Catalogo proveedor
  -> Matcher automatico
  -> Equivalencias sugeridas
  -> Usuario confirma solo dudas
  -> Equivalencias confirmadas

Pedido semanal/extraordinario
  -> Usa equivalencias confirmadas
  -> Arma carrito
```

## Regla permanente de aprendizaje

La extension no debe trabajar como un asistente aislado por proveedor.

La memoria real del sistema no vive en el chat ni en prompts temporales. Vive en archivos persistidos dentro de `datos/` y en el codigo que los lee y actualiza.

Cada proveedor tiene su propia memoria ordenada por `proveedor_key`:

- `catalogo_<proveedor>_aprendido.json`: productos reales recolectados desde la web del proveedor.
- `equivalencias_proveedores.json`: equivalencias sugeridas y confirmadas entre Buena Vida/Dux y cada proveedor.
- `pedido_actual_asistente.json`: pedido activo enriquecido con las equivalencias disponibles.

El motor tecnico (`odoo`, `woocommerce`, `excel`, `whatsapp`, `email`) sirve para saber como operar la pagina o canal, pero nunca debe usarse como identidad del proveedor. QTV, Babka y Consciencia V pueden compartir motor Odoo, pero sus catalogos y equivalencias son separados.

Flujo obligatorio:

1. `Actualizar catalogo` guarda o actualiza el catalogo del proveedor activo.
2. `Traer pedido desde asistente` pide al servidor el pedido enriquecido con equivalencias confirmadas y sugerencias calculadas desde ese catalogo.
3. `Confirmar equiv.` convierte una sugerencia en aprendizaje firme para futuros pedidos.
4. `Pedido automatico` solo puede usar equivalencias confirmadas por una persona.
5. El boton `Actualizar Dux` refresca la base central general desde la API de Dux y alimenta el mapa global de productos.

Campos que conviene conservar cuando el proveedor los entregue:

- `sku`
- `precio`
- `descripcion`
- `url`

## Merge recomendado

Para productos Buena Vida conviene combinar:

- Dux API: codigo, nombre, stock real por deposito, costo, proveedor Dux si existe.
- Hoja Stock del generador: proveedor operativo, proveedor 2, stock ideal por sucursal.

El proveedor operativo puede diferir del proveedor cargado en Dux, por eso no hay que reemplazar ciegamente uno con otro.

## Por que esto importa

El pedido de una semana solo contiene algunos productos.  
La base central permite aprender una vez y reutilizar siempre.

Si aparece un producto nuevo en Dux o en un proveedor:

1. entra como pendiente;
2. se busca/corrige manualmente una vez;
3. queda aprendido para futuros pedidos.
