# Plan - Asistente Buena Vida v2

## VISION DEL ASISTENTE (Francisco, 2026-12-05) - MANDA SOBRE TODO LO DE ABAJO

Francisco lo dijo muchas veces y estaba anotado solo para el piloto de carritos. Vale para TODO el asistente.

1. **El asistente es un empleado con ojos en todo**, no solo en las webs de las distribuidoras:
   Dux (stock, que se vende y que no, precios, costos, compras), la planilla, las webs, los
   carritos y las boletas. Mira, gestiona y propone.
2. **Lo primario es la inteligencia de Claude Code (tokens), no la heuristica.** Gastar tokens
   esta bien; equivocarse no. Generar un pedido = Claude lee Dux y razona; la cuenta vieja
   (ideal - real) es una referencia mas, no la verdad.
3. **El ciclo de aprendizaje:** Claude propone -> Tati o Francisco dan OK -> recien ahi se aprende
   (equivalencia, criterio, regla) -> lo confirmado y repetido pasa de a poco a automatico o
   heuristica. Nunca al reves: nada sin OK se automatiza.
4. **El codigo es memoria y manos, no cerebro:** guarda lo ya decidido, lee Dux, carga carritos.
5. Comprar y cargar a Dux: siempre el boton de una persona.
6. Requisito: Tati genera pedidos desde cualquier compu (app web, oculta en buenavidaonline.com,
   solo admin). Antes de subirla: la base identica a la app local, probada con un comparador
   automatico (cientos de casos), no con semanas de uso a mano.

## APP IDEAL - LLUVIA DE IDEAS EN CURSO (Francisco, 2026-12-07) - NO CONSTRUIR SIN DISENO APROBADO

**ALEXA HECHA Y PROBADA (07/12):** habilidad "Buena Vida" (modo desarrollo, cuenta de Tati) + lista de
pendientes en la app web (/api/pendientes, SQLite en /opt/data/pedidos, llave ALEXA_TOKEN en
pedidos.env) + pestana "Pendientes" en la app web (ver, filtrar por sucursal, anotar a mano, Hecho).
Francisco la probo en el Echo: anda "Alexa, abri Buena Vida" y "Alexa, dile/pidele a Buena Vida
que ..."; "decile"/"pedile" (voseo) Alexa NO los entiende (es de Amazon, no se arregla): el cartel
ya dice "dile/pidele". Leer por sucursal ("que falta en el Trebol") y nombrar San Jorge: arreglado.
Quedan de Alexa: probar rutina "Alexa, pendiente"; reimprimir cartel sin "version de prueba"
(ASISTENTE V2/alexa-prueba/cartel-comandos.html -> PDF); llevar el Echo al negocio (cambiar Wi-Fi
desde la app Alexa). Detalles chicos anotados para despues: dos envios iguales al mismo instante
pueden duplicar; si el servidor tarda >4 s Alexa dice "no pude" aunque guardo; sin limite de largo.
Lo viejo de la lista propia de Alexa NO se pasa (Amazon no deja; Francisco: "ya fue").

**DISENO APP IDEAL (07/12): https://claude.ai/artifact/SmbPbDKzaMQz1TuTKdoGuM** (archivo: diseno-app-ideal.html).
Revisado por el ingeniero (opus): ingeniero/evaluaciones/app-web-pedidos-revision-2026-12-07.md. ESPERANDO OK de
Francisco a la pregunta "arranco por el paso 1?". ESTE ES EL UNICO ORDEN (reemplaza la lista de abajo y el de SEGUIR ACA):
1a. Guardar pedidos (SQLite en DATA_DIR, WAL + busy_timeout, conexion cerrada; no copiar pendientes_store.py:24),
    botones "lo mande" (recien ahi queda "en camino"; generar no alcanza) y "llego" a mano, foto diaria de productos en 0.
    Capa aparte: con la capa apagada el comparador sigue en 0. Copia de la base fuera del VPS cada noche + restauracion probada.
    Plan mode, rama propia, Sonnet pantallas.
1b. Cruce con boletas de Dux (antes, sesion corta solo lectura: Q1 cuantos renglones con ctd_recepcionada != ctd en 60 dias;
    Q2 que id_sucursal traen las compras de cada local; San Jorge 1 y 4?). Mapa proveedor -> id_proveedor (LA FAYETTE x2),
    fecha_desde+fecha_hasta juntas, 2 boletas por pedido, sacar ANULADAS, "no se controla" los sin codigo en Dux y codigos
    repetidos, tolerancia en kilos. Opus revisa el cruce.
    Lo que falta: si tiene 2do proveedor -> Pendientes; proximo pedido muestra cartel "falto la vez pasada" SIN sumar cantidad.
2. Piloto de los lunes deja borradores en la app (no duplicar ni pisar lo de Tati; el token no puede marcar "mandado";
   guardar diferencia borrador vs mandado para aprender; mostrar de cuando es el stock; http() de servidor.py con usuario y clave).
3. Semaforo del ideal + casilla "guardar como nuevo ideal" (apagada), cuando haya 1-2 meses de dias en 0 (los backups de la
   planilla son 30 por corrida, no por dia: no sirven). Ventas por dia CON stock; facturas bajadas de a un dia en el cron (350MB).
4. Planillas Tahona (se baja sola) y Vitalia (boton subir).
5. Bot de Telegram.
AVANCE (07/12, Francisco: "hace todo"; rama feat/pedidos-guardados, NO publicada todavia):
- 1a HECHO en la rama: app/services/pedidos_store.py (pedidos.sqlite en DATA_DIR), app/api/pedidos.py, pestana
  "Pedidos en camino" (/pedidos), orders.js guarda despues de bajar el zip y muestra "falto la vez pasada" (solo aviso),
  foto diaria del stock en run_dux_sync (tabla stock_diario). Comparadores 518+62 casos: 0 diferencias. Probado a 390px.
- 1b HECHO en la rama: app/services/dux_boletas.py + GET /api/pedidos/boletas. Q1: ctd_recepcionada != ctd solo en
  compras anuladas (70 de 3543 renglones en 60 dias) -> no sirve. Q2: San Jorge = sucursales 1 y 4 (personal Pablo/Tati/
  admin), El Trebol = 2 (personal "BUENA VIDA, EL TREBOL"). v2 compras: respuesta {datos, paginacion{hay_mas}}, maximo 20
  por pagina (param limit). Probado con boleta real de Tahona 03/12.
- HECHO: copia diaria (app/services/copia_bases.py, corre al empezar la actualizacion de las 5:00, DATA_DIR/copias_bases,
  quedan 30) + scripts/bajar_copias.sh la baja a esta compu (copias_servidor/). Restauracion probada en test.
  pedidos.reemplaza = id del borrador/generado que reemplazo (para el paso 2); columnas nuevas via _COLUMNAS.
- LIMITE CONOCIDO: si hay dos pedidos mandados al mismo proveedor y sucursal con ventanas que se pisan, la misma boleta
  de Dux aparece en los dos. Es solo un aviso (Tati confirma con "Llego"); arreglarlo si pasa en la realidad.
- Revision del ingeniero HECHA (ingeniero/evaluaciones/app-web-pedidos-guardados-2026-12-07.md): B1 cache de Dux
  arreglado (se vacia, tope 30 dias, corta si son demasiadas). 'anulada' SI viene en la compra real (11 de 416): queda.
  Para la semana: reintentar el alta en Pendientes si falla en 'Llego'; ver hora del contenedor (UTC?).
- PUBLICADO 07/12 17:09 (OK de Francisco; main = e60130e). Verificado en el servidor: tablas creadas, Dux lee compras,
  copia en /opt/data/pedidos/copias_bases, 101 MB de 350, hora del contenedor -03 (no UTC). Backups previos:
  /opt/apps/pedidos/src.bak-20261207-1708 y pendientes.sqlite.bak-20261207-1708. Tarea de Windows "BuenaVida bajar
  copias" 9:00 -> app web/copias_servidor (probada). Prompts para GPT: ASISTENTE V2/prompts-gpt/.
- Antes era: OK de Francisco en el momento; despues de publicar, programar bajar_copias.sh en esta compu y ver que a las 5:00 aparezcan stock_diario y
  copias_bases, y que /api/pedidos/boletas diga disponible true.
**ESTADO 07/12 NOCHE - SEGUIR ACA (despues de /clear):**
- PASO 4 PLANILLAS HECHO (rama feat/planillas-app): pestana "Planillas" (/planillas). La IA (Claude) unio los productos
  leyendo las dos listas: ASISTENTE V2/planillas/tahona-*.txt (232: 184 seguros, 27 no los trae, 21 dudas) y vitalia-1.txt
  (92: 56 seguros, 25 no los trae, 11 dudas). Formato sku|codigo|factor|duda. Se suben con
  `python -I "app web/scripts/proponer_planilla.py" TAHONA https://erp.buenavidaonline.com` (token del piloto, solo propone).
  Tati: boton "Estan bien: confirmar los N" + ve las dudas con la opcion de la IA. Al exportar el pedido se suma
  "PLANILLA <PROV> - para mandar.xlsx" SOLO con lo confirmado. factor = kilos -> bolsas (x100g en bolsa 500 g = 2,
  bolsa 2,5 kg = 0,4; Murke 1 kg = 1; medido con precios de boletas Dux). Tahona y Vitalia se bajan SOLAS (link de Google) en cada descarga de pedido que las tenga
  (cambio pedido por Francisco 07/12: los precios cambian seguido); si Google no contesta, usa la ultima. Nunca a diario.
  Vitalia: link https://docs.google.com/spreadsheets/d/1-onobWPHfZDs8jZGHz6SlyaLo0k3fB9W (513 productos), igual que Tahona.
- AUDITORIA DE GPT (rama gpt/auditoria, ASISTENTE V2/auditorias/gpt-app-web-2026-12.md): 3 altas ARREGLADAS y verificadas
  (A1 token del piloto solo escribe en /api/sync/run [cron 5:00], /orders/export y propuestas de planillas;
  A2 nombres de proveedor escapados; A3 "Llego" reintenta pasar faltantes a Pendientes: pedido_items.pendiente_id).
  QUEDAN para la semana: M1-M7 y B1-B4 de ese informe (M4 sucursal del Excel vs guardado, M7 doble "Llego" en 2 pestanas,
  M6 espera larga de Dux, B2 boton "Llego" trabado si se corta internet, B4 clave con n -> error 500).
- PUBLICADO 07/12 20:00 (main b8409ca, backups src.bak-20261207-1959 y *.sqlite.bak-20261207-1959). Verificado: /health 200,
  token del piloto lee (review, planillas, sync/status 200) y no escribe (sync/cancel 401); sync/run sigue permitido (cron).
  Comparador 50 casos: planilla real = todo igual; 30 diferencias en casos inventados, todas por codigo repetido (deuda ya
  anotada en app web/tasks/tech-debt.md, la planilla real no tiene). Rerun --sin-codigos-repetidos lo corto la compu por memoria.
  Tahona y Vitalia: planillas bajadas y propuestas de la IA subidas el 07/12 a la noche. Tati solo confirma en /planillas.
- PENDIENTES (en orden): 1) (hecho) propuestas de Tahona subidas; Tati confirma cuando quiera;
  2) (hecho) propuestas de Vitalia subidas; 3) 08/12 despues de 9:00 ver que aparecieron
  stock_diario y copias_bases y que se bajaron a app web/copias_servidor; 4) bot de Telegram: falta el id de Telegram
  de Francisco y Tati (cada uno le escribe a @BuenaVidaasistente_bot); 5) paso 2 piloto borradores; 6) paso 3 semaforo;
  7) medias/bajas de la auditoria de GPT. Tarea 4 de GPT cancelada; GPT no tiene tareas pendientes.
