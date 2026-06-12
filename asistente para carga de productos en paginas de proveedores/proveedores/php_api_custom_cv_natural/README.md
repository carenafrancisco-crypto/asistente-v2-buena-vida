# CV Natural

Motor: `php_api_custom_angular`

Objetivo inicial:

- buscar productos desde el sitio;
- abrir la ficha correcta;
- usar flujo visual asistido para agregar cantidad;
- no intentar guardar orden final.

Endpoints HAR observados:

- `POST /assets/api/index.php?c=search&a=search`
- `GET /assets/api/index.php?c=product&a=view&id=<id>`
- `GET /assets/api/index.php?c=product&a=byCategory&catId=<id>&page=<n>`
- `GET /assets/api/index.php?c=product&a=byBrand&brandId=<id>&page=<n>`

Notas:

- el header `MyAuthorization` es sensible;
- no guardar tokens ni credenciales;
- usar la sesion abierta del navegador.
