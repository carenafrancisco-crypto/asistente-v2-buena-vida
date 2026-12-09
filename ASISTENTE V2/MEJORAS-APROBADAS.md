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

Agregar las acciones "Lo hago yo" y "Necesito a Tati" al flujo de pendientes. Mostrar quien se hace cargo y cuales necesitan decision de la duena.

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

## Ajuste de lenguaje y estudio del flujo de faltantes (2026-12-09)

Francisco pide expresiones naturales para el personal. La accion sera "Lo hago yo"; el estado mostrara "Asignado a [nombre]". Para asignar a otra persona, "Asignar a..." con seleccion de usuario autorizado. Los ejemplos anteriores de toma de tareas se entienden con estos textos.

Francisco tambien pide incluir la skill de Alexa en el estudio de faltantes y definir donde se anotan y consultan. El siguiente flujo es una propuesta para revisar antes de implementarlo.

### Base existente verificada en main

- POST y GET /api/pendientes centralizan la captura y lectura en la app web.
- pendientes_store.py guarda los avisos en pendientes.sqlite dentro de DATA_DIR, con texto, sucursal, lista, origen y estado.
- Telegram usa esa API y la pantalla de pendientes tambien permite agregar y marcar Hecho.
- El diseno de Alexa indica que la skill usa esta misma API. Su codigo hospedado en Amazon queda fuera del repositorio. Revisar esa version antes de cambiar las respuestas de voz.
- Actualmente la deduplicacion contempla el mismo texto, lista y sucursal dentro de dos minutos. La vinculacion con producto y pedido requiere trabajo adicional.
- El autoguardado de /orders que GPT agrego en gpt/autoguardado-pedidos es local al navegador. Consultar esos borradores desde Alexa/Telegram requiere persistencia accesible al servidor.

### Flujo propuesto para estudiar

1. Anotar desde Alexa, Telegram o web crea o actualiza un faltante compartido en el servidor, identificado por sucursal. Registrar la entrada original y el canal.
2. Guardar el aviso primero. La confirmacion de guardado depende del resultado real de esa operacion.
3. Intentar vincularlo con el producto correcto. Si es ambiguo, conservarlo pendiente de identificar. Una pregunta corta por voz puede resolver una ambiguedad sencilla; cuando requiera comparar varias opciones, mostrarla en Telegram/web.
4. Consultar los pedidos de esa sucursal. Responder brevemente con el estado comprobado, por ejemplo "Anotado. Ese producto ya esta pedido" o "Anotado. Todavia esta pendiente de pedir".
5. En la web, mostrar el faltante, producto vinculado, pedido y responsable. En Telegram permitir consultar y resolver el mismo registro. La consulta posterior debe reflejar los cambios hechos desde cualquier canal.
6. Mantener la necesidad de reposicion abierta mientras siga faltando mercaderia. Confirmar envio y confirmar recepcion son eventos distintos. Una recepcion parcial o incompleta conserva lo que falto.
7. Si la consulta del pedido falla despues de guardar el aviso, confirmar que se guardo y aclarar que no se pudo consultar el pedido. Revisar reintentos para evitar avisos duplicados.
8. Definir una politica de avisos para Tati que reduzca interrupciones. La frecuencia de mensajes y los destinatarios quedan por decidir.

### Decisiones y verificaciones pendientes

- Probar frases y respuestas cortas en el Echo real, conservando la invocacion que hoy funciona.
- Verificar la configuracion vigente de sucursal del Echo. El diseno revisado contempla un Echo en San Jorge y cambio a El Trebol cuando se menciona.
- Definir como se identifica el producto ante marca o presentacion incompleta y como se agrupan avisos repetidos de distintos empleados.
- Definir el criterio para cerrar un faltante, incluidas recepciones parciales y faltantes de gondola aunque el sistema diga que hay stock.
- Resolver el acceso del servidor a borradores antes de prometer respuestas sobre revisiones guardadas solo en el navegador.
- Verificar con el mismo faltante que anotar por Alexa, consultar por Telegram y resolver desde web refleja el mismo registro.
- Validar errores de red, respuestas ambiguas, dos sucursales y el mismo producto con distintos tamanos.
