# Entrega para Claude - autoguardado de pedidos

- Rama de trabajo: gpt/autoguardado-pedidos.
- Base revisada: a3d0124 de main.
- Francisco aprobo que GPT tome el autoguardado mientras Claude esta apagado.
- Estado: implementacion y pruebas automaticas completas; integracion pendiente de revision del usuario/Claude.

## Comportamiento

La revision de /orders se guarda al cambiar cantidad (tambien mientras se escribe), tilde, proveedor o inclusion del stock en Excel. Al cargar nuevamente el mismo contexto, recupera esas decisiones. Funciona mientras se pierde internet con la pantalla ya abierta.

El almacenamiento es localStorage del navegador, separado por usuario autenticado, mes calendario, modalidad, sucursal, semana, proveedor puntual y umbral. Mantiene una revision por contexto. Para un pedido nuevo del mismo contexto se usa Empezar de nuevo. Las revisiones de meses anteriores quedan almacenadas bajo su periodo original.

La recuperacion requiere cargar los productos desde el backend. Compara los datos actuales con la base guardada, avisa si cambiaron y conserva decisiones sobre productos que siguen disponibles. Las filas nuevas usan la sugerencia actual. Si un proveedor alternativo dejo de estar disponible, usa el proveedor actual. El usuario debe revisar el aviso antes de generar.

El guardado sincrono evita respuestas de guardado fuera de orden. Se descartan respuestas de carga atrasadas. Otra pestana que cambia el mismo borrador detiene las escrituras de esta y solicita recargar. Un error de almacenamiento queda visible y los cambios sin guardar activan el aviso de salida del navegador. Un borrador ilegible se conserva hasta que el usuario decida descartarlo.

## Archivos tocados

- app web/app/api/web.py: usuario y periodo para identificar la revision.
- app web/app/templates/orders/index.html: estado de guardado, accion de reinicio y version del script.
- app web/app/static/js/orders.js: persistencia, recuperacion, avisos, control de cargas atrasadas y captura del contexto al generar.
- app web/tests/test_order_draft.cjs: regresiones del flujo de edicion mediante jsdom.
- tasks/todo.md: checklist de este trabajo al final del archivo.
- Este documento.

## Verificacion

- PYTHONPATH=. python -m pytest -q desde app web: 116 passed, 28 warnings de deprecacion.
- node --check app/static/js/orders.js: correcto.
- node tests/test_order_draft.cjs con jsdom disponible: correcto. Cubre cantidades, tildes, proveedor, escritura decimal, recarga, SKU con cero inicial, cambio de sucursal y retorno, cambios del stock, cuota de almacenamiento, borrador ilegible, respuestas atrasadas y conflicto entre pestanas.
- git diff --check: correcto.
- jsdom se instalo en un directorio temporal para estas pruebas. Para repetir, instalar jsdom fuera del proyecto y definir NODE_PATH hacia su node_modules, o usar una instalacion existente.

## Alcance y limites para la integracion

- La recuperacion opera en el mismo navegador y perfil. El borrado de datos del navegador elimina las revisiones. Persistencia en servidor y recuperacion desde otra computadora quedan pendientes.
- Un reload sin conexion al backend conserva el borrador almacenado; permite recuperarlo al volver a cargar productos con conexion.
- La clave por mes/semana sigue la organizacion actual de la pantalla. Verificar con Tati la experiencia en el cambio de mes.
- Las pruebas de interfaz usan DOM simulado. Falta recorrido visual en Chrome/celular y prueba con la planilla real por parte del operador.
- Antes de integrar, comparar cambios locales de Claude que puedan existir sin push, especialmente en los tres archivos de produccion listados.
- Revisar la rama completa y sus tests antes de integrar. Las otras tres mejoras aprobadas siguen pendientes de asignacion.
