# Auditoría de la app web de Buena Vida · 7 de diciembre de 2026

**Resultado: 3 altas, 7 medias y 4 bajas.** Base revisada: `0c609eee482c95ef79c2d8efe1cd543b6d0a75fb`. Las referencias son relativas a `app web/`. Revisión estática de los recorridos de autenticación, pedido, recepción, sincronización y respaldo. Los ejemplos describen consecuencias del código, no incidentes observados en el negocio.

## Alta

**A1. El permiso de lectura del piloto también autoriza escrituras.** `app/main.py:32`, `app/api/pedidos.py:17`, `app/api/web.py:202`. El middleware acepta el token con independencia del método y de la operación. Las marcas de pedidos sí comprueban la sesión, pero otras escrituras quedan habilitadas. Por ejemplo, un proceso del piloto puede cancelar la sincronización de la madrugada. **Arreglo:** definir las operaciones permitidas para cada identidad y exigir sesión o una credencial específica para las demás. Verificar aparte qué identidad necesita el programador de las 5.

**A2. Los nombres de proveedores se interpretan como HTML.** `app/static/js/orders.js:395` y `:435`. Al confirmar el pedido o abrir el ranking, el navegador interpreta el nombre que llega del catálogo como parte del documento. Un nombre importado con marcado puede alterar el resumen que ve Tati y, si el contenido es malicioso, ejecutar acciones en su sesión. **Arreglo:** construir las filas con elementos DOM y asignar el nombre con `textContent`. Probar que los símbolos de marcado se vean literalmente.

**A3. Una recepción puede quedar cerrada sin generar las reposiciones.** `app/services/pedidos_store.py:155` y `:165`. Se confirma la llegada en una base antes de generar faltantes en la otra. Si el segundo archivo está bloqueado, o el proceso reinicia después del primer faltante, el pedido ya figura recibido. Al reintentar, la condición de la línea 153 impide completar el trabajo. **Arreglo:** guardar en la transacción del pedido las reposiciones pendientes de emitir, con una clave única por renglón. Reprocesarlas hasta que la segunda base confirme su alta.

## Media

**M1. La sincronización puede sobrescribir cambios manuales y convertir fórmulas en texto.** `app/services/dux_sync_service.py:274` y `:308`, `app/core/google_sheets.py:54` y `:86`. Para incorporar un SKU se relee y reescribe todo el catálogo con valores de texto. Si se edita el proveedor o el ideal entre ambas operaciones, se repone el valor anterior. Si una columna extra tenía fórmulas, se guarda el resultado visible. La copia CSV también contiene valores. **Arreglo:** agregar solo los SKU nuevos, conservar las celdas existentes y guardar una copia con fórmulas cuando se requiera restaurar la hoja completa.

**M2. Las dos hojas pueden quedar en fechas distintas.** `app/services/dux_sync_service.py:269` y `:308`, `app/core/google_sheets.py:87`. Se publica stock real antes de terminar de validar y actualizar el catálogo. Si después falla Google, el pedido puede consultar existencias nuevas con un catálogo anterior. Un fallo entre la actualización y el ajuste del tamaño también puede dejar filas sobrantes. **Arreglo:** preparar y validar ambos resultados antes de escribir. Publicar los cambios necesarios en una única actualización atómica del libro.

**M3. Una boleta puede computarse en dos pedidos semanales.** `app/services/dux_boletas.py:74` y `:109`. El cruce de cada pedido suma todas las compras del proveedor y sucursal dentro de su ventana. Dos pedidos enviados los días 1 y 8 pueden incluir ambos la misma boleta del día 9. Una entrega anterior puede ocultar un faltante del segundo pedido. **Arreglo:** detectar boletas que coinciden con varios pedidos y pedir que se asigne la entrega antes de sugerir faltantes.

**M4. El Excel y el pedido guardado pueden quedar en sucursales distintas.** `app/static/js/orders.js:403`, `:421` y `:233`. El Excel usa la selección al confirmar. El guardado posterior vuelve a leer el estado de la pantalla. Si durante una descarga lenta se cambia de sucursal, puede fallar el guardado o quedar un pedido de San Jorge en El Trébol y reemplazar allí el generado anterior. **Arreglo:** capturar al confirmar la sucursal, semana y copias de los renglones. Usar esos mismos datos en las dos peticiones.

