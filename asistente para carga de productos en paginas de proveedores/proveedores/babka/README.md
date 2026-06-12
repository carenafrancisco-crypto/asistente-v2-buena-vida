# Distribuidora Babka

**Estado userscript standalone: LEGACY - RESPALDO**
Flujo principal: extension Chrome con web-unified-content.js.
Usar este standalone solo si web-unified-content.js falla en Babka.

Estado relevamiento: segundo proveedor web relevado. Comparte motor Odoo con Pepino.

## Flujo observado

1. Entrar a `https://www.babkadistribuidora.com.ar/shop`.
2. Buscar producto desde la barra de busqueda.
3. Elegir el resultado correcto.
4. En listado o ficha, definir cantidad.
5. Presionar `Agregar al carrito`.
6. Revisar `/shop/cart`.

## Reglas importantes

- El asistente no confirma la compra final.
- Si hay varios resultados parecidos, se debe confirmar el producto correcto.
- Si el producto figura agotado, se marca como pendiente.
- El HTML guardado muestra productos con tope maximo de stock en el campo de cantidad.

## Datos utiles vistos en el HTML guardado

- Plataforma aparente: Odoo eCommerce.
- Ruta de carrito: `/shop/cart`.
- Ruta de actualizacion de carrito: `/shop/cart/update`.
- Productos con `data-product_id`, `data-product_sku`, nombre y precio.
- Productos agotados marcados con clase `out_of_stock_img_blur`.
- El buscador usa `input[name="search"]` y `.oe_search_box`.

## Como probar el asistente asistido

1. Abrir Babka en Chrome y estar logueado.
2. Abrir la pagina de tienda o una ficha de producto.
3. Cargar `asistente_babka.user.js` como userscript o pegarlo en consola.
4. Desde la app local, abrir un pedido de Babka y copiar la lista.
5. Pegar la lista en el panel del asistente.
6. Usar `Buscar siguiente`.
7. Elegir el producto correcto si hay varias opciones.
8. Usar `Preparar cantidad` o `Agregar carrito`.
9. Al terminar, abrir `Mi carrito` y revisar la orden antes de confirmar.
