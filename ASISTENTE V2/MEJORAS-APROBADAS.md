# Mejoras de experiencia vistas y aprobadas por Francisco

- Estado: aprobadas para implementar. Responsable y momento de implementacion pendientes de decidir entre GPT y Claude.
- Revision de producto realizada el 7 de diciembre de 2026; registro publicado el 8 de diciembre de 2026.
- Objetivo: que Tati pueda manejar las dieteticas y coordinar trabajadores con menos interrupciones, menos memoria requerida y menos pasos manuales.
- Alcance de esta entrega: documentar la evaluacion y las propuestas aprobadas.
- Antes de implementar, leer AGENTS.md, las instrucciones del componente, ASISTENTE V2/PLAN.md, los ROADMAP y pendientes vigentes. Contrastar cada propuesta con lo que ya exista y completar el flujo correspondiente.
- Mantener las restricciones de trabajo del usuario: ramas de trabajo, commits y push por avance verificado, main protegido y merge a cargo del usuario.

## Evaluacion que origina las propuestas

### Fortalezas a conservar

- El piloto ya resuelve trabajo real de pedidos. La bitacora de Almacen del Celiaco de San Jorge del 7/12 registra 78/78 renglones cargados y total de carrito verificado de $573.230; Tati compro ese dia.
- Las equivalencias aprendidas reducen tareas repetidas. El criterio de cobertura y urgencia a partir de ventas ayuda a decidir prioridades de compra.
- Los canales cumplen funciones complementarias: pantalla para revisar pedidos, chat contextual para decisiones, Telegram y Alexa para capturar pendientes durante el trabajo.
- Los estados de pedido permiten distinguir preparacion, envio/compra y recepcion. Esa precision debe llegar a las respuestas al personal.
- El plan ya contempla microconteos, revision de stock, boletas vinculadas, decisiones por sucursal y reglas visibles. Hay una base aprovechable para estas mejoras.

### Fricciones observadas

- La operacion del piloto todavia requiere que alguien una los pasos. En la corrida citada se movio el Excel a una carpeta reconocida y se encendieron backend y Chrome a mano.
- Algunas decisiones quedan en conversaciones o requieren intervencion manual. Se filtraron tres alfajores por verano; Chocosmams cambio de 250 g a 200 g y no se aprendio; la creatina solicitada de 200 g apuntaba a una presentacion de 300 g.
- Capturar un faltante aporta mas valor cuando informa que se esta haciendo con ese producto y evita que Tati vuelva a investigar.
- Para delegar hace falta que cada pendiente muestre quien lo tomo y si requiere una decision de Tati.
- Los cambios de revision necesitan conservarse antes de generar el pedido, para permitir interrupciones naturales del trabajo.

Estas observaciones corresponden al estado revisado el 7/12. Verificar los avances posteriores antes de abrir tareas nuevas.

## 1. Vincular faltantes con productos y pedidos

Prioridad sugerida: primera mejora.

Cuando alguien diga o escriba que falta un producto, usar el producto identificado, la sucursal y los pedidos existentes para responder con informacion concreta.

Ejemplos de comportamiento deseado, sujetos al estado real registrado:

- "Esta incluido en el borrador de Tahona de San Jorge."
- "Ya se pidio a Tahona el lunes; sigue pendiente de recepcion."
- "Lo anote como faltante de San Jorge."
- Si hay varias presentaciones posibles, pedir que elija antes de vincularlo.

Criterios de aceptacion:

- [ ] Conserva producto, sucursal y origen del aviso.
- [ ] Consulta el estado disponible y distingue borrador, compra/envio confirmado y recepcion.
- [ ] Una fecha de entrega se muestra solo cuando hay una fecha registrada.
- [ ] Repetir el aviso permite reconocer el pendiente existente y evita pedidos duplicados.
- [ ] Una coincidencia dudosa requiere seleccion; permite conservar el texto original si falta identificar el producto.
- [ ] Se prueba con un producto en borrador, otro comprado, otro recibido, uno ambiguo y el mismo producto en ambas sucursales.
- [ ] Una caida del servicio deja un resultado comprensible y recuperable.

Integrar en los canales que ya capturan pendientes. Revisar primero sus capacidades reales, incluidas las de voz, y reutilizar el almacenamiento existente.

## 2. Revisar las excepciones del piloto en un solo lugar

Mostrar juntas las decisiones necesarias antes de cargar/comprar, con producto pedido, alternativa, presentacion, motivo y accion disponible. Mantener accesible el detalle completo del pedido.

Ejemplos reales de la bitacora:

- Creatina Nutremax solicitada de 200 g y equivalencia a 300 g.
- Chocosmams que aparece en 200 g cuando se solicitaba 250 g.
- Alfajores excluidos por la regla de verano.
- Productos ausentes del catalogo del proveedor.