**M5. Exportar un pedido ocupa el hilo que atiende las demás solicitudes.** `app/api/web.py:303`. El manejador asíncrono arma los Excel y el ZIP en memoria sin ceder el control. En el arranque de un solo proceso del Dockerfile, una exportación grande puede demorar incluso la consulta de pendientes de la otra sucursal. **Arreglo:** ejecutar la generación fuera del bucle asíncrono, limitar renglones y concurrencia, y medir el pico con un pedido representativo bajo el tope de 350 MB.

**M6. Una consulta a Dux puede esperar más de ocho minutos y duplicar la descarga.** `app/services/dux_boletas.py:40`, `:48` y `:52`. Cada respuesta de límite de tráfico consume una vuelta y espera cinco segundos. Cien respuestas así acumulan 500 segundos solo en esperas. Si las dos sucursales abren la pantalla con la misma consulta y caché fría, ambas descargas pueden iniciarse antes de que se guarde la primera. **Arreglo:** poner un plazo total corto, compartir la consulta en curso para el mismo período y devolver el estado de cruce no disponible al vencer.

**M7. Dos personas pueden recibir confirmaciones incompatibles sobre la misma entrega.** `app/services/pedidos_store.py:152`, `app/api/pedidos.py:96`, `app/static/js/pedidos.js:84`. Si una persona ya cerró el pedido y otra confirma desde una pestaña anterior con distintos faltantes, la API devuelve éxito con el pedido existente aunque ignore la segunda selección. La pantalla anuncia que guardó. **Arreglo:** condicionar la transición al estado anterior en la propia escritura, comprobar las filas afectadas y devolver conflicto si la selección ya no se puede aplicar. Recargar la tarjeta y mostrar el resultado real.

## Baja

**B1. Dos anotaciones simultáneas pueden duplicar el pendiente.** `app/services/pendientes_store.py:40` y `:45`. La búsqueda del duplicado precede al comienzo de la transacción de escritura. Alexa y el bot pueden consultar el mismo texto a la vez, ver que está libre e insertarlo por separado. **Arreglo:** adquirir la transacción de escritura antes de buscar y mantenerla hasta decidir si insertar.

**B2. Un corte de red deja deshabilitado el botón de recepción.** `app/static/js/pedidos.js:31` y `:79`. Si se pierde la conexión, la promesa de red se rechaza y el manejador no llega a rehabilitar el botón ni a informar si se guardó. **Arreglo:** capturar el fallo, consultar el estado al recuperar conexión y habilitar el reintento si la entrega sigue abierta.

**B3. La lista web oculta pendientes antiguos sin avisar.** `app/static/js/pendientes.js:20` y `:25`, `app/services/pendientes_store.py:60`. Con más de 200 abiertos en el filtro, solo se muestran los últimos 200 y se descarta el total. Si los antiguos son pagos y los recientes son compras, el panel puede decir que no hay pagos pendientes. **Arreglo:** mostrar el total, paginar en la API y ofrecer acceso a las páginas siguientes por lista y sucursal.

**B4. Una contraseña con caracteres no ASCII puede provocar un error de servidor.** `app/core/auth.py:63`. La comparación de cadenas con `compare_digest` solo acepta ASCII. Si el usuario compartido escribe una contraseña con ñ, el intento puede devolver 500 en vez del mensaje de ingreso. **Arreglo:** comparar bytes UTF-8 de ambos lados y cubrir usuario y contraseña con caracteres acentuados.

## Dudas y alcance

- **Freno a intentos de ingreso.** `Dockerfile:10` y `app/api/web.py:68`. El bloqueo toma la IP del cliente y Uvicorn confía en todas las direcciones para los encabezados del proxy. Confirmar qué conexiones admite el puerto y cómo reescribe el proxy esos encabezados antes de concluir que el límite se puede eludir en producción.
- **Respaldo diario.** `app/services/copia_bases.py:28` y `:35`. Cada archivo se copia con la API de respaldo de SQLite y la carpeta se publica al final. Las dos bases se copian en instantes sucesivos. Queda pendiente verificar una restauración conjunta y que la descarga fuera del servidor se esté ejecutando.
- En las consultas SQLite revisadas, los valores se pasan como parámetros. Los fragmentos dinámicos inspeccionados corresponden a filtros fijos o marcadores de parámetros. La ruta de Alexa comprueba el prefijo delimitado de pendientes. La revisión no midió memoria en producción ni accedió a Dux o Google con credenciales reales.
- **Tests:** `cd "app web" && python -m pytest -q` sobre la base indicada, con el entorno Python del proyecto: **100 aprobados, 27 avisos de deprecación, 1,21 s**. Son los tests existentes. Los hallazgos se sustentan en las rutas de código citadas.
