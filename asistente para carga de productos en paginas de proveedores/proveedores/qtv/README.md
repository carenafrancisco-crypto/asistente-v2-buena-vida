# Distribuidora QTV

**Estado userscript standalone: LEGACY - RESPALDO**
Flujo principal: extension Chrome con web-unified-content.js.
Usar este standalone solo si web-unified-content.js falla en QTV.

Estado relevamiento: proveedor web relevado. Comparte motor Odoo con Pepino, Babka y Consciencia V.

## Flujo observado

1. Entrar a `https://distribuidoraqtv.com.ar/shop`.
2. Buscar producto desde la barra de busqueda.
3. Elegir el resultado correcto.
4. En listado o ficha, definir cantidad.
5. Presionar `Agregar al carrito`.
6. Revisar `/shop/cart`.

## Datos utiles vistos en el HTML guardado

- Plataforma aparente: Odoo eCommerce.
- Ruta de carrito: `/shop/cart`.
- Ruta de actualizacion: `/shop/cart/update`.
- Buscador con `input[name="search"]` y `.oe_search_box`.
- Flujo compatible con el asistente asistido de Odoo.

## Como probar

1. Abrir QTV en Chrome y estar logueado.
2. Cargar `asistente_qtv.user.js` como userscript o pegarlo en consola.
3. Desde el dashboard, copiar la lista del pedido de QTV.
4. Pegar la lista en el panel del asistente.
5. Buscar, preparar cantidad y agregar al carrito.
