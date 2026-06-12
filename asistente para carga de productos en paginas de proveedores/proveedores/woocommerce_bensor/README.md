# Bensor Distribuidora

Motor: `woocommerce_flatsome`

Objetivo inicial:

- buscar por AJAX Flatsome;
- agregar al carrito con nonce cuando exista;
- caer a modo visual asistido si falla el nonce.

Endpoints HAR observados:

- `GET /wp-admin/admin-ajax.php?action=flatsome_ajax_search_products&query=<termino>`
- `GET /?product_cat=&s=<termino>&post_type=product`
- `POST /?wc-ajax=wooaa_add_to_cart`

Reglas:

- no persistir nonces fuera de la sesion;
- no finalizar compra;
- usar fallback visual si el endpoint cambia.
