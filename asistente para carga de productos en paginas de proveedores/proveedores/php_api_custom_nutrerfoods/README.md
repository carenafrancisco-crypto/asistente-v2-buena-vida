# Nutrer Foods

Motor: `php_api_custom`

Objetivo inicial:

- buscar productos por endpoint;
- abrir ficha correcta;
- agregar al carrito sin finalizar compra;
- extraer catalogo por categorias o buscador.

Endpoints HAR observados:

- `GET /buscador/getProductosBuscador/<termino>/0`
- `GET /index/getProductoDeAgrupador/<id>`
- `GET /carrito/getPedidoActual`
- `POST /carrito/addProducto` con `producto=<id>&cantidad=<cantidad>`

Reglas:

- usar sesion abierta del navegador;
- no cerrar compra;
- dejar pendientes cuando haya dudas.