Ofrecer decisiones comprensibles, como omitir, elegir alternativa y aceptar solo para este pedido. Cuando corresponda aprender una equivalencia o una regla, ofrecer una decision explicita y mostrar su alcance.

Criterios de aceptacion:

- [ ] Cada excepcion explica por que necesita revision.
- [ ] Una diferencia de tamano queda visible antes de aprobar.
- [ ] "Solo esta vez" queda asociada al pedido y no altera la equivalencia permanente.
- [ ] Una decision permanente identifica producto, proveedor y alcance por sucursal cuando corresponda; queda visible y puede corregirse.
- [ ] Las reglas operativas aplicables se reflejan en la preparacion y en el resultado de carga.
- [ ] Retomar un pedido conserva las decisiones ya tomadas.
- [ ] Se verifican los cuatro ejemplos anteriores en un entorno de prueba.

Respetar los mecanismos de proteccion y backup de equivalencias descritos en PLAN.md. Reutilizar el tratamiento de excepciones y reglas que ya exista.

## 3. Dar un responsable a los pendientes desde Telegram

Agregar las acciones "Lo tomo" y "Necesito a Tati" al flujo de pendientes. Mostrar quien se hace cargo y cuales necesitan decision de la duena.

Ejemplo: una empleada toma "revisar faltante de harina"; el resto puede ver que esta en curso. Si encuentra una diferencia que no puede resolver, solicita a Tati una decision con una breve explicacion.

Criterios de aceptacion:

- [ ] Un pendiente muestra sucursal, responsable y estado.
- [ ] Dos personas que intentan tomarlo a la vez obtienen un resultado consistente.
- [ ] "Necesito a Tati" conserva el pendiente y su contexto.
- [ ] Marcar como hecho conserva la trazabilidad de quien lo resolvio.
- [ ] Los errores de conexion permiten reintentar sin perder ni duplicar trabajo.
- [ ] La vista respeta los permisos y sucursales de cada trabajador.
- [ ] Se prueba con dos usuarios autorizados y con muchos pendientes, respetando la paginacion del bot.

La extension a trabajadores requiere revisar el modelo actual de usuarios autorizados del bot y definir la configuracion concreta con Francisco/Tati durante la implementacion.

## 4. Guardar automaticamente la revision antes de generar

Conservar cantidades editadas, productos seleccionados y decisiones del pedido mientras Tati lo revisa. Al volver debe poder continuar donde quedo.

Criterios de aceptacion:

- [ ] Cambiar de pantalla, recargar y reabrir recupera el borrador correcto.
- [ ] Los borradores se distinguen por pedido y sucursal.
- [ ] La pantalla informa si esta guardando, guardado o si hubo un error.
- [ ] Una respuesta tardia de guardado no reemplaza una edicion posterior.
- [ ] Si cambia la base de productos o stock, la pantalla permite revisar la diferencia antes de generar.
- [ ] Generar usa la revision recuperada y conserva las cantidades y selecciones acordadas.
- [ ] Se prueba interrupcion de conexion, recarga y dos pedidos de distintas sucursales.

Revisar la persistencia ya implementada en pedidos guardados y reutilizarla cuando cubra el comportamiento requerido.

## Orden y comprobacion de utilidad

- Comenzar por faltantes vinculados con pedidos, de acuerdo con la recomendacion revisada.
- Coordinar las otras tres mejoras con las dependencias actuales del plan y el trabajo en curso.
- Registrar diez casos reales del primer flujo: que aviso llego, que respuesta dio el sistema, si evito consultar a Tati y si hubo que corregir algo.
- Usar esa observacion para evaluar la reduccion de interrupciones y ajustar el flujo.
- Para cada mejora, registrar archivos modificados, pruebas realizadas, resultados y limites pendientes.

## Fuentes internas para el implementador

- ASISTENTE V2/PLAN.md
- ASISTENTE V2/CLAUDE.md
- ASISTENTE V2/bot-telegram/
- ASISTENTE V2/alexa-prueba/
- app web/ROADMAP.md
- app web/tasks/todo.md
- app local/ROADMAP.md
- tasks/todo.md
- asistente para carga de productos en paginas de proveedores/ROADMAP.md
- asistente para carga de productos en paginas de proveedores/piloto-pedido/pendientes-para-terminal.md
- asistente para carga de productos en paginas de proveedores/piloto-pedido/memoria/lecciones.md
- asistente para carga de productos en paginas de proveedores/piloto-pedido/bitacora/2026-12-07-almacen-sj.md
- docs/superpowers/plans/2026-12-07-alexa-pendientes.md

## Proximo paso acordado

Francisco decidira si implementa GPT o Claude. Estas propuestas quedan vistas y aprobadas para implementar; los criterios tecnicos detallan la sugerencia para que el responsable pueda verificarla contra el estado actual del repositorio.
