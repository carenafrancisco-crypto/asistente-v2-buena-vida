# Consciencia V

**Estado userscript standalone: LEGACY - RESPALDO**
Flujo principal: extension Chrome con web-unified-content.js.
Usar este standalone solo si web-unified-content.js falla en ConscienciaV.

Estado relevamiento: proveedor web prioritario relevado. Comparte motor Odoo con Pepino, Babka y QTV.

## Flujo observado

1. Entrar a `https://conscienciav.adhoc.ar/shop`.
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
- Campo de cantidad en texto con clase `js_quantity`.

## Como probar

1. Abrir Consciencia V en Chrome y estar logueado.
2. Cargar `asistente_conscienciav.user.js` como userscript o pegarlo en consola.
3. Desde el dashboard, copiar la lista del pedido.
4. Pegar la lista en el panel del asistente.
5. Buscar, preparar cantidad y agregar al carrito.