- GPT 08-09/12 (visto por Claude 09/12, NADA integrado ni publicado; GPT vuelve 13:00):
  a) rama gpt/autoguardado-pedidos (3be8790): /orders guarda sola la revision en el navegador (localStorage, por
     usuario/mes/sucursal/semana/proveedor), boton "Empezar de nuevo", aviso si cambio el stock. Toca web.py, orders.js,
     orders/index.html + test jsdom. Falta: revision de Claude, prueba en Chrome y celular, comparador, publicar.
     Limite: solo en esa compu/navegador; borradores en el servidor = paso 5 (piloto borradores).
  b) rama gpt/mejoras-aprobadas (313da74): ASISTENTE V2/MEJORAS-APROBADAS.md, 4 mejoras aprobadas por Francisco:
     1 faltante (Alexa/Telegram) responde si ya esta pedido/en camino; 2 dudas del piloto juntas antes de comprar;
     3 Telegram "Lo hago yo" / "Asignado a..." / "Necesito a Tati"; 4 = el autoguardado (a). Quien las hace: sin decidir.
  - Cambios sin guardar en piloto-pedido (CV San Jorge 08/12, listas/datos) NO son de GPT: de la sesion del piloto.
**ORDEN 09/12 - SEGUIR ACA (lo eligio Claude, Francisco: "eso lo elegis vos"). Reemplaza la lista PENDIENTES de arriba:**
0. Despues de las 9:00: ver que app web/copias_servidor/2026-12-09/pedidos.sqlite tenga filas en stock_diario
   (la copia del 08/12 tenia la tabla vacia: normal, la copia se hace ANTES de la foto de las 5:00). Si sigue vacia: arreglar.
1. Arreglos de lo que ya esta publicado y Tati usa: medias/bajas de ASISTENTE V2/auditorias/gpt-app-web-2026-12.md
   (ese archivo esta SOLO en la rama gpt/auditoria: leer con git show "origin/gpt/auditoria:ASISTENTE V2/auditorias/gpt-app-web-2026-12.md")
   (M1-M7, B1-B4; primero M4 sucursal Excel vs guardado, M7 doble "Llego", B2 "Llego" trabado sin internet, B4 clave con n).
   Verificar cada una contra el codigo antes de arreglar (puede haber alguna ya resuelta). Rama propia, comparador en 0.
   Coordinar con GPT: NO tocar la rama gpt/autoguardado-pedidos; si un arreglo toca orders.js, hacerlo despues del paso 2.
   PUBLICADO 09/12 08:47 (OK de Francisco; main 3e9ba8d; backups src.bak-20261209-0847 y *.sqlite.bak-20261209-0847).
   Verificado: /health 200, login con enie -> 401 (antes 500), codigo nuevo en el contenedor. PASO 1 TERMINADO salvo M4/M1/M2.
   SIGUIENTE: paso 0 (si no se hizo) y despues paso 2.
   09/12 (rama fix/auditoria-medias): HECHOS M7 (doble Llego/Lo mande -> 409 y recarga), B2, B4, B1,
   M6 (Dux: tope 90 s y 6 esperas, una sola descarga para las 2 sucursales), B3 (aviso "se ven 200 de N"),
   M5 (exportar fuera del hilo principal). QUEDAN: M4 (esta en orders.js: hacerlo DESPUES del paso 2),
   M3 (ya aceptado como limite conocido, arriba), M1/M2 (reescriben la planilla de Google a las 5:00: paso aparte,
   con revision y en Opus).
2. Integrar el autoguardado de GPT (rama gpt/autoguardado-pedidos): revisar, probar en Chrome y a 390px, comparador, publicar con OK.
   09/12: paso 0 OK (copia del 09/12 con 6672 filas del 08/12; la foto del dia entra en la copia del dia siguiente).
   09/12: rama feat/autoguardado-integrar = GPT + arreglo (guardaba aunque no se tocara nada -> al otro dia saltaba
   el cartel "datos cambiaron" y se llenaba el navegador; ahora solo guarda con cambios y borra al generar).
   pytest 123 ok, test jsdom ok, comparador 598 casos en 0 (--sin-codigos-repetidos), navegador a 390px ok.
   Tambien resuelve M4 (el Excel y el guardado usan la misma sucursal/semana capturada al confirmar).
   PUBLICADO 09/12 11:28 (OK de Francisco; main c549b83; backups src.bak-20261209-1128 y *.sqlite.bak-20261209-1128).
   Verificado: contenedor arriba, /health 200, /orders sin sesion -> login, orders.js nuevo en el contenedor.
   PASO 2 TERMINADO. SIGUIENTE: paso 3 (piloto de los lunes deja borradores en la app). M4 ya no queda pendiente.
   09/12 servidor: foto del 09/12 OK (3336 x 2 sucursales, sync 05:07). Identica a la del 08/12 (0 productos cambiaron):
   el 08/12 fue feriado. VERIFICAR el 10/12 que la foto del 10 SI difiera de la del 09; si es igual, el sync no trae stock nuevo.
3. Paso 2 del diseno + mejora 2 de GPT juntos: el piloto de los lunes deja borradores en la app (en el servidor) con las
   dudas juntas (tamano distinto, regla de verano, no lo trae el proveedor) para que Tati decida.
   09/12 HECHO en rama feat/borradores-piloto (NO publicado): POST /api/pedidos/borradores (token del piloto, solo eso),
   /orders muestra cartel "El asistente preparo este pedido..." con cantidades puestas, porque por producto y dudas;
   la revision propia de Tati manda; boton "No usarlo". Script app web/scripts/subir_borrador.py + leccion L-048 del piloto.
   Probado: pytest 131, jsdom, 390px, generar real local (reemplaza = id del borrador). Falta: publicar; despues, el primer
   lunes real (14/12) el piloto repasa San Jorge y deja el borrador; arranque solo los lunes = tarea de Windows (aparte).
   ORDEN FRANCISCO 09/12: NO esperar al lunes. Apenas este publicado, prueba HOY como si fuera lunes: el piloto repasa
   San Jorge (L-044) y deja el borrador real (L-048) en la app; Francisco lo mira. Si esta bien, desde el lunes 14/12 va solo.
   PUBLICADO 09/12 13:00 (main 5080315; backups src.bak-20261209-1300 y *.sqlite.bak-20261209-1300). /health 200,
   POST borradores sin token 401. ARREGLO 13:0x (main d4e053d): Tati arma POR PROVEEDOR (sus 3 pedidos de hoy son modo
   supplier) y el borrador solo se veia en el semanal: ahora se ve tambien al abrir ese proveedor. Test jsdom ok.
   PRUEBA HECHA 09/12 13:20: ventas Dux bajadas (backup _backup_20261209/), ranking SJ con sep-nov. Salteados por pedido
   reciente: Pepino y Zucchi 01/12, Almacen 07/12, Consciencia 08/12, CV Natural y Raiz hoy. Borradores 4-8 en el servidor:
   ALVARO ARTESANAL 6, DARIDIET 44, BENSOR 55, BUVAS 2, NATURALMENTE 8 (meta 3 semanas de venta; alfajores 0 por calor;
   sin venta 3 meses = 0). FALTA: que Francisco lo mire en /orders > San Jorge > por proveedor (o semanal semana 2).
   Limite visto: lo que el piloto pide y no esta en la lista de la app (stock > 30% del ideal) le llega a Tati solo como
   duda, no como renglon (ej. 4 de Alvaro Artesanal).
   SIGUIENTE (orden Francisco 09/12, ANTES de avisarle a Tati): pagina en la app "Lo que preparo el asistente"
   (/asistente). (a) resumen del lunes: proveedores preparados, salteados y por que, preguntas para Tati;
   (b) un renglon por proveedor con boton que abre /orders?mode=supplier&location=..&supplier=.. ya cargado;
   (c) caja de texto por proveedor donde Tati escribe sugerencias (se guarda en la base; el piloto la lee el lunes
   con su token: agregar el GET al PILOTO_ESCRIBE/permiso de lectura); (d) el piloto sube ahi su resumen
   (subir_borrador.py manda "resumen"). Link en el menu. Recien con esto listo: mandar el wsp a Tati (borrador del
   mensaje en la charla 09/12: entrar a Pedidos > Lo que preparo el asistente).
   PUBLICADO 09/12 16:53 (main 6a0c59b; backups src.bak-20261209-1653 y *.sqlite.bak-20261209-1653). Pestana
   "Asistente" (primera del menu, /asistente): resumen, preguntas (dudas de los items + preguntas del resumen),
   un renglon por proveedor ("Sin revisar" / "Ya lo generaste") con "Abrir y revisar" -> /orders por proveedor
   ya cargado, "No los preparo" con el porque, caja de nota por proveedor y general (tabla notas_tati, no se
   borra con el borrador nuevo; solo persona con sesion escribe). Piloto: "resumen" en el mismo json de
   subir_borrador.py; `subir_borrador.py notas URL` lee las notas (L-048 actualizada). Verificado: /health 200,
   /asistente sin sesion -> login, POST notas con token 401. Resumen de la prueba SJ de hoy subido (5 + 6 salteados).
   SIGUIENTE: Francisco mira /asistente (San Jorge); si le gusta, manda el wsp a Tati; desde el lunes 14/12 va solo
   (falta la tarea de Windows que arranca el piloto los lunes).
4. Bot de Telegram + mejora 3 (Lo hago yo / Asignado a... / Necesito a Tati). Bloqueado hasta tener el id de Telegram
   de Francisco y Tati (cada uno le escribe una vez a @BuenaVidaasistente_bot).
5. Semaforo del ideal (paso 3): necesita 1-2 meses de stock_diario, asi que llega solo despues.
6. Mejora 1 de GPT (faltante por Alexa/Telegram responde si ya esta pedido): ultimo, depende de 3 y 4.
Por que este orden: primero lo que ya usa Tati (que no falle), despues lo que esta hecho y solo falta probar, despues lo nuevo.

**ARTESANALES + CALIBRADOR (Francisco 09/12, a partir de notas de Tati en /asistente) - IDEA, NO CONSTRUIR SIN DISENO APROBADO:**
- Notas de Tati (San Jorge): ALVARO ARTESANAL se pide dom-jue antes de las 12, dura 3-4 dias, elabora a diario
  (Tati: "primero actualizo bien el stock y luego lo vemos"). BUVAS se pide lun y mie a la tarde, entrega mar y jue
  a la tarde, ensaladas frescas. NATURALMENTE se puede pedir todos los dias. "Hay que hacer algo con todos los artesanales".
- Hoy: la "calibracion" es la planilla Google "proveedores datos" (semana del mes + metodo) + hoja Stock (ideal por
  sucursal). La app solo la lee, no hay pantalla para cambiarla. El piloto corre solo lunes y piensa en semanas.
- Pedido de Francisco: que el sistema "respire": perillas que Tati cambia sola cuando un proveedor cambia de dia.
  Calibrador universal (lo de siempre) + EXCEPCIONES para alta rotacion / se echa a perder.
  Propuesta Claude (4 capas, cada una hereda de la anterior y solo se toca si es distinta):
  1) General del proveedor (lo de hoy). 2) Llave "fresco": dias que se pide, hora limite, dias que entrega,
  cuantos dias dura. 3) Excepcion por sucursal (El Trebol puede ser 1 vez por semana). 4) Excepcion por tipo de
  mercaderia dentro del proveedor (ej. ensaladas 3 dias, salsas 15). Pantalla "Calibrar" en la app, con historial
  (quien cambio, desde cuando). Tambien por Telegram/Alexa: "Buvas ahora entrega los viernes" -> el asistente
  propone el cambio y Tati lo confirma con un boton. Pedido de frescos = venta diaria reciente x dias hasta la
  proxima entrega - stock; "Frescos de hoy" cada manana, sin IA; el piloto del lunes los saltea.
- DISENO 09/12 (esperando OK de Francisco): https://claude.ai/artifact/DxnaU3Hpx2p4GUWNPdRyqZ (archivo ASISTENTE V2/diseno-frescos.html).
  Recortado a capas 1+2: ficha por proveedor fresco (dias que se pide, hora limite, dias que llega, cuantos dias dura),
  pantalla Calibrar con historial, "Frescos de hoy" en /asistente. Cuenta: venta diaria reciente x dias hasta la proxima
  entrega CON TOPE en lo que dura - lo que queda al llegar. Salen del semanal y del piloto; "por proveedor" igual.
  Antes: ventas diarias de Dux en la app (hoy solo las baja el piloto), stock diario que cambie (verificar 10/12),
  Alvaro despues de que Tati ajuste su stock; preguntar a Tati entregas de Alvaro/Naturalmente, duraciones, hora Buvas.
  Sucursal y tipo de mercaderia: "despues, si hace falta".
