# Revision IA - Proveedores nuevos con fallas

Objetivo de esta revision:
- corregir la importacion de catalogos de los proveedores nuevos;
- evitar falsos mensajes de "falta login";
- dejar una base solida para actualizacion masiva de catalogos;
- no romper Pepino, Babka, QTV, Consciencia y Zucchi.

Problemas observados:

1. CV Natural
- el catalogo depende demasiado de la vista actual;
- en `/buscar` llego a encontrar alrededor de 130 productos;
- en otras vistas encuentra numeros distintos;
- el proveedor claramente tiene muchos mas productos;
- el dashboard local llego a mostrar "Falta login" aunque la sesion estaba abierta y el asistente en la web si podia leer productos.

2. Nutrer Foods
- el asistente en algunas vistas encuentra 0 productos;
- en una pagina de entrada llego a guardar solo 2;
- el HAR mostro que `GET /index/getProductoDeAgrupador/<id>` responde `text/html` y no JSON en algunos casos;
- por eso hay que soportar ambos formatos.

3. Bensor Distribuidora
- el catalogo y la busqueda vienen inestables;
- hubo casos donde la equivalencia confirmada no se reutilizo bien;
- hubo casos donde la extension quedo buscando con texto incorrecto o muy pobre;
- probablemente hay problemas en el crawl, selectores visuales y reutilizacion de match confirmado.

Restricciones importantes:
- no guardar credenciales ni tokens;
- no finalizar compras;
- usar la sesion ya abierta del navegador;
- conservar equivalencias confirmadas;
- mantener compatibilidad con el dashboard local y la extension Chrome.

Archivos clave incluidos:
- `app_local/server.py`
- `app_local/static/app.js`
- `app_local/static/index.html`
- `extension_chrome_buena_vida/web-unified-content.js`
- `extension_chrome_buena_vida/background.js`
- `extension_chrome_buena_vida/manifest.json`
- `datos/proveedores_config.json`
- `datos/estado_actualizacion_catalogos.json`
- HARs y snapshots HTML de CV, Nutrer y Bensor

Que se espera de la otra IA:
1. auditar el flujo actual de catalogo para CV, Nutrer y Bensor;
2. detectar errores de suposicion de formato (JSON vs HTML) y de selectores;
3. proponer cambios concretos, preferentemente minimos y localizados;
4. indicar exactamente que partes del flujo actual estan mal planteadas;
5. si corresponde, sugerir un enfoque hibrido mas robusto para cada proveedor.

Punto importante:
CV Natural no debe depender del HTML visible si existe una API valida con sesion abierta. El HAR ya muestra endpoints reales para:
- `search`
- `byCategory`
- `byBrand`
- `view`

Pero la implementacion actual todavia no logra convertir eso en un catalogo global consistente.
