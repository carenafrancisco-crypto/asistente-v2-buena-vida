# Alimentos Zucchi

**Estado userscript standalone: LEGACY - RESPALDO**
Flujo principal: extension Chrome con web-unified-content.js.
Usar este standalone solo si web-unified-content.js falla en Zucchi.

Estado relevamiento: proveedor web prioritario relevado. Usa WooCommerce.

## Flujo observado

1. Entrar a `https://alimentoszucchi.com.ar/tienda/`.
2. Buscar o navegar hasta el producto correcto.
3. Ajustar cantidad en el campo numerico del listado.
4. Presionar `Añadir al carrito`.
5. Revisar carrito antes de confirmar.

## Datos utiles vistos en el HTML guardado

- Plataforma aparente: WooCommerce.
- Los productos del listado muestran `data-product_id`.
- El boton de compra usa `?add-to-cart=...`.
- El campo de cantidad usa `input.qty`.
- Los nombres incluyen codigo al inicio, por ejemplo `0001 ...`.

## Como probar

1. Abrir Zucchi en Chrome y estar logueado si hace falta.
2. Cargar `asistente_zucchi.user.js` como userscript o pegarlo en consola.
3. Desde el dashboard, copiar la lista del pedido de Zucchi.
4. Pegar la lista en el panel.
5. Buscar el producto correcto, preparar cantidad y agregar al carrito.