- APROBADO por Francisco 09/12 ("Si. Apruebo"). Pidio: que las ventas de Dux se bajen solas cada madrugada y la
  base se limpie sola. HECHO en rama feat/ventas-diarias (NO publicado): la actualizacion de las 5 baja
  /v2/facturas por dia a la tabla ventas_diarias (sucursales 1+4 SJ, 2 ET; unidades de Dux, X100G en paquetes de 100 g),
  repasa los ultimos 3 dias cada noche, borra ventas y fotos de stock de mas de 180 dias. Si falla, quedan las que habia.
  Prueba real 09/12 (base aparte): primera vez 180 dias en 345 s (37.828 renglones), noches siguientes 5 s.
  pytest 141 ok. PUBLICADO 09/12 20:30 (OK de Francisco; main ae66e86; backups src.bak-20261209-2030 y
  *.sqlite.bak-20261209-2030). /health 200, /orders sin sesion 303, tabla creada (vacia: se llena a las 5:00 del 10/12,
  ~6 min la primera vez). VERIFICAR 10/12: cron.log dice "renglones de venta guardados".
  SIGUIENTE: ficha de frescos + pantalla Calibrar (Buvas, Naturalmente).
  11/12 VERIFICADO en la copia del servidor: ventas_diarias 37.615 renglones (13/06 a 10/12, sin pasamanos); la foto de
  stock SI cambia (337 productos del 09 al 10/12). Bot: 0 mensajes, Tati todavia no le escribio.
  11/12 PARTE 1 HECHA en rama feat/frescos-calibrar (NO publicada): pestana "Calibrar frescos" (/calibrar), tablas
  ficha_fresco + ficha_historial en pedidos.sqlite, /api/frescos (GET abierto al piloto, cambiar solo con sesion).
  Carga inicial solo con lo de Tati: Buvas pide lun+mie, llega mar+jue; Naturalmente se pide lun a sab. Lo demas "falta"
  (hora, dura, que dia llega Naturalmente) y lo completa Tati en la pantalla. No cambia ningun pedido.
  pytest 144, navegador 390px. PUBLICADO 11/12 08:33 (OK de Francisco; main 3ab5d24; backups src.bak-20261211-0832 y
  *.sqlite.bak-20261211-0832). Verificado: contenedor arriba, fichas cargadas en la base real, /health 200,
  /calibrar sin sesion 303, POST /api/frescos sin sesion 401. FALTA: Tati completa las fichas.
  PARTE 2 "Frescos de hoy" - antes de escribir la cuenta, resolver: (a) codigos de Buvas sin foto de stock
  (281, 283, 1749, 282,1, 6.4): ver si estan muertos en Dux o con otro formato; (b) las ventas esconden faltantes
  (yogur griego, ensalada palta, bombones con stock 0 y pocas ventas): si no hubo ventas y stock 0, sugerir
  ideal - stock con el cartel "sin ventas recientes, puede que no hubo"; (c) El Trebol tiene ideal 0 en casi todos los
  frescos pero vende (yogur griego 9): se respeta ideal 0 = no se pide, salvo OK de Tati. Ventas son bajas
  (ej. 6 ensaladas palta en 3 semanas): redondear para arriba. PARTE 3 (sacarlos del semanal): toca
  build_order_review -> comparador, solo deben cambiar las filas de los frescos.
- OJO ventas (visto 09/12, 2 meses de facturas): San Jorge le "vende" a la cuenta BUENA VIDA EL TREBOL (13 comprobantes,
  $1,9 M) = pasajes de mercaderia entre sucursales. Hoy cuentan como venta de San Jorge en ventas_diarias. Decidir si
  se excluyen al calcular frescos. RESUELTO 09/12 con lo aprendido en gestor finanzas/tasks/negocio.md (2.1 y 2.2):
  "BUENA VIDA EL TREBOL" = pasamanos (mercaderia del Trebol que entra por San Jorge, al costo) -> se saltea al bajar
  ventas. PUBLICADO 09/12 23:02 (OK de Francisco; main 6d30581; backups *.bak-20261209-2302), antes de la 1ra bajada. La cuenta de Tati SI cuenta: es stock que sale.
- Foto de Francisco 09/12 (posible retiro interno, sin confirmar): medallones Mundo Vegetal quinoa-espinaca-zucchini x4
  y una tarta "Organic productos artesanales". Ninguno figura en la hoja Stock del 05/12 con ese nombre.
- Telegram (anotado aparte por Francisco 09/12), entra con el bot (paso 4 del ORDEN 09/12):
  a) VENCIDOS: mandar foto, lista, texto o audio de lo que se vencio -> el asistente lo suma a la app y el piloto
     aprende (hoy no se anota: se lo llevan a casa). Baja el pedido siguiente de ese producto.
  b) RETIROS INTERNOS: anotacion rapida de lo que se saca (Tati tiene cuenta cliente en Dux y se lleva al costo;
     Francisco se lleva cosas a casa; a veces no se anota en Dux). Hay que ESTUDIAR primero como se maneja hoy en
     Dux (ventas a cliente Tati, a costo, que falta) antes de proponer: si no se anota, el stock de Dux miente y el
     pedido sale mal.
     ESTUDIADO 09/12 (facturas Dux 10/10-09/12): Tati SI anota parte en Dux como venta a su cuenta "TATIANA CANETI"
     (27 comprobantes en San Jorge, $575 mil, a precio cargado). Francisco no tiene cuenta: lo suyo no queda en Dux.
     Francisco 09/12: quiere EMPEZAR YA con Telegram para anotar lo que se llevan con Tati para la familia.
     YA APRENDIDO (gestor finanzas/tasks/negocio.md 2.1 y 9.4): la cuenta TATIANA CANETI es A PROPOSITO el registro de lo
     que saca la familia y ajusta el stock (~27 por mes, $430 mil/mes). Los otros CANETI son clientes reales: nunca una
     regla por apellido solo. O sea: lo de Francisco tiene que terminar en esa misma cuenta.
     OK de Francisco 09/12 ("por ahora que vaya asi"). Propuesta Claude: el bot anota (texto o foto -> producto y cantidad, confirma con botones), la app lo guarda y
     una vez por semana le muestra a Tati la lista para cargarla en Dux a su cuenta (el stock de Dux queda bien; la app
     no escribe en Dux). Bot existente: ASISTENTE V2/bot-telegram (pendientes, long polling, CHATS_PERMITIDOS).
     BLOQUEO: getUpdates 09/12 = 0 mensajes: Francisco y Tati tienen que escribirle "hola" a @BuenaVidaasistente_bot.
     09/12 23:1x: Francisco escribio -> id 1330068833 (puesto en bot-telegram/.env CHATS_PERMITIDOS, backup
     _backup_20261209/). FALTA el id de Tati (que le escriba "hola" al bot). Con eso: construir "me lleve..." en el bot.
     11/12: Tati escribio -> id 8389927915 sumado a CHATS_PERMITIDOS (backup bot-telegram/_backup_20261211/).
     El bot NUNCA estuvo prendido: .env decia TELEGRAM_BOT_TOKEN (bot.py lee TELEGRAM_TOKEN, ya corregido) y falta
     ALEXA_TOKEN (esta en pedidos.env del servidor). HECHO en rama feat/bot-retiros (NO publicado): boton "Me lleve algo"
     -> sucursal -> texto libre -> /api/pendientes lista "retiros" (origen "telegram (nombre)"). Los retiros no salen en
     la lista general ni en Alexa; en la pestana Pendientes hay seccion "Se llevaron" con "Ya lo cargue en Dux".
     pytest app 146, bot 18. FALTA: OK de Francisco para publicar la app y prender el bot en el servidor (contenedor
     aparte, siempre prendido). Al prenderlo, borrar antes el "Hola" de Tati de la cola (si no, queda como tarea).
     Despues: foto de lo que se llevan, unir con productos de Dux, vencidos.
     PUBLICADO 11/12 10:54 (OK de Francisco; main; backups src.bak-20261211-1054 y *.sqlite.bak-20261211-1054).
     /health 200, /api/pendientes?lista=retiros responde. BOT PRENDIDO 11/12 en el servidor: contenedor
     buenavida-bot (docker run, --restart unless-stopped, 120 MB, fuera del compose), codigo en
     /opt/apps/bot-telegram/src, claves en /opt/apps/bot-telegram/bot.env (600). Actualizar: git archive
     HEAD:"ASISTENTE V2/bot-telegram" -> bot.tar, scp, vaciar src, tar, docker build -t buenavida-bot, docker rm -f
     buenavida-bot y docker run de nuevo con el mismo --env-file. "Hola" de Tati borrado de la cola antes de prender.
     FALTA: que Francisco y Tati prueben "Me lleve algo" desde el celu.
     11/12 12:15 prueba de Francisco: escribio "Hola me lleve algo" y "Me lleve mercaderia" sin tocar el boton -> quedaron
     como Tareas (cerrados). Arreglado y publicado: "me lleve/me llevo/nos llevamos ..." escrito arranca el retiro
     (si dice que, pide solo la sucursal y guarda; si es vago, pide sucursal y despues que); "hola" muestra los botones.

(11/12: bot fase 1 PUBLICADO; ver AVANCE abajo.)

