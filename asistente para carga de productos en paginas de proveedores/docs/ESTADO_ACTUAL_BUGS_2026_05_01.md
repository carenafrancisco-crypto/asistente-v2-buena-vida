# Estado actual y bugs abiertos - 2026-05-01

Este documento resume el panorama real al momento de pedir una segunda opinion de IA.

## Pedido del usuario

El usuario quiere que la extension se vea y se use igual en todos los proveedores.
Pepino es la referencia de UX y de flujo operativo.
Las demas webs pueden tener motores distintos por debajo, pero para Tati la experiencia visible debe ser la misma.

## Problema estructural actual

Hoy el proyecto esta partido en dos:
- `pepino-content.js` tiene una UX mas madura, con lista de pendientes, dialogos, preguntas por cantidades, soporte IA y mas guardarrailes.
- `web-unified-content.js` intenta ser el panel comun para otros proveedores, pero todavia no replica toda esa experiencia.

Se intento una unificacion parcial del panel que genero regresiones.

## Bugs actuales mas importantes

1. Pepino - autocarga y URLs de equivalencia
- hay casos donde la autocarga llega a una URL tipo producto pero la pagina real devuelve `403 Prohibido`.
- esto sugiere que algunas equivalencias o sugerencias estan guardando URLs que parecen fichas validas pero no son operables para ese usuario.
- el HAR de Pepino muestra mucho trafico sobre `/shop/cart`, y en pruebas recientes aparecieron tambien fichas con `403`.
- cuando eso pasa, la extension no siempre degrada bien a "pendiente y seguir".

2. Pepino - fragilidad de autocarga
- aun siendo el proveedor mejor resuelto, hoy la autocarga no es robusta ante URLs invalidas, paginas restringidas o fichas sin controles.
- la heuristica para decidir "esta pagina es ficha operable" sigue siendo fragil.

3. Panel comun incompleto
- `web-unified-content.js` no ofrece todavia toda la experiencia de Pepino.
- faltaban o faltan segun proveedor: lista de pendientes, dialogos de confirmacion, guardarrailes de cantidad, acciones de revision y consistencia visual.
- el usuario considera esto una falla central del proyecto.

4. Bensor
- hubo casos donde una equivalencia confirmada no se reutilizo bien.
- la extension podia seguir buscando con un termino pobre o incorrecto.
- tambien hubo diferencias visuales respecto de Pepino que el usuario no acepta.

5. CV Natural
- el catalogo depende demasiado de la vista actual.
- el dashboard local a veces mostraba "Falta login" aunque la sesion parecia estar abierta.

6. Nutrer Foods
- en algunas vistas encuentra 0 productos.
- en otras encuentra pocos.
- el HAR mostro respuestas HTML donde el codigo esperaba JSON.

## Lo que se espera de la IA revisora

1. Detectar el mejor camino para unificar la UX tomando Pepino como panel maestro.
2. Detectar por que Pepino sigue pudiendo caer en URLs no operables durante autocarga.
3. Detectar por que algunas equivalencias confirmadas terminan guardando o reutilizando URLs problematicas.
4. Proponer cambios concretos para Bensor, CV y Nutrer sin romper Pepino.
5. Separar claramente:
- problemas de motor por proveedor
- problemas del panel/UX comun
- problemas del servidor local y del matcheador

## Criterio de aceptacion real

No alcanza con que "funcione tecnicamente".
Para el usuario final, todos los proveedores deben dar una experiencia visible como la de Pepino:
- mismos bloques
- misma logica visible
- mismos guardarrailes
- mismas preguntas cuando hay dudas
- misma forma de trabajar pendientes
