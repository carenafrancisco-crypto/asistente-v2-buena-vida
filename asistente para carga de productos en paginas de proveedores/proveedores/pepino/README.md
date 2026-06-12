# Distribuidora Pepino

**Estado userscript standalone: LEGACY - RESPALDO**
Flujo principal: extension Chrome con pepino-content.js (dedicado, mas completo).
Usar este standalone solo si pepino-content.js falla y la extension no alcanza.

Estado relevamiento: primer proveedor en analisis.

## Flujo observado

1. Entrar a `https://distribuidorapepino.com.ar/shop`.
2. Buscar producto desde la barra de busqueda.
3. Elegir el resultado correcto.
4. En la ficha del producto, definir cantidad.
5. Presionar `Agregar al carrito`.
6. Revisar `/shop/cart`.

## Reglas importantes

- El asistente no confirma la compra final.
- Si hay varios resultados parecidos, se debe confirmar el producto correcto.
- Si un producto esta agotado, se marca como pendiente.
- El carrito de Pepino muestra compra minima de $100.000.

## Datos utiles vistos en el HTML guardado

- Plataforma aparente: Odoo eCommerce.
- Ruta de carrito: `/shop/cart`.
- Ruta de actualizacion de carrito: `/shop/cart/update`.
- Productos con `data-product_id`, `data-product_sku`, nombre y precio.
- Algunos productos muestran stock maximo en el campo de cantidad.

## Como probar el asistente asistido

1. Abrir Pepino en Chrome y estar logueado.
2. Abrir la pagina de tienda o una ficha de producto.
3. Cargar el script `asistente_pepino.user.js` como userscript o pegarlo en consola.
4. Pegar el contenido de `datos/pedido_pepino_para_panel.txt` en el panel.
5. Usar `Buscar siguiente`.
6. Elegir el producto correcto si hay varias opciones.
7. Usar `Preparar cantidad` o `Agregar al carrito`.
8. Al terminar, abrir `Mi carrito` y revisar la orden antes de confirmar.

## Datos que todavia conviene relevar

- Ctrl+S de una ficha de producto con stock.
- Ctrl+S de una ficha de producto agotado.
- Ctrl+S del carrito con varios productos.
- Confirmacion de equivalencias para productos con muchas presentaciones.
