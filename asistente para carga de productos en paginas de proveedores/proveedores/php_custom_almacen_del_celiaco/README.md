# Almacen del Celiaco

Motor: `php_custom`

Objetivo inicial:

- buscar productos;
- abrir ficha correcta;
- preparar/cargar cantidad;
- extraer catalogo completo;
- dejar carrito listo sin finalizar compra.

Endpoints HAR observados:

- `GET /json/articulos.json`
- `POST /index.php` con `textBuscador` / `bus`
- `POST /add_carrito.php` con `action=ajax&cod=<codigo>&cant=<cantidad>`

Reglas:

- usar sesion del navegador;
- no finalizar compra;
- no confirmar equivalencias automaticamente.