## BOT FASE 1 - SEGUIR ACA (diseno 11/12, Francisco: "disena y ponete a laborar" = no pedir OK del diseno)
Diseno: ASISTENTE V2/bot-telegram/DISENO.html, publicado https://claude.ai/artifact/MWZvwDUNrt5MAhuyxP7Tjs
(tabla "si mandas X -> el bot hace Y" = lista de tests). Francisco 11/12: "antes de hacerme hacer 300 mil pruebas
usa la cabeza": Claude prueba todo con la IA real; Francisco hace UNA prueba final.
Claves (probadas 11/12, vivas): turnero/telegram/.env GROQ_API_KEY (whisper-large-v3-turbo, qwen/qwen3.8-27b) y
DEEP_SEEK_KEY (deepseek-flash, https://api.deepseek.com/chat/completions, saldo US$1,55 compartido con el Turnero).
Copiarlas al bot.env del servidor (no a git). Patron: turnero/docs/RELEVO-TELEGRAM-CHAT.md.
Pasos (commit+push despues de cada uno, rama feat/bot-fase1):
1. App: listas internas {"retiros","vencidos"} fuera de Alexa y de la lista general (pendientes_store.listar hoy
   excluye solo retiros); Lista Literal + "vencidos"; seccion Vencidos en /pendientes junto a Se llevaron;
   columna quien; boton "Cargado" (= hecho); GET /api/productos/buscar?q= (nombres de la planilla que ya lee la
   app; ver sheets_stock_control / order_service) con X-Alexa-Token. Corregir: POST /api/pendientes/{id}/editar.
2. Bot: ia.py -> DeepSeek devuelve JSON {renglones:[{tipo,producto,sku,cantidad,sucursal,fecha}], duda}. Contexto: ultimo
   renglon anotado por esa persona (para "no, eran 3"). Candidatos de producto via /api/productos/buscar. Respaldo:
   reglas (logic.leer_retiro + clasificar de Alexa) y si no, 4 botones "Que es esto?".
3. Audios: getFile -> Groq whisper (es) -> mismo camino, "Escuche: ...". Fotos/stickers: "por ahora texto y audios".
4. Guardar sin preguntar si no hay duda; respuesta con Deshacer / Corregir / Cambiar sucursal. Sucursal: la ultima
   de esa persona; la primera vez pregunta. Sin cantidad = 1.
5. Persistencia: PicklePersistence en volumen (/opt/data/bot-telegram) + cola en disco si la app no responde
   (reintenta cada minuto, avisa cuando subio). docker run con -v.
6. Lunes 9:00 (JobQueue): a Tati (id 8389927915) la lista de Se llevaron + Vencidos abiertos con boton Cargado.
7. Tests: tabla del diseno + 40 frases (18 frases reales de Alexa en pendientes.sqlite columna frase, las 2 de
   Francisco 11/12, variantes con faltas/mezclas) corridas contra DeepSeek real; todas como dice la tabla.
8. Publicar app (backups) + bot (bot.env con claves IA, -v volumen). Avisar a Francisco para la prueba final.
Piloto (aparte, leccion): leer Vencidos el lunes para pedir menos.
AVANCE 11/12 tarde (rama feat/bot-fase1, en GitHub; copia de trabajo aparte en sandbox/_wt-bot-fase1 para no pisar
al piloto). Pasos 1-7 HECHOS, NO publicado:
- App: listas vencidos (internas con retiros, fuera de Alexa), columnas quien y fecha (se agregan solas a la base del
  servidor al conectar), POST /{id}/editar, POST /{id}/deshacer (estado 'anulado', distinto de hecho: el piloto no lo
  cuenta), GET /api/productos/buscar?q= (X-Alexa-Token solo esa ruta exacta; tolera faltas; devuelve puntos; si la
  planilla no se lee, lista vacia). /pendientes: Se llevaron y Vencidos con boton Cargado y quien. pytest 157.
- Bot: ia.py (DeepSeek JSON, validacion estricta, fechas calculadas en codigo; audios con Groq whisper). El producto
  de la planilla se usa solo si no hay dudas (una sola coincidencia); si no, queda como lo dijeron. Respaldo: reglas y
  botones "Que es esto?". Guarda sin preguntar; sucursal recordada por persona; Deshacer/Corregir/Cambiar sucursal
  editan en el lugar. Cola en disco (BOT_DATOS/cola.json) reintenta cada minuto y avisa; memoria en bot.pickle.
  Lunes 9:00 a Tati (AVISO_LUNES_CHAT) con boton Cargado. requirements: python-telegram-bot[job-queue]. pytest 32.
- Probado con IA real: probar_ia.py 44/44 (16 frases de Alexa del servidor, las 2 de Francisco, tabla del diseno,
  variantes). Audio real (voz de Windows) -> Groq -> DeepSeek OK. Buscador contra la planilla real (3757 productos).
Revision final 11/12: si escriben la sucursal o la respuesta a "Que es esto?" en vez de tocar, ya no se pierde el
mensaje; aviso del lunes tope 25 renglones ("y N mas en la app"). pytest bot 35. NO HECHO del diseno: "lo marca para
revisar" cuando el producto no se encuentra en la planilla (queda como lo dijeron, sin marca).
EQUIPO Y ROLES 11/12 (Francisco: "la socia no tiene las mismas funciones que Tati"): equipo.json en BOT_DATOS.
Alguien nuevo toca Iniciar -> a Francisco (admin) le llegan botones Empleado San Jorge / Empleado El Trebol / Socia / No.
Empleado: sucursal fija, ve pendientes de su sucursal. Socia: anota y ve todo, sin Cargado ni aviso. Carga en Dux
(Tati, CARGA_DUX): aviso del lunes y Cargado. /equipo (Francisco) lista y saca. Hecho tambien "revisar" (columna en la
app; retiros/vencidos sin producto exacto de la planilla). pytest app 158, bot 40.
TATI = ACCESO TOTAL 11/12 (Francisco: "Tati y yo somos los manda mas"): Francisco y Tati aprueban gente (a los dos
les llega el pedido; el primero que toca decide), /equipo, Cargado. El aviso del lunes les llega a los dos (Francisco lo pidio). pytest bot 41.
PUBLICADO 11/12 18:36 (OK de Francisco "publica todo"; main 56a0fdf): app con backups src.bak-20261211-1836 y
*.sqlite.bak-20261211-1836; /health 200, /api/productos/buscar?q=avena trae productos, columnas quien/fecha/revisar
creadas. Bot: bot.env + DEEP_SEEK_KEY, GROQ_API_KEY, BOT_DATOS=/datos (backup bot.env.bak-*); src.bak-*; contenedor
con -v /opt/data/bot-telegram:/datos y 150 MB. equipo.json: Francisco admin, Tati carga. IA y busqueda probadas desde
el contenedor; Groq 200. FALTA: UNA prueba de Francisco desde el celu (un audio + que alguien toque Iniciar).
11/12 PRUEBA Francisco: texto y audio OK (ids 20-25 en pendientes; alguno puede ser prueba). Pregunta: "no se puede
cargar directo en Dux?". MEDIDO (solo GET): los retiros de Tati en Dux son COMPROBANTE_VENTA letra X (sin CAE, sin AFIP)
a cliente "TATIANA CANETI" (con enie) id_cliente 6344589, pto vta 1 (SJ) y 4; 23 en nov-dic. => crear ese mismo comprobante
por API (POST /v2/facturas) parece posible SIN facturar en AFIP; falta leer el esquema y probar con 1 renglon real (no
hay DELETE: un error se arregla a mano). Vencidos: la API no tiene ajuste de stock (solo compras suman) -> manual.

## BOT FASE 2 - CARGAR EN DUX CON UN BOTON (SEGUIR ACA; plan 11/12, OK de Francisco)
DECISION Francisco 11/12: Tati revisa y aprueba; nada entra a Dux sin su boton. Retiros Y VENCIDOS se cargan en Dux igual:
comprobante X a la cuenta de Tati ("terminan en casa", asi el stock baja). En la app el vencido sigue anotado como
vencido (lista aparte) para contar lo que se compro de mas.
PRUEBA HECHA 11/12 20:58 (OK de Francisco): POST /v2/facturas -> 201, X-00004-00002636, $631, SIN CAE (no AFIP), item
1651 AJEDREZ YERBA ANTIACIDA SIN PALO X100G ctd 1; stock San Jorge 7987 -> 7986. Cuerpo que anda:
{"id_empresa":5462,"id_sucursal":1,"id_personal":6341352,"id_cliente":6344589,"tipo_comp":"COMPROBANTE_VENTA",
"nro_pto_vta":"4","tipo_entrega":"ENTREGA_INMEDIATA","id_deposito":10752,"fecha_comprobante":"AAAA-MM-DD",
"observaciones":"...","productos":[{"cod_item":"1651","ctd":1,"precio_uni":631,"porc_desc":0,"porc_iva":0}]}
Sin precio_uni -> 400 generico "No se pudo generar la factura". Falta id_vendedor (los de Tati traen 6341352; el de
prueba salio sin vendedor). Precio: lista "SOBRE COSTO SAN JORGE" de GET /v2/items (Tati usa ese precio con 10-20% desc).
El de prueba queda en Dux: si Francisco no se llevo la yerba, Tati lo anula a mano.
Pasos (rama nueva feat/dux-retiros, commit+push por paso):
1. App: guardar sku (cod_item) en cada renglon de retiros/vencidos (columna nueva; el bot ya lo encuentra al buscar;
   en "revisar" Tati elige el producto de la lista de parecidos -> sku). Columna dux (comprobante) para no cargar 2 veces.
2. App: servicio dux_retiros.py: arma 1 comprobante por sucursal con los renglones aprobados; precio de GET /v2/items;
   id_vendedor 6341352. Freno de duplicados: marca "cargando" antes del POST; con 503/timeout NO reintenta: busca con
   GET /v2/facturas del dia (cliente 6344589, observaciones) si ya entro. Sin DELETE: un error lo anula Tati a mano.
3. App: en "Para cargar en Dux" cada renglon editable (producto, cantidad) + boton "Aprobar y cargar en Dux"
   (solo Tati/Francisco). Muestra el comprobante X que quedo. Vencidos igual, pero siguen contando como vencidos.
4. Bot: en el aviso del lunes, boton "Aprobar todo y cargar en Dux" (si no hay renglones "revisar"); los dudosos -> app.
5. Tests con Dux falso; prueba real con 1 renglon que Tati mire en Dux.
RESPUESTAS Francisco 12/12 (B-001/2/3): (1) descuento 20% por defecto sobre "SOBRE COSTO SAN JORGE".
(2) En El Trebol Tati no se lleva nada: la que se lleva ahi es MELANI HUENS, socia de esa sucursal -> sus retiros van a
SU cuenta (buscar con GET su id_cliente en Dux y un comprobante X de suc 2: pto vta, deposito 10754, vendedor).
(3) Cantidad = unidades de la presentacion del producto en Dux: AJEDREZ X100G y se llevan 500 g -> ctd 5. Depende del
producto: el bot/app convierte gramos a unidades segun el tamano del nombre (X100G, X500G, X1KG...).
HECHO 12/12 rama feat/llevado-duenos, PUBLICADO 12/12 10:25 (OK Francisco; main 7a51f37; auditoria Opus 0 graves,
6 riesgos chicos arreglados; backups src.bak-20261212-1024 y *.sqlite.bak-20261212-1024; verificado: 5 retiros + 1 vencido
+ 2 pendientes intactos, duenos creados, /health 200, POST duenos sin sesion 401, el bot busca y lee). Detalle: pantalla Pendientes con "Llevado por duenos (consumo propio)" y
"Productos que vencieron", etiqueta de origen (Alexa/Telegram/A mano), tabla duenos editable (Tati, Fran SJ; Mela ET),
columna llevo (se llena sola si anota un dueno: primer nombre empieza con el del dueno; "Franco" tambien daria Fran), columnas sku/producto
+ buscador que aprende (tabla aprendidos; /api/productos/buscar devuelve lo aprendido solo -> el bot lo toma).
ANTES DEL PASO 2 (cargar en Dux): (a) llevo por ROL desde el bot (equipo.py sabe quien es Tati/Francisco/socia), no por
nombre; (b) el bot manda el sku que ya encontro (hoy lo pierde: renglones reconocidos quedan "falta elegir producto");
(c) textos del bot todavia dicen "Se llevaron (cuenta TATIANA CANETI)" y "Vencidos" -> pasar a los nombres nuevos.
12/12 HECHOS a, b, c en rama feat/bot-sku-rol (NO publicado): la app acepta sku/producto/llevo al anotar y sku/producto
al corregir; lo elegido por una persona (aprendidos) manda sobre lo del bot; el bot nunca ensena. Empleado -> llevo "" (un
"Franco" no queda como Fran). Corregir el producto cambia o borra el codigo (no queda un sku viejo para Dux). Cola vieja sin
sku sube igual. Revision Opus: 1 grave arreglado (cambiar lo que encontro el bot ensenaba mal el nombre de la planilla) +
corregir desde el bot respeta lo aprendido. pytest app 173, bot 44.
PUBLICADO 12/12 11:28 (OK Francisco; main 4e29df4). App: backups src.bak-20261212-1128 y *.sqlite.bak-20261212-1128;
/health 200, datos intactos (5 retiros, 1 vencido, 3 duenos). Bot: src.bak-* y /opt/data/bot-telegram.bak-*; contenedor
nuevo, desde adentro "yerba ajedrez" -> sku 131619181512. SIGUIENTE: BOT FASE 2 paso 2 (servicio dux_retiros.py).
PENDIENTE (Francisco 12/12): usar el sku de los vencidos para calibrar el stock ideal (hoy solo se guarda; el piloto y
el ideal no lo leen todavia).
MEJORA A FUTURO BOT (Francisco 12/12): TAREAS PARA EMPLEADOS. Tati o Francisco (y Mela solo si ellos se lo habilitan)
le arman a un empleado una lista de tareas. El empleado escribe "que tengo que hacer hoy?" / "mis pendientes" y el bot le
despliega su lista; las tacha de a una a medida que las hace (ej: "pasar la bolsa de tutuca de X a Y", "hacer el control
de stock aleatorio"). Algunas tareas abren una micro app desde el mismo chat (ej: control aleatorio de stock, ya charlado)
y al terminar vuelve a la lista. A pensar: tareas de una vez vs repetidas (todos los dias/lunes), quien ve si se hizo,
aviso si queda sin hacer. Va despues de cargar en Dux.
MEJORA A FUTURO (Francisco 12/12, para vender la app): en "Llevado por duenos" elegir de la lista de clientes de Dux
a quien se le carga cada cosa (hoy fijo: Tati -> TATIANA CANETI id 6344589; Melani -> su cuenta). Que cada negocio
configure sus duenos y sus cuentas de Dux, sin tocar codigo.
AL PUBLICAR: la primera vez equipo.json se arma con ADMINS o, si no esta, CHATS_PERMITIDOS menos Tati = admins. Mirar
el bot.env del servidor: si CHATS_PERMITIDOS tiene a alguien que no es Francisco ni Tati, poner ADMINS=<id Francisco>.
FALTA paso 8 (con OK de Francisco): merge a main; backup y publicar app; en el servidor ver que
/api/productos/buscar?q=avena traiga productos (credenciales de la planilla); bot.env + DEEP_SEEK_KEY y GROQ_API_KEY;
mkdir /opt/data/bot-telegram; rebuild y docker run con -e BOT_DATOS=/datos -v /opt/data/bot-telegram:/datos; ver que
Tati este en CHATS_PERMITIDOS (para el boton Cargado). Despues: UNA prueba de Francisco desde el celu.

Lista vieja (antes del diseno):
1. Diseno de la app ideal - HECHO 07/12, ver arriba.
2. Bot de Telegram (@BuenaVidaasistente_bot, token en ASISTENTE V2/bot-telegram/.env): mismas
   funciones que Alexa + tachar con botones + IA propia como el Turnero; usa /api/pendientes
   (manda lista y sucursal explicitas, origen "telegram"). Es el respaldo cuando Alexa falla.
3. Plantillas de distribuidoras llenadas igual que a mano: Tahona primero (se baja sola de su
   Google Sheet), Vitalia con boton para subir la plantilla.
4. Casilla "guardar como nuevo ideal" al cambiar cantidades en el pedido (apagada por defecto).
5. Piloto de los lunes (memoria plan-piloto-lunes): que deje pedidos cargados en la app web.

**SEGUIR ACA (07/12, app ideal):** proximo paso = DISENO en una pagina (artifact, Francisco no lee .md), que
revise el ingeniero y apruebe Francisco. Orden propuesto (sin OK explicito todavia): (1) "nada se
pierde" (pedido en camino hasta que llega; si no llega o no habia -> pendiente al proveedor de
respaldo) + (2) semaforo del stock ideal, ambos dentro de la app web; (3) bot de empleados
(Telegram, chats privados, botones, microapps); (4) Alexa + que la app ensene a Tati. Incluye lo
que falta en la app para que el piloto deje pedidos (no tiene donde guardarlos: calcula en vivo).
Fotos diarias del stock: el sync de las 5:00 hace backup de la planilla antes de escribir (quedan
30, /opt/data/pedidos/backups_sheet en el servidor); sirven para medir dias en 0, verificar.
Reparto propuesto: programa sin IA (ventas, cobertura, subir pedidos) / piloto lunes en charla
corta (sugerir pedidos) / piloto mensual (stock ideal) / ingeniero mensual (revisar la cadena).
Alexa: esperando que Tati cree la cuenta de desarrolladora e invite a Francisco.
07/12: Francisco entro a developer.amazon.com con la cuenta de Tati y esta registrando (nombre legal
= el del DNI de Tati); falta invitarlo como Administrator.
**Sumar al diseno (Francisco 07/12):**
- Aprender: cada cambio de Tati en un pedido trae casilla "guardar como nuevo ideal", APAGADA de
  entrada. Hoy ni la web ni la compu aprenden al generar (solo con los botones de sugerencias).
- Planillas de distribuidora, identicas a llenadas a mano. Tahona: la app baja sola la planilla
  actualizada (precios) de https://docs.google.com/spreadsheets/d/1iMgie9d-_IhnSMq6pz41KgzA7Udc5Vhl
  y la llena. Vitalia (se pide por wsp; copia en https://docs.google.com/spreadsheets/d/1-onobWPHfZDs8jZGHz6SlyaLo0k3fB9W):
  boton "subir planilla del distribuidor" antes de generar. Primera vez: unir nombres nuestros con
  los del distribuidor, Tati confirma una vez y queda guardado. Empezar por Tahona.
- Hecho 07/12: Excel sin "Stock real" salvo que se tilde "Incluir stock real en el Excel"
  (web y compu); la web muestra "hay X de Y ideal" y el cartel "esto no cambia el stock ideal".

**Lo que le pesa a Tati (dicho por Francisco):**
- Dudar si los stock ideales estan bien (pide de mas o de menos).
- Olvidarse de cosas: la distribuidora designada no tiene un producto, le avisan por WhatsApp
  DESPUES del pedido (o no le avisan) y tiene que pedirlo en otra; a veces se olvida.
- Darse cuenta tarde de que faltan cosas por pedidos mal hechos (San Jorge y SOBRE TODO El Trebol),
  o comprar de mas. "Punto importante a estudiar solucion."

**Pedidos de Francisco:**
- Que la app le vaya ensenando a Tati a organizarse con el negocio y a anotar problemas.
- Salud del stock de Dux: como confiar en el stock y como irlo testeando.
- Bot tipo el de Telegram del turnero que habla con cada empleado (grupo con todos "suena a
  quilombo"): "figuran X unidades de tal cosa, me resulta raro, podes chequear?", productos que se
  venden con stock negativo, "llego el pedido de tal distribuidora?", foto de la boleta corregida
  (lo que llego vs lo que dice la boleta). Con las fotos el sistema aprende que llego y controla
  si la carga en Dux se hizo bien.
- Alexa: los chicos la usan para anotar pendientes, faltantes, cosas a comprar y pagar, tareas.
  El bot deberia tener esa info; si no se puede automatico, recordarle a alguien que la mande.
  Verificado 07/12: Amazon corto el acceso de apps externas a las listas de Alexa el 01/07/2024
  (List Management API). Automatico directo no se puede.

**Propuesta de Claude (07/12, sin aprobar):**
1. Bandeja del lunes: LISTOS (el piloto esta seguro) / PARA MIRAR (algo raro, con el motivo) /
   DECIDIS VOS (reglas: ideal, temporada). Cada sugerencia con su porque en una linea.
2. Hablarle a la app (texto o voz desde el celu): "subi las almendras a 10", "a Zucchi no le pido".
3. Un boton por proveedor "Generar y mandar": WhatsApp armado, carrito cargado o Excel.
4. Confianza que crece: si 3 semanas seguidas Tati acepta sin cambios a un proveedor, la app
   pregunta "lo mando solo?". Meta: que cada mes revise MENOS, no que revise mejor.
5. Foto de la boleta -> se compara con lo pedido; proveedor que falla seguido -> sugerir otro.
6. Resumen del viernes: que falto, que sobro, plata parada -> community manager para promos.

**Mas pedidos de Francisco para el bot (07/12):**
- Corregir stock desde el bot ("hay 900 huevos, no 9000"). Si no se puede, que pregunte "lo cambio
  o no". Dux NO deja escribir la cantidad de stock por API (medido 19/10, ver `API DE DUX - la v2,
  medido...md`); si deja escribir minimo e ideal. => la correccion queda anotada, la app la usa
  para el pedido al toque, y va a una lista "corregir en Dux" con boton "ya lo corregi"; al otro
  dia se verifica contra Dux.
- Botoneras bien pensadas (nada de charla que meta dudas o controversia).
- El empleado no esta al pedo: no atosigarlo, tono amigable, guiarlo, "cuando puedas".
  Prioridades: urgente / en el dia / en la semana.
- Microapps dentro del bot. Ej: test de salud de stock: "podes hacer un test?" -> si dice que si,
  le manda 5 a 10 productos para contar; de paso se corrige el stock, sobre todo lo importante.

**Ideas de Claude para el bot (07/12, sin aprobar):** juntar pedidos en 1 mensaje a la manana y
1 a la tarde (no de a uno), boton "mas tarde"; test de stock elige mezcla de los que mas se venden
+ sospechosos (negativos, se vendian y pararon, numeros raros) + algunos al azar; microapps
"llego un pedido" (checklist con botones + foto boleta), "se termino algo" (-> pendiente del
proximo pedido), "audio al bot" (lo transcribe y lo anota: reemplaza a la lista de Alexa);
nota de salud del stock por sucursal (% de conteos que dieron bien) para que Tati vea si puede
confiar; agradecer y mostrar para que sirvio ("con esto el pedido del lunes sale mejor").
Alexa: habilidad propia = "Alexa, abri Buena Vida" + "anota que faltan almendras" (incomodo).

**Foto de boleta (Francisco 07/12):** el bot ensena a sacarla: que se lea la distribuidora (si no,
que la escriban a mano en la boleta), que se vea la fecha, legible, correcciones visibles a simple
vista (tachados, numeros nuevos). Puede sumar una observacion por Telegram si quiere explicar algo.
Claude suma: el bot revisa la foto al toque y si no se lee pide otra en el momento (no dias despues).

**Alexa (Francisco 07/12): ELIGE LA HABILIDAD PROPIA**, no el audio por Telegram (agarrar el
telefono son mas pasos; no hay otro aparato con microfono). Lo que se sabe: una habilidad en modo
desarrollo anda en un Echo registrado con la MISMA cuenta de Amazon que la cuenta de desarrollador,
sin publicarla; el idioma del Echo tiene que coincidir con el de la habilidad. A verificar con una
prueba: frase de una sola vez ("Alexa, pedile a Buena Vida que anote ...") en espanol, texto libre
(AMAZON.SearchQuery), y si una rutina de Alexa puede acortar la frase. La habilidad manda lo dicho
al servidor de la app (https) y cae en la lista de pendientes del bot.
Cuenta (07/12): el Echo esta en la cuenta de Amazon de TATI, en espanol. Beta test NO sirve (vence a
los 90 dias). Camino: Tati crea cuenta de desarrollador de Amazon (gratis) con ese mismo mail e invita
a Francisco como usuario (permisos de usuario); la habilidad se arma ahi en modo desarrollo, en los 3
espanoles (es-US, es-MX, es-ES), y anda en su Echo sin publicarla.

## LOS LUNES EL PILOTO ARMA LA SEMANA (Francisco y Tati, 2026-12-06) - ES LA ETAPA 2, PANTALLA = APP WEB

1. Lunes a la manana (solo lunes) se abre solo el piloto (tarea programada de Windows; si la compu
   estaba apagada, al prenderla). Tiene que arrancar sin preguntar nada ni pedir permisos.
2. Repasa las 2 sucursales con el metodo de L-044 (`piloto-pedido/memoria/lecciones.md`,
   `piloto-pedido/prioridad/`): ventas de los ultimos 3 meses, ultima compra, pedidos que no llegaron,
   stocks rotos de Dux.
3. USA la app web publicada (erp.buenavidaonline.com, token X-BV-Token): deja los pedidos de cada
   sucursal y distribuidora CARGADOS en la pantalla de pedidos (productos, cantidades, el porque),
   marcados "preparado por el piloto". Tati revisa, cambia y toca Generar. No se arma otra pantalla.
4. Segunda tarea del lunes: stock ideal sugerido segun consumo real (actual -> sugerido, el porque).
   Tati acepta o no; con OK se cambia la planilla, con copia antes. Lo que no esta en Dux no se toca
   (ya no se pide solo, regla de Tati 11/11).
5. Nunca compra. Carritos solo cuando Tati dice "arranca con San Jorge". Lo que Tati acepta, cambia
   o rechaza queda guardado y el piloto lo lee el lunes siguiente.
6. Orden: (1) repaso a mano de las 2 sucursales, Tati lo compara con el del 01/12; (2) el piloto deja
   pedidos cargados en la app; (3) arranque solo los lunes; (4) stock ideal sugerido, aprendizaje, botones.

## COMO SEGUIR (2026-11-01 en adelante) - LEER PRIMERO

**2026-11-09 tarde - EN CURSO: LA PANTALLA (etapa 1b), construida de una vez.** Tati se enojo con razon:
despues de semanas habia solo "pedales" (frenos, equivalencias, armar.js), ninguna pantalla para usar
("sos un vende humo"). Pidio "algo como la gente, que pueda usar alguien que no sabe usar Claude Code",
sin apuro. Regla nueva: en cada reporte decir PRIMERO que se puede abrir y usar hoy y que no existe.
Checklist viva: `../tasks/todo.md`. Archivos: `ASISTENTE V2/pantalla/`.
- `servidor.py` (FastAPI, 127.0.0.1:8770, solo local). Decisiones:
  - El calculo NO se reescribe: pide a la app web por HTTP (`/api/orders/review`, `/orders/export`,
    diff 0 contra la desktop). Se niega a trabajar si `/health` de la app web no dice `sheets`
    (si no, calcularia con datos de prueba = pedido falso). La app web corre en 8000 con cwd `app web/`.
  - Semanas por proveedor: hoja `proveedores datos` leida cruda con gspread (la llave de `app local`).
  - Generar = mismos Excel y misma carpeta que la desktop (`Escritorio/PEDIDOS GENERADOS <SUC>/Pedido
    semanal - Semana N - AAAA-MM-DD HH.MM/PEDIDO - X.xlsx`) + NOTA DE CONTROL portada. Asi el piloto
    viejo y `armar.js` los encuentran sin cambios.
  - Estado de cada proveedor, leido de lo que ya escriben las herramientas: generado (carpeta del
    escritorio, ultimos 10 dias, por numero de semana), carrito armado (`listas/<clave>.hecho` = ruta
    del Excel), comprado (`datos/pedidos_comprados.jsonl`, via el 8765).
  - Armar carrito = `node armar.js <clave>` en fila, UNO POR VEZ (el 8765 guarda un solo pedido a la
    vez: dos cargas juntas se pisan). Prende el 8765 y el Chrome de la sucursal si estan apagados.
  - Cambios de Tati (tildes, cantidades, pasar a proveedor 2) se guardan en el servidor
    (`pantalla/estado/ajustes.json`), no en el navegador: asi el chat los ve. Al generar se borran.
  - Chat: `claude -p --output-format stream-json --include-partial-messages`, cwd `piloto-pedido`
    (mismos frenos de `freno.js`), una sola charla (`--session-id` y despues `--resume`), contexto
    de pantalla armado por el servidor en cada mensaje, instrucciones en `instrucciones_chat.md`.
- Mientras se construia, Tati estaba usando el piloto viejo: NO se toco 8765, Chrome 9222/9223, ni
  las carpetas PEDIDOS del escritorio real. Pruebas con escritorio falso (`BV_ESCRITORIO`) y copia.
- **FRENADO por Tati a mitad ("ya fue, sos muy lento").** Escrito sin probar ni commitear:
  `pantalla/servidor.py`, `pantalla/instrucciones_chat.md`, `pantalla/static/index.html`. Faltan
  `static/estilo.css`, `static/app.js`, `ABRIR PEDIDOS.bat`, acceso directo, `.gitignore` de
  `pantalla/estado/`, y todas las pruebas de `tasks/todo.md`. No retomar sin que Tati lo pida.
- Falta despues (no hoy): editar semana por sucursal (etapa 3, escribe la hoja), sugerida por
  ventas, boletas en la misma pantalla.

**PROPUESTA A EVALUAR (2026-11-09 noche, sesion del piloto con Francisco). NO es decision.** La
proxima sesion la lee junto con lo pendiente y la ADOPTA solo si es mejor y complementa lo que ya
estaba pensado; si no, la DESCARTA y anota por que en una linea. Lo que ya esta en el plan (0b foto
de Dux, calculo por app web, JSON por pedido, trabajos, candado por cuenta, "armar" con boton de
Tati) no se repite aca. Lo que NO estaba:
1. **Pre-armado al prender la PC (sin Claude, sin tocar carritos):** foto de Dux (0b) -> abrir los
   dos Chrome (9222/9223) -> chequear sesion SOLO de los proveedores con motor (no abrir todas las
   webs: el 9/11 Tati vio Babka abrirse y se asusto) -> mirar si los carritos estan vacios ->
   bajar catalogo completo con PRECIO de cada distribuidora con motor (`bajar-web-odoo.js`) ->
   aviso "todo listo". Claude entra solo si ese dia hay pedido. Origen: el 9/11 se perdieron 2 h
   en Chrome cerrado y sesiones vencidas descubiertas tarde (L-040).
2. **Pedidos del dia generados solos como BORRADOR:** nunca en las carpetas `PEDIDOS ...` del
   escritorio (`armar.js` toma el Excel mas nuevo y cargaria el borrador). Carpeta aparte, se
   compara contra el que genera Tati; pasa a oficial solo tras varias semanas iguales (D2).
3. **C-017 en codigo:** producto repetido en pedidos de dos distribuidoras -> una sola vez, en la
   mas barata. Necesita precios comparables: Zucchi/Bensor esconden el mayorista sin sesion (el
   9/11 no se pudieron leer).
4. **Prerrequisitos antes de automatizar nada** (si no, se repiten los errores sin nadie mirando):
   - L-039: `preparar-pedido.py` no divide cajas de Pepino ("x 50grs x 12u", "x 10u x 1 caja").
   - Grabar solo con `aprender-proveedor.py` lo que se carga a mano en cada corrida (el 9/11 hubo
     ~130 productos que la vez anterior no se grabaron).
5. **Permisos:** `HACER PEDIDO.bat` arranca Claude con `--permission-mode bypassPermissions`; el
   cartel asusto a Tati y no lo uso. Sin bypass pide permiso todo el tiempo. Cambiar a modo normal
   + lista de permitidos en `.claude/settings.json` (los frenos de `freno.js` siguen). Definir lo
   mismo para el chat de la pantalla (`claude -p`), que hoy no dice con que modo corre.
6. **Riesgos anotados:** token de Dux (que lo lea un programa, no Claude); pedido con stock viejo
   (mostrar hora de la foto); duplicar generacion; cuentas compartidas.

**HECHO 2026-11-09 al cierre:** todo lo de abajo quedo commiteado en 2 commits: `data(piloto)` con lo
aprendido y `wip(pantalla)` con el borrador y este plan. Falta solo SUBIR (lo hace una persona):
`git -C "<carpeta app generadora>" push`.

**(viejo) ANTES DE GUARDAR NADA (Francisco, 2026-11-09): leer y ordenar lo que quedo sin commitear.** Al
cierre del 9/11, `main` esta 5 commits adelante de `origin/main` (sin subir) y quedo esto suelto.
La proxima sesion LEE cada cosa (diff o contenido) antes de commitear, la agrupa en commits
coherentes por tema y deja todo listo para subir. Subir lo hace una persona (ver REPOSITORIO).
Modificados:
- `ASISTENTE V2/PLAN.md` (bloque "pantalla" de la tarde + esta propuesta).
- `datos/equivalencias_proveedores.json` + `.journal.jsonl`, `datos/ids_carrito_conscienciav.json`
  (aprendido el 9/11: Pepino 12, CV 39, Zucchi 2, Almacen 1). Dato critico: backup fechado antes de
  cualquier movimiento; mirar si `datos/` se commitea o esta excluido a proposito.
- `piloto-pedido/listas/cv-sj*.json` (4 archivos de la corrida de CV San Jorge).
Nuevos sin seguimiento:
- `ASISTENTE V2/pantalla/` (servidor.py, instrucciones_chat.md, static/index.html): escrito SIN
  probar, frenado por Tati. Decidir si va como borrador o espera; falta su `.gitignore` de `estado/`.
- `datos/ids_carrito_pepino.json`, `datos/pedidos_comprados.jsonl`, `datos/rechazos_matcheo_pepino.jsonl`.
- `piloto-pedido/listas/*-decisiones-2026-11-09.json` (almacen, conscienciav, pepino, zucchi).
- `tasks/` (todo.md de la pantalla).

**2026-11-09:** QTV (47) y Babka (28) aprendidos mirando su web completa (`bajar-web-odoo.js`); 9 dudas en
PREGUNTAS PARA TATI (P-031 a P-039). Arreglado un error mio del 3/11: la copia de seguridad pasaba los 260
caracteres de Windows y, como sin copia no se guarda, ninguna equivalencia se podia grabar (y cargar un
pedido con productos nuevos fallaba). Babka y QTV ya estan en `carritos.json`: falta un pedido real.
Faltan las direcciones web de Dulce Vida, Gruppo Naturale, Vento y Esteban Sbodio.

**REPOSITORIO (2026-11-04):** `carenafrancisco-crypto/asistente-v2-buena-vida`, privado. Es la carpeta
`app generadora de pedidos buena vida` entera, con su historia; el repo viejo dejo de seguirla. Nada se
movio. La nota `SESION DE 19 DE JUNIO...txt` tenia la clave de Memanto: quedo fuera de este repo, pero
sigue en la historia del repo viejo (privado). Rotar esa clave. Backup previo:
`../_backup_2026-11-04/` (historia completa, trabajo sin guardar, datos). Subir a main lo hace una
persona: la configuracion global no deja a Claude.

**PROXIMO PASO DE LA APP (2026-11-04): frenos de seguridad -> carritos con un click -> pantalla con chat.**
El recuadro NO es la app: queda como esta y sus pendientes (abajo) son aparte.
**Requisito nuevo (Tati, 2026-11-04):** a futuro la app se tiene que poder usar desde cualquier
computadora; hoy se usa esta PC. No atar el diseno a esta maquina. Falta averiguar como comprar desde otra PC un
carrito armado en el Chrome del sistema. **D2 RESUELTA (2026-11-04):** las apps generadoras de hoy (local y web) siguen como estan. La
migracion se hace SOLO cuando el sistema nuevo sea identico y ampliamente superador al que se usa.
Hasta entonces conviven: nada se apaga. Excepciones por sucursal: la app nueva las usa, y el
generador actual sigue dando su resultado.
**Regla (Tati, 2026-11-04):** si la charla se va del plan, avisarlo en el momento.

**Hecho 2026-11-04 - frenos:** `piloto-pedido/frenos/freno.js` + `.claude/settings.json` en piloto y
boletas. Frena comprar, escribirle a Dux, escribir a mano en datos/ y tocar el freno. Consultar a Dux se
deja, con la clave: el piloto y boletas buscan ahi lo que no esta en las listas guardadas (pedido de Tati,
2026-11-04). Cuando exista la pantalla, evaluar que la consulta pase por el asistente y Claude no vea la clave.

**Hecho 2026-11-04 - `armar.js` igual para todas:** Pepino y Consciencia ahora arrancan como las demas
(Excel mas nuevo del escritorio; frenan si es viejo, ya cargado o de otra sucursal). Antes usaban lo
ultimo subido al asistente, que podia ser viejo, y quedaban trabados tras armar una vez. Frena tambien
si el carrito Odoo tiene cosas fuera del pedido. Probado en copia, escritorio falso y SIN Chrome: los 4
frenos y la subida. **Falta probar con carrito real:** los pasos que tocan Chrome no corrieron.
Pepino SJ (51 lineas): 35 se cargan solas; las otras 16 son el limite real para "unos minutos".

**Inventario medido 2026-11-04 (hoja `proveedores datos`, solo lectura; ojo: leer con
`numericise_ignore=["all"]` o "1,2" llega como 12):** 89 proveedores, 50 con semana. Metodo: wsp 69,
pagina web 10, excel 4, vacio 6. Proveedores por semana / con motor de carrito: S1 20/0, S2 17/2,
S3 26/3, S4 28/3.
**Decision de Tati (2026-11-04), esto manda:** a los de WhatsApp se les manda el pedido generado (hoy
Excel; PDF o texto para copiar son opciones de ultima) y listo. **Boton o mensaje que abra WhatsApp:
idea guardada para mas adelante, no descartada; ahora no se gasta energia ahi.** Ahora el sistema se
enfoca en dos tipos:
1. **Pagina web, carga a mano (lo principal, para esto existe):** 6 con motor. Faltan Babka, QTV, Dulce
   Vida, Esteban Sbodio, Gruppo Naturale, Vento.
2. **Excel personalizado por WhatsApp (AL FINAL):** Tahona. Tati va a pasar el link de donde se baja
   el Excel, para que el sistema aprenda como se baja y como se llena. Gluten Free y Vitalia tambien
   figuran como `excel` en la hoja: preguntar si son igual cuando se llegue a esto.
**Para 0b:** ya existe `scripts/bajar_ventas_dux.py`; leerlo antes de escribir nada.

**RECUADRO DEL CARRITO (2026-11-04, commit d38aad0):** hecho y probado en pagina falsa + Chrome aparte:
arrastrable, lista unica "Falta resolver", otras distribuidoras, boton "Ya lo compre", Almacen.
Pendiente del recuadro:
- [ ] Probar en una pagina real (distribuidora que Tati NO tenga por comprar), sobre todo Almacen.
- [ ] Chat con Claude adentro del recuadro. Tati dijo "hace todo eso". Requiere antes el hook de frenos.
- [ ] Mostrar en algun lado lo marcado en `datos/pedidos_comprados.jsonl` (hoy solo se anota).
- [ ] Regla "todas las distribuidoras": `carrito-odoo.js` y `carrito-almacen.js` no guardan
      `<clave>-resultado.json` como `carrito-woo.js`: en Pepino, Consciencia y Almacen el motivo
      sale generico ("No esta en el carrito") en vez de lo que contesto la web.

**ULTIMO ESTADO (2026-11-03):** etapa 0a de equivalencias HECHA, probada en tests y andando sobre una copia (ver "Hecho el
2026-11-03" abajo). Proximo: lo que queda de 0a (enmendar reglas de app web, espera D2) y arrancar
0b + el primer paso de 1a. El backend 8765 estaba apagado: el codigo nuevo entra la proxima vez que
se prenda (por `HACER PEDIDO.bat` o `CARGAR BOLETAS.bat`), sin que nadie haga nada.

**Hecho el 2026-11-03 (etapa 0a, equivalencias):**
- [x] Backup fresco `_backup_2026-11-03/` (el del 31 ya estaba viejo: el archivo cambio el 2/11).
- [x] Linea de base de tests: 83 pasaban. Despues: 89 pasan (6 nuevos en `tests/test_equivalencias_blindaje.py`).
- [x] Archivo vivo: 6093 registros, 0 claves duplicadas (el freno de "no bajar cantidad" no choca).
- [x] `matcher_store.py`: `EquivalencesCorruptError` (archivo roto = error, nunca base vacia);
      `equivalences_lock` (candado entre procesos, reentrante, `datos/equivalencias_proveedores.lock`,
      ignorado por git); `save_equivalences_db(..., allow_shrink=False)` (niega bajar cantidad, backup
      obligatorio, rename atomico estricto sin caer a escritura en el lugar); las 5 escritoras con
      candado; deshacer una equivalencia nueva usa `allow_shrink`; `upsert_equivalence_records`
      (varias de una: una lectura, un guardado, un backup) + `build_equivalence_record`.
- [x] `server.py`: su lector delega al store; las 3 escrituras pasan por el store con candado; las 2
      que no tenian journal ahora lo tienen.
- [x] `aprender-proveedor.py`: candado durante toda la corrida y UN guardado (antes: un backup de
      6,7 MB por producto, que barria los 120 backups rotativos). Errores de un producto ya no cortan
      la corrida: van a la lista de errores.
- [x] `consolidar_equivalencias_proveedor.py`: se niega a escribir el archivo vivo.
- [x] ROADMAP del asistente 1: 1.2 y 1.5 marcados como viejos.
- [x] Pruebas: archivo truncado -> niega leer y escribir, archivo intacto; bajar cantidad -> niega;
      2 procesos x 50 = 100 registros y 100 lineas de journal (SIN el candado se perdian 8 de 100:
      la prueba mide lo que dice); humo sobre COPIA del archivo real: 6093 -> 6093 al guardar igual,
      6094 tras un alta, 0,3 s guardar / 0,6 s alta. Archivo vivo intacto (cmp con el backup).
- [x] Ajuste tras prueba: al cargar un pedido se guarda una vez por producto. Backup como maximo
      cada 10 min (entre backups manda el journal) y la cantidad en disco se recuerda por fecha y tamanio
      del archivo para no releer 6,7 MB en cada guardado. 90 tests pasan (83 antes + 7 nuevos).
- [x] **Probado ANDANDO sobre una copia del asistente** (puerto 8799, sin Chrome ni carritos):
      health OK, /boletas 200, /api/equivalences OK, pedido real de Pepino SJ (51 items) cargado:
      mismo resultado item por item que el codigo viejo y mismo tiempo (4,5-4,9 s nuevo vs 4,6-4,7 s
      viejo, con el mismo archivo de sesion); confirmar + deshacer: 6093 -> 6094 -> 6093;
      aprender-proveedor.py con 3 decisiones: 2 guardadas, 1 error informado, 1 solo guardado.
      Archivo real intacto (cmp con `_backup_2026-11-03`).
- [ ] Pendiente de 0a: enmendar reglas de `app web/ROADMAP.md` ("no escribe la Sheet", "no mezclar
      con el asistente"). Depende de D2.

**3ra revision de Fable (2026-11-03) sobre el reorden. De acuerdo con la direccion, con ajustes
(ya incorporados abajo):**
- Etapa 1 partida: **1a** sin pantalla (P-006 para Woo, pedido JSON, trabajos, candado por cuenta,
  hook, que protege tambien al piloto de hoy) y **1b** (pantalla minima + chat + segundo puerto; espera D6).
  `armar.js todos` ya existe: 1a es hacerlo confiable y cubrir mas proveedores.
- **Primer paso de 1a:** listar los proveedores de una semana real con su `metodo de pedido` (hoja
  `proveedores datos`). Hoy solo 6 proveedores x 2 sucursales tienen motor de carrito
  (`piloto-pedido/carritos.json`); Babka, QTV, Nutrer configurados sin carrito; los de WhatsApp
  necesitan otra cosa (mensaje listo para pegar). Los "5 min por proveedor" valen solo para los
  que tienen motor.
- **Medir minutos reales por proveedor ahora** (la linea de base es estimacion de Tati).
- P-006 frena solo a Zucchi y Bensor, no al resto.
- **Etapa 2:** la mercaderia parada sale ya (stock + ventas + costo). La sugerida se muestra SOLO
  para comparar al lado del generador hasta tener ~3 meses de fotos de stock para el backtest.
  "Dias hasta el proximo pedido" en una sola funcion.
- **Para que pueda evolucionar sin romper:** Claude nunca edita el proceso que esta corriendo;
  todo cambio se hace sobre copia, con tests, y se aplica al reiniciar. Contratos con version entre
  piezas (pedido JSON, respuesta de app web). Calendario en una sola funcion (`sem_actual` mete
  29-31 en semana 4). Asignacion por sucursal mejor en formato largo (sucursal, proveedor, semanas)
  que una columna por sucursal.


**OK de Tati (2026-10-31):** "si vos consideras que no se va a romper nada y que cada paso mejora
la experiencia actual y certifica que las cosas van a andar mejor, adelante". Condicion dura: nada
de lo que anda se rompe; cada paso probado sobre copia y mostrado andando. Tati quedo mareada con
el detalle: reportarle en 3-4 lineas en criollo.

**META MEDIBLE (Tati, 2026-11-03): desde que se pone a generar el pedido hasta tener el carrito
cargado, unos pocos minutos. Con eso alcanza.** No hace falta que mida a mano: el criterio de
aceptacion de la etapa 1 es cronometrar ese recorrido completo en un pedido real.
**Regla de pruebas con carritos reales:** nunca tocar un carrito que Tati tenga pendiente de
comprar (2026-11-03: el de CV Natural). Probar con otra distribuidora y preguntar antes cual.

**Objetivo de Tati (2026-11-03): trabajar poco y ganar lo mismo.** Linea de base: 10 horas o MAS por
semana en pedidos y boletas (el 14/09 fueron 10 h para 4 pedidos). Cargando a mano: ~40 min por
proveedor en promedio (30 min a 1 h) => ~15 proveedores/semana o mas. Meta: Tati solo revisa el
carrito armado, ~5 min por proveedor. Cada etapa se mide en horas
ahorradas. Orden reajustado ese dia: primero lo que ahorra horas y plata (carritos con un click,
sugerida segun ventas, mercaderia parada); la pantalla crece de a poco. Tiene que poder evolucionar:
piezas separadas que se hablan, y el chat con Claude agrega lo que se pida.

**Pendiente de respuesta de Tati (no bloquea la etapa 0a):** D2 (desktop) y D6 (desde que PC hace
los pedidos). Ver seccion 9.

**Hecho al cierre del 2026-10-31:**
- [x] Backup fechado de equivalencias + journal en `_backup_2026-10-31/` (ignorado por git, a proposito).
- [x] Mapa de quien escribe `datos/equivalencias_proveedores.json` (sin tocar codigo todavia):
  - `app_local/matcher_store.py`: `save_equivalences_db` (l.539) desde 5 funciones (l.711, 779,
    853, 937, 1254). `load_equivalences_db` (l.521) devuelve base VACIA si el JSON esta roto.
    `write_json_atomic` (l.443) cae a escritura NO atomica si falla el rename.
  - `app_local/server.py`: copia propia de `load_equivalences_db` (l.2895, mismo problema) y 3
    escrituras directas sin backup ni journal: l.2404 (batch), l.2868, l.2967. Handler
    `upsert_equivalence` (l.3439) sin `EQUIVALENCES_LOCK`.
  - `piloto-pedido/aprender-proveedor.py`: escribe via `matcher_store.upsert_equivalence_record`
    desde OTRO proceso (l.37, 52).
  - `scripts/consolidar_equivalencias_proveedor.py`: su propio uso de ejemplo (l.12) apunta
    `--output` al archivo VIVO y escribe sin backup (l.119). Hay que frenarlo.
  - Solo leen (no tocar): `piloto-pedido/auditar-cajas.py`, `candidatos-proveedor.py`,
    `medir-envases.py`, `preparar_paquete_revision_ia.bat`, `preparar_texto_revision_ia.ps1`.
  - Al 2026-10-31 no habia cambios sin commitear en server.py / matcher_store.py / aprender-proveedor.py.

**Proximo paso exacto (etapa 0a, equivalencias):**
1. Correr los tests de `tests/` y anotar cuales ya fallaban (linea de base).
2. Contar registros totales vs claves unicas (`equivalence_record_key`) en el archivo vivo. Si hay
   duplicados, el freno "no bajar la cantidad" tiene que comparar contra la cantidad SIN duplicados
   (las escrituras del server ya los colapsan via dict). Deduplicar solo con conocimiento de Tati.
3. Ubicar los borrados legitimos (deshacer, y lo que corre cerca de matcher_store l.1190-1254):
   esos pasan `allow_shrink=True`.
4. En `matcher_store.py`:
   - `EquivalencesCorruptError`: `load` levanta error si el archivo existe y no se puede leer o no
     es un dict. Archivo inexistente = base vacia (como hoy).
   - `equivalences_lock(root)`: RLock de hilos + contador; el candado de archivo (`msvcrt.locking`
     sobre `datos/equivalencias_proveedores.lock`) se toma solo al pasar de 0 a 1. Cubre
     leer -> modificar -> guardar, no solo guardar.
   - `save_equivalences_db(root, payload, allow_shrink=False)`: dentro del candado; relee la
     cantidad en disco; niega si baja sin `allow_shrink`; si falla el backup NO escribe; rename
     atomico con reintentos mas largos y error claro (sin caer a escritura no atomica).
   - Envolver las 5 funciones escritoras en el candado.
5. En `server.py`: su `load_equivalences_db` delega al store; las 3 escrituras pasan por
   `save_equivalences_db` + candado de archivo + una linea de journal por registro escrito.
6. `aprender-proveedor.py`: ver si guarda una vez por registro. Si si, cargar una vez, aplicar
   todo y guardar una vez (si no, cada guardado hace un backup de 6,7 MB y una corrida barre los
   120 backups rotativos).
7. `consolidar_equivalencias_proveedor.py`: negarse si `--output` es el archivo vivo.
8. Pruebas: JSON truncado -> niega y avisa; escritura que baja registros -> niega; 2 procesos x 50
   escrituras = 100 registros y 100 lineas de journal; humo sobre COPIA del archivo real (leer y
   guardar sin cambios = misma cantidad); suite completa vs linea de base.
9. NO matar un backend corriendo en 8765 (puede haber pedido o boleta en curso): el codigo nuevo
   entra la proxima vez que se prenda.
10. Commit solo de archivos propios. Nada de `datos/` ni de los cambios de boletas sin commitear.

**Movido de 0a a la etapa 1** (van juntos con el chat, que es lo que protegen): hook de frenos y
segundo puerto local. El hook NO se escribe solo en `.claude/settings*`: se deja el script + un
texto para que lo pegue una persona (como se hizo con PERMISOS).

Version: borrador 2, 2026-10-31. Claude (Opus 5.5) + 2 revisiones de Fable (la 2da corrigio puerto, frenos, sesion unica, etapa 0 partida).
Estado: ESPERA OK de Tati. No se toco codigo.

---

## 1. Que es

Una sola pantalla en la PC de siempre, que acompania el ciclo entero:

```
elegir sucursal -> ver las 4 semanas y sus proveedores -> revisar el pedido de cada uno
-> mandar a armar carritos -> Tati compra -> llega la boleta -> se carga a Dux
-> las ventas alimentan el proximo pedido
```

Con un **chat fijo a la derecha**. Del otro lado esta Claude Code (Opus 5.5): ve lo que Tati
escribe y lo que la pantalla tiene abierto, aprende y anota, y tiene manos en todo el proyecto.
La pantalla es la cara de Claude, no lo reemplaza.

Reglas que no se negocian:
1. Nada de lo que anda se rompe: desktop v4.17, piloto, `HACER PEDIDO.bat`, boletas, extension
   (hasta el destete).
2. Los numeros (stock, consumo, cobertura, cantidades) los calcula codigo con tests. Claude explica.
3. Nunca se aprieta comprar. "Comprado" lo marca Tati con un click.
4. Nada se carga a Dux sin el boton de Tati.
5. La pantalla tiene que andar aunque Claude este caido (numeros, estados y boletas).

## 2. Donde vive

- **Pantalla + puente del chat: modulos nuevos `v2_*.py` del backend del asistente, pero en un
  SEGUNDO PUERTO solo local (127.0.0.1) que `tailscale serve` NO publica.** El 8765 queda como esta
  (boletas por Tailscale siguen igual). Motivo: lo que entra por Tailscale llega como loopback y el
  server no lo distingue; si el chat viviera en 8765 quedaria publicado en la red. El proceso corre
  en la PC del Chrome con las sesiones de los proveedores, es dueno de las equivalencias y tiene boletas.
- **El calculo del pedido lo hace `app web`** (ya da identico a la desktop), corriendo local, solo
  lectura. El 8765 le pide el resultado por HTTP. Sin imports cruzados.
- Estilo visual: el "app operativa" ya aprobado (denso, claro, sin prosa).
- Por Tailscale: solo lo que ya sale hoy (8765, boletas). El chat NO sale por la red: seria una
  terminal remota de la PC. Ponerle clave a boletas es decision de Tati (cambia un flujo que anda).

## 3. La pantalla

1. **Inicio**: El Trebol / San Jorge. Por cada una: semana actual, pedidos pendientes, boletas
   pendientes.
2. **Sucursal**: grilla de 4 semanas. Un renglon por proveedor con su estado:
   `calculado -> mandado a armar -> carrito armado -> comprado (click de Tati) -> recibido (boleta)`.
   La asignacion proveedor/semana se edita con tildes en una grilla (no arrastrar).
3. **Pedido de un proveedor**: tabla con stock de Dux y **hora en que se leyo**, consumo por dia,
   para cuantos dias alcanza, cantidad del generador, cantidad sugerida y motivo. Tildes, +/-,
   aprobar, "armar carrito". En la semana: armar uno, varios o todos.
4. **Boletas**: la que existe, sin rehacer.
5. **Equivalencias**: el editor del dashboard viejo (filtrar, corregir, confirmar, deshacer,
   ver alternativas), sin jerga.
6. **Ventas** (al final): ranking de rotacion, cobertura, mercaderia parada.
7. **Chat** a la derecha, siempre.

## 4. El chat con Claude (como se construye)

- El backend arranca la CLI de Claude Code sin terminal, UNA sola sesion (Tati es una sola; dos
  sesiones pisarian lecciones/criterios a la vez), parada en `piloto-pedido` (misma memoria y login).
  La sucursal va en el bloque de contexto. El prompt de v2 pisa el arranque del CLAUDE.md del piloto
  (que lista Excels) y no usa `BV_SUCURSAL`:
  `claude -p --input-format stream-json --output-format stream-json --include-partial-messages --model claude-opus-5-5 --session-id <id>`
  (y `--resume <id>` si se cae). Flags exactos a confirmar en la etapa 1.
- Cada mensaje de Tati va con un bloque que arma el **servidor** con lo que hay en pantalla
  (sucursal, semana, proveedor, tildes, cantidades). Por eso cada tilde/cantidad se guarda en el
  server al momento; el estado de la pantalla vive en el server, no en el navegador.
- Claude cambia la pantalla llamando a endpoints del backend, no editando archivos a mano.
- Lo que Claude aprende queda en archivos que se pueden leer y borrar (criterios.json,
  lecciones.md, reglas v2). La conversacion se puede perder; el aprendizaje no.
- **Frenos fuertes (hook), NO absolutos**: comprar/checkout/pago, cualquier POST a Dux,
  `/api/boletas/cargar`, escribir a mano en `datos/*.json`, y LEER `.env` (ahi esta el token de
  Dux). El hook revisa el comando y tambien el contenido de lo que se escribe con Write/Edit. Limite
  honesto: un script podria manejar el Chrome logueado; el freno reduce el riesgo, no lo elimina.
  La doctrina del piloto ("nunca comprar") sigue siendo la primera barrera.

## 5. Datos

- **Sheet**: v2 NUNCA escribe las hojas `Stock` ni `Stock real...` (la desktop las reescribe
  enteras). Para la asignacion por sucursal:
  - columnas nuevas en `proveedores datos`: `semana El Trebol`, `semana San Jorge`
    (celda vacia = vale `semana`; "0" = esta sucursal no le compra. Se mira la celda cruda antes de
    parsear: hoy `parse_semanas` trata igual "" y "0"). La desktop nunca escribe esa hoja.
  - hoja nueva `excepciones sucursal`: CODIGO, sucursal, proveedor, proveedor 2.
  - Escritura celda por celda: releer antes, backup fechado, anotar quien/cuando/viejo/nuevo.
- **Equivalencias** (el activo del negocio): candado entre procesos, si la lectura falla NO se
  escribe, se niega toda escritura que baje la cantidad de registros sin borrado explicito, backup +
  journal en TODA escritura. Esto toca `aprender-proveedor.py` (escribe desde su propio proceso; con
  el se aprendieron 6 proveedores): toma el mismo candado y se prueba que siga igual. Revisar que
  `scripts/consolidar_equivalencias_proveedor.py` no pueda apuntar al archivo vivo.
- **Lo que Tati no edita a mano** (historial de pedidos, estados, decisiones, ventas, fotos de
  stock): SQLite local con backup diario.

## 6. Numeros verificables

- Se calcula en la unidad de Dux (fraccionados = x100 g) y se convierte UNA vez al final.
- Consumo por dia: ventas de los ultimos 90 dias, sin contar los dias sin stock (cuando haya
  fotos diarias acumuladas). Tendencia: ultimos 30 dias vs 90.
- Sugerida = consumo x (dias REALES de calendario hasta el proximo pedido de ese proveedor en esa
  sucursal + demora + colchon) - stock. En unidades de Dux. El tamanio del envase se resuelve en un
  solo lugar (preparar-pedido), nunca dos veces.
- Antes de confiar: comprobar que las facturas de Dux cubren todas las ventas (stock inicial +
  compras - ventas = stock final, en una semana de muestra) y probar la formula hacia atras 90
  dias contra los quiebres reales.
- Dux ya tiene `ctd_ideal`/`ctd_minima` por deposito: se nombra para no tener dos "stock ideal"
  sin saberlo; no se usa por ahora.

## 7. Carritos

- Motor: el del piloto (reconciliar.js, resolver-id, preparar-pedido, cargadores). La extension se
  archiva en el destete.
- El pedido viaja como JSON guardado por pedido (no la sesion unica de hoy, que solo sabe de uno).
- Las cargas corren como **trabajos del backend** (id, log, estado), no dentro de Claude. Si
  Claude se cae, la carga sigue o se puede retomar.
- **Candado por CUENTA del proveedor**. Babka, QTV, Zucchi, Bensor (y otras marcadas
  `cuenta_compartida`) tienen una cuenta para las dos sucursales: el boton "armar todos" las hace de
  a una y espera que Tati compre antes de armar la de la otra sucursal.
- Retomar: en Odoo se re-corre reconciliar (seguro). En Woo/Almacen se lee el carrito, se compara y
  se carga solo lo que falta. Nunca se relanza a ciegas.

## 8. Etapas

Cada una se usa sola. Nada de lo que anda se apaga.

| # | Que | Termina cuando |
|---|---|---|
| 0a | **Seguridad** (backup fechado y pruebas sobre COPIA primero): equivalencias blindadas (incl. `aprender-proveedor.py` y `consolidar_equivalencias_proveedor.py`). Enmendar docs viejos que guian sesiones: ROADMAP 1.2 (modelo chico) y 1.5 (extension no removible), reglas de app web ("no escribe la Sheet", "no mezclar"). | JSON truncado -> la escritura se niega y avisa; escritura que baja registros se niega; 2 procesos x 50 escrituras = 100 registros y 100 lineas de journal; humo sobre copia real sin cambio de cantidad |
| 0b | **Datos** (arranca YA, en paralelo: el historial necesita dias acumulados): foto diaria de stock de Dux a SQLite (Programador de tareas de Windows, o recuperar dias faltantes al arrancar; ~140 llamadas, ~30 s). Medir facturas de Dux: volumen, comprobantes, unidad de fraccionados, cierre de stock de una semana. | N dias seguidos con foto y huecos anotados; umbral del cierre de stock escrito ANTES de medir |
| 1 | **(se parte en 1a sin pantalla y 1b pantalla+chat, ver 3ra revision de Fable arriba)** **Armar los carritos de la semana con un click**: pantalla minima (sucursal -> semana -> proveedores con su estado) + chat + mandar a armar uno, varios o todos. Une las viejas etapas 1 y 2: lanzador nuevo (`HACER PEDIDO.bat` intacto), segundo puerto local, hook de frenos + prohibido leer `.env` (lo pega una persona), JSON por pedido (entrada nueva en `preparar-pedido.py` y `armar.js`, sin romper el camino Excel), trabajos, estados, candado por cuenta. **Requiere cerrar antes P-006** (lector del carrito Woo). Cantidades = las del generador, rotuladas "stock de la planilla". | todos los criterios de las viejas etapas 1 y 2: diff 0 contra el Excel de la desktop; anda con Claude apagado; un cambio de tilde aparece en el contexto del mensaje siguiente; reiniciar el backend retoma la sesion; el puerto del chat no responde desde Tailscale; segunda pasada de reconciliar = 0 diferencias; carga cortada en Odoo y Woo se retoma sin duplicar; 2do pedido de cuenta compartida queda en espera; el camino Excel viejo sigue andando; **horas de una semana real de pedidos medidas contra la linea de base** |
| 2 | **(sugerida solo para comparar hasta tener historial; la mercaderia parada sale ya)** **Sugerida segun ventas** (adelantada: es lo que evita revisar a mano y ahorra plata) con stock vivo de Dux + **lista de mercaderia parada** (plata inmovilizada): consumo, cobertura, explicacion de Claude, aceptar/rechazar, "solo esta vez" o "regla" (visible y borrable). | backtest 90 dias contra quiebres reales con umbral escrito antes; borrar una regla cambia el calculo siguiente |
| 3 | **Asignacion por sucursal** editable (columnas + excepciones). | columnas/excepciones vacias = diff 0 contra desktop; una excepcion cambia una sola sucursal y un "0" excluye; cada cambio deja renglon de auditoria; las columnas nuevas sobreviven a una sync de la desktop |
| 4 | **Boletas vinculadas al pedido**: que falto, que cambio de precio. | cruce por proveedor + sucursal + ventana de fechas probado con una boleta real |
| 5 | **Ventas completo**: rotacion, cobertura, diferencias entre sucursales. Estrategias: Claude contesta en el chat marcando evidencia / practica / hipotesis. | panel con datos reales |
| 6 | **Destete del asistente 1**: se apagan el dashboard viejo y la extension (se archivan, no se borran). | v2 cubre todo lo que hacian |

## 9. Lo que tiene que decidir Tati

- **D2 - La desktop.** Cuando haya excepciones por sucursal, la desktop no las va a ver y va a dar
  un pedido distinto. Opciones: (a) la v2 pasa a generar el pedido y la desktop queda de respaldo
  tal como esta; (b) se le ensenia a la desktop tambien (son 4 lugares en su codigo + la web).
  Recomendacion: (a).
- **D6 - Donde se sienta para hacer pedidos.** Los carritos viven en el Chrome de la PC del
  asistente. Si los pedidos se hacen siempre ahi, todo es simple. Si quiere hacerlos desde otra
  PC, hay que pensar como revisar y comprar esos carritos.
- Ya decidido: semanas + proveedor por sucursal (D1), el ERP queda afuera (D3), cerebro Opus 5.5
  (D4), la extension se archiva en el destete (D5).
