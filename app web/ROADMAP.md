# ROADMAP - App Web Generadora de Pedidos Buena Vida

## DECISION 2026-12-05 (Francisco) - LEER ANTES QUE TODO LO DE ABAJO

- La app web es la BASE del asistente: Tati genera pedidos desde cualquier compu. Ya NO es un
  proyecto aparte del asistente: leer la VISION al principio de `../ASISTENTE V2/PLAN.md`.
- Meta de HOY: dejarla lista. "Lista" = (1) la cuenta base da IDENTICA a la local, probada con un
  comparador automatico (todas las sucursales y semanas, urgentes, control, cientos de casos
  armados sobre una COPIA de la planilla; no semanas de uso a mano); (2) el boton de stock de Dux
  da igual que el de la local, probado contra una copia de la planilla; (3) subida OCULTA en
  buenavidaonline.com, solo para admin (la tienda ya tiene login de admin, ver `../../pedidos online/`).
  Publicar en internet necesita el OK explicito de Francisco en el momento.
  (4) Se usa COMODA DESDE EL CELULAR (requisito de Francisco, 2026-12-05): elegir sucursal y
  semana, revisar, tildar, cambiar cantidades y generar, todo con el dedo; el pedido se baja o
  se comparte (ej. a WhatsApp) desde el telefono. Probarlo en tamaño de pantalla de celular.
- La regla de abajo "no mezclar con el asistente de carga" queda reemplazada por esto.
- Datos: la Google Sheet sigue siendo la fuente de verdad (la local la lee y la escribe). NO se
  crea Supabase para esto (charlado 2026-12-05). Supabase recien si la web necesita guardar datos
  propios (historial, aprendizaje del asistente).
- QUIEN DECIDE (Francisco, 2026-12-05): Francisco hizo la app y decide sobre ella. Los OK, los
  arreglos de la local y los cambios en la planilla se le piden a EL, no a Tati. Tati es la que la
  usa; no hace falta pedirle permiso ni avisarle de cada arreglo. Donde abajo diga "OK/permiso de
  Tati", vale Francisco.

## PENDIENTES (seguir 2026-12-06, en este orden)

1. HECHO 2026-12-06: pestaña "Pedido a un proveedor" (port de `cargar_pedido_por_proveedor`).
   Comparador (598 corridas, 278 de este pedido): todos los proveedores x 2 sucursales + casos armados, 0
   diferencias (las unicas diferencias que aparecen son las de codigos repetidos, deuda 7).
2. HECHO 2026-12-06 (celular, probado a 390px): controles a lo ancho, +/- grandes, barra de abajo
   compacta, tablas de control y productos sin datos en bloques. Diseño pulido tambien en compu.
   Falta: boton "Compartir" (a WhatsApp) en el celular: el navegador solo lo permite con https,
   asi que va despues de la subida (punto 4). Hoy en el celular el zip se baja.
   HECHO 2026-12-06: "Productos sin datos" ya lee la planilla real por sucursal (solo ver; se
   completan en la planilla o la app de la compu). Escondida la pestaña "Base historica".
3. HECHO 2026-12-06: boton de stock de Dux de la web = el de la local. `scripts/comparador/
   congelar_dux.py` baja Dux una vez (solo lectura) y `comparar_sync.py` corre el codigo real de
   las dos apps contra esa bajada y la copia de la planilla, con un libro falso que anota lo que
   cada una escribiria celda por celda. 203 casos (real, sin cambios, nuevos/borrados, codigos con
   espacios, deshabilitados, costos y stocks raros, Dux que corta o no da el total): 0 diferencias.
   El mutante (stock de la web corrido 0.5) da diferencias: el comparador ve los errores. Unica
   diferencia a favor de la web: hace backup de las dos hojas antes de escribir; la local no.
   Dato raro visto en Dux: "PAICO X100GR" tiene codigo ",1".
4. HECHO 2026-12-06 (OK de Francisco): publicada en https://erp.buenavidaonline.com.
   INGRESO (pedido de Francisco): pantalla de la app (`app/core/auth.py`, AUTH_ENABLED solo en el
   servidor). Entran: los administradores de la tienda con su mail y clave de buenavidaonline.com
   (se valida contra medusa:9000/auth/customer/emailpass; lista AUTH_ADMIN_EMAILS copiada de
   ADMIN_CUSTOMER_EMAILS del storefront + bv_site_admin_memberships: si se suma un admin a la
   tienda hay que sumarlo en pedidos.env) y el usuario compartido `buenavida` (clave elegida por
   Francisco el 2026-12-06; no va a git ni al tablero, esta en pedidos.env). 10 fallas por IP -> 15 min bloqueado. El piloto entra con header X-BV-Token
   (BV_APPWEB_TOKEN en el .env local de app web, no va a git). Ya no hay basic_auth en Caddy. Donweb (pedidos.) no se hizo: necesita entrar a la cuenta de Francisco. Si el ERP
   necesita erp., se crea el registro A `pedidos` -> 165.22.11.66 en Donweb y se mueve.
   Servidor: contenedor `buenavida-pedidos` (servicio `pedidos` en /opt/stack/docker-compose.yml,
   solo red interna, mem_limit 350m, ~110MB), codigo en /opt/apps/pedidos/src, variables en
   /opt/apps/pedidos/pedidos.env (SYNC_ENABLED=false, sin DUX_TOKEN), llave de Google en
   /opt/apps/pedidos/secrets/google.json. Backups previos: *.bak-pedidos-20261206-1006 del compose
   y del Caddyfile. Verificado: tienda y admin 200, sin clave 401, con clave lee la planilla real,
   boton de Dux apagado, puerto 8000 cerrado desde afuera.
   STOCK (Francisco 2026-12-06: "que se sincronice solo, pero el boton tambien tiene que andar"):
   en el servidor SYNC_ENABLED=true con DUX_TOKEN. Corre solo a las 5:00 (crontab de deploy ->
   /opt/apps/pedidos/actualizar-stock.sh, log en /opt/data/pedidos/cron.log). La ultima vez que
   salio bien queda en /opt/data/pedidos/ultima_sync.json (DATA_DIR, volumen); backups de la
   planilla en /opt/data/pedidos/backups_sheet (quedan 30). El pedido muestra arriba de cuando es
   el stock y, si tiene mas de 12 horas, pide actualizarlo con un boton ahi mismo. Las
   actualizaciones hechas desde la app de la compu NO se registran ahi (la web no se entera).
   Primera corrida en el servidor 2026-12-06 17:10: OK, 3340 productos, ~4 min, 127MB.
   Arreglos del ingeniero hechos 2026-12-06 (comparador 438 casos, 0 diferencias): H3 cambiar
   sucursal/semana recarga la lista y Generar usa lo cargado; H4 la semana arranca en la de hoy;
   H6 aviso "su codigo no esta en Dux" (168 en San Jorge); textos del aviso en criollo.
   H2 hecho 2026-12-06 (OK de Francisco): Lennys, Almadre y Shiva crackers, Risky Dit y Madovic
   galletas, Kony stevia dicen "x100g" pero son paquetes -> PAQUETES_X100G en es_frac (web
   order_math.py y compu v4_17): se piden por unidad. Producto nuevo envasado "x100g": sumarlo ahi
   en las dos. Mijo pelado y bife de soja si son sueltos: subirles el ideal en la planilla.
   Evaluacion del ingeniero: ../../../ingeniero/evaluaciones/app-web-pedidos-2026-12-06.md
   ACTUALIZAR: `git archive HEAD . > pedidos.tar` desde app web/, scp a /opt/apps/pedidos, vaciar
   src y descomprimir, `cd /opt/stack && docker compose build pedidos && docker compose up -d
   --no-deps pedidos` (nunca `up -d` solo: recrea la tienda).
   Pantalla del asistente: para usar la del servidor, BV_APPWEB=https://erp.buenavidaonline.com y
   falta que `http()` de servidor.py mande usuario y clave (hoy usa la local en 8000).
   Lluvia de ideas generadora + piloto: https://claude.ai/artifact/PUybjvisCBaetNWHnGd5CF
   Lista antes de subir (Francisco 2026-12-06: "subir algo que sabemos que esta al 95%"): HECHA
   (productos sin datos reales, pestaña vacia escondida, interruptor SYNC_ENABLED).
   Plan (leer `../../pedidos online/docs/DEPLOY_VPS_HANDOFF.md`): VPS DigitalOcean 2GB, docker
   compose en /opt/stack + Caddy en /opt/caddy/Caddyfile. Contenedor nuevo con esta app
   (python + uvicorn, ~150MB), SYNC_ENABLED=false, sin DUX_TOKEN en el servidor, llave de Google
   copiada al servidor (no a git), usuario y clave en Caddy (basicauth). Backup del compose y del
   Caddyfile antes de tocar. Direccion: erp.buenavidaonline.com ya apunta al servidor y tiene
   https (hoy muestra un cartel); pedidos.buenavidaonline.com no existe (hay que crearla en
   Donweb). Despues de subir: probar en el celular real y sumar "Compartir" a WhatsApp.
5. Despues: los huecos 1-7 de abajo (sync sola de madrugada con salud, alarma de codigos
   repetidos, proveedor de Dux en productos nuevos, distribuidores nuevos, sugerencias del
   asistente, el mas barato).
6. HECHO 2026-12-06: test viejo del dashboard actualizado (3 tests pasan).
7. Deuda: la local mezcla productos con el mismo codigo (`tasks/tech-debt.md`).
8. DISENO CON LA MARCA BUENA VIDA (Francisco, 2026-12-06; despues de que la app funcione, no
   antes). La app tiene que seguir la linea de Buena Vida: logo, colores y la letra que usa la
   tienda (buenavidaonline.com, codigo en `../../pedidos online/buena-vida-online-storefront`).
   Por que: si Buena Vida va a franquicia, el software se vende dentro del paquete, asi que tiene
   que verse como producto de la marca. Hoy usa un verde generico y la letra Figtree (2026-12-06).

## HUECOS A TAPAR EN LA WEB (Francisco, 2026-12-05) - despues del comparador

Hoy la planilla solo se actualiza cuando Tati aprieta "Sincronizar con Dux" en la local; nada
avisa si el stock esta viejo. Todo esto va en la app web:
1. Sync Dux sola todas las madrugadas (como la tienda: `dux-sync-nightly.ts`, 3:00) + boton manual.
2. SALUD DEL SYNC, no solo "sincronizado a las 3": hubo una epoca en que no traia todos los
   productos. Mostrar y verificar: productos que informa Dux vs bajados vs escritos en la planilla,
   comparacion con el sync anterior (caida grande = alarma), relectura de una muestra contra Dux
   despues de escribir. Si algo no cierra: ROJO y no se usa ese stock en silencio. "Ok" solo si
   todos los chequeos dan.
   Sumar: CODIGOS REPETIDOS en la hoja Stock = alarma (la local mezcla esos productos, ver
   tasks/tech-debt.md).
3. Antes de generar: mostrar de cuando es el stock; si el sync fallo o esta viejo, cartel grande
   + "sincronizar ahora".
4. Producto nuevo de Dux: proveedor precargado del de Dux (la local lo baja y lo tira).
5. Distribuidor nuevo: se detecta solo y aparece en la pantalla ("nuevo: X, en que semanas se le
   pide?"). Sus productos se muestran aparte; Tati decide si los pide.
6. Lo que falte cargar (semanas, stock ideal): el asistente (Claude) lo repasa con los movimientos
   reales del producto en las dos sucursales (ventas Dux) y SUGIERE; Tati acepta, cambia o
   rechaza en la app. Nada se guarda sin su OK (ciclo de la VISION).
- Ojo: 1, 4, 5 y 6 escriben la planilla. el 2026-07-22 se decidio que el sync quedaba en la
  local: lo cambia Francisco cuando quiera. Backup antes de cada escritura. Corre de noche solo con la web subida
  a un servidor (o esta compu prendida).
7. Productos con 2 o mas proveedores posibles: la app ya deja elegir a quien se le pide. Sumar
   que el asistente mire las webs de las distribuidoras y sugiera la mas barata (es C-017 del
   ASISTENTE V2, `../ASISTENTE V2/PLAN.md`; Zucchi/Bensor esconden el precio sin sesion).

Fuente de verdad viva de la version WEB de la app de pedidos. La version de
escritorio (Tkinter, `../app local/app_buena_vida_v4_17.py`) tiene su propio
ROADMAP y sigue siendo la que se usa hoy. No mezclar con el ERP ni con el
asistente de carga: esos son otros proyectos.

Meta del proyecto: que la web haga el mismo pedido que la desktop pero se pueda usar
desde cualquier lado (no atada a una sola PC). Va a un VPS y se accede desde donde sea.
IMPORTANTE: la desktop NO se apaga. Tati la sigue usando siempre. Si algun dia decide
usar la web en su lugar, es 100% decision suya y cuando quiera. Nada de apagados
programados.

## OBJETIVO: la web es un CLON de la desktop. Gemelas identicas.

No esta terminado hasta que la web haga TODO lo que hace la desktop hoy, con el
MISMO resultado. La desktop es la referencia. Recien cuando sean gemelas se sube al
VPS. Parity funcional (mismas capacidades, mismos resultados); la UI puede ser web,
no hace falta clonar el aspecto Tkinter.

## RESTRICCION: la desktop se sigue usando; casi no se toca

Tati usa la desktop v4.17 todo el tiempo. Regla:
- Por defecto, si la web difiere de la desktop, se cambia la WEB para igualar. La
  desktop es la fuente de verdad (ej: bug round(,2) -> se arreglo en la web).
- EXCEPCION (Francisco decide): si aparece un BUG REAL (output equivocado, no "yo lo
  haria distinto"), se arregla en AMBOS lados. Antes de tocar `../app local/*.py`:
  1) backup fechado del archivo, 2) cambio igual en los dos, 3) contarselo a
  Francisco ("encontre X, lo arregle en los dos"). NUNCA tocar la local en silencio.
- NO replicar en la web los bugs conocidos de la desktop sin avisar. Si sale uno,
  preguntar "es bug, lo arreglo en ambos?".
- La web NO escribe la Sheet todavia: seria un segundo escritor sobre la planilla
  que la desktop esta usando. Las funciones que escriben (sync Dux, guardar
  correcciones, guardar sugerencias) van al final, con backup y confirmacion.
La web solo LEE la misma Sheet (lectura concurrente no la entorpece).

---

## Ritual de sesion (leer esto primero)

1. Al arrancar: leer este ROADMAP entero antes de tocar nada.
2. Cuando Tati diga "seguimos" / "dale" / "hola": leer este archivo y decir en que
   quedamos (seccion "Estado actual" + primer item no tachado de la etapa en curso).
3. Al cerrar sesion: tachar lo hecho ([x]), anotar lo nuevo, actualizar "Estado".
4. Tati NO programa. Hablarle en criollo, sin jerga sin traducir. El codigo y los
   commits van en ingles tecnico igual.
5. Nada se marca "listo" sin probarlo. Para pedidos: el criterio de "listo" es el
   DIFF del Excel contra la local (misma Sheet, misma semana, misma localidad).

---

## Decision de arquitectura (2026-07-20)

**Los datos se manejan igual que en la local: la Google Sheet es la fuente de
verdad. Supabase queda DESCARTADO del camino critico.**

Por que:
- La meta es sacar la app de una sola PC, no cambiar de base de datos. La Sheet ya
  vive en la nube. El unico pedazo atado a la maquina es la app que la maneja.
- Supabase obligaba a migrar la verdad de los datos (Sheets -> Postgres), validar
  esa migracion y mantener dos fuentes. Mas trabajo y mas riesgo, sin acercar la
  meta.
- Camino elegido (Opcion A): la web hace lo mismo que la local -> lee la Sheet,
  calcula faltantes, exporta Excel por proveedor. Cero migracion de datos.

Supabase puede volver como mejora futura (DB real, historial, multiusuario) mas
adelante, si alguna vez hace falta. No ahora.

---

## Rediseño UI a "app operativa" (2026-07-21)

Tati rechazo el look anterior (folleto: prosa de marketing, datos MOCK en el
dashboard, cuadrados con aire, sin navegacion clara, serif tipo pagina de ventas).
Pidio clonar el FUNCIONAMIENTO de la desktop (una sola pantalla por funcion) con
estilo "Toyota": denso, claro, practico, sin explicaciones.

Hecho:
- Shell nuevo (`base.html`): header verde con estado (Sheet/Dux) + fila de PESTANAS
  arriba (las 6 funciones de la desktop), sin sidebar. Fuente Segoe UI, paleta de la
  desktop (verde #2d6a4f, gris #e9edeb, naranja alerta).
- Pantalla operativa unica del pedido (`orders/index.html` + `static/js/orders.js`):
  franja de control (Localidad/Semana/Umbral segmentados + "Cargar productos") ->
  tarjetas por proveedor (colapsadas) -> barra de accion fija abajo (metricas en vivo
  + "Generar pedido (Excel)"). Igual mecanica que la desktop: elegir -> cargar ->
  tildar/ajustar -> generar, TODO en una pantalla. Carga por AJAX (`GET
  /api/orders/review` JSON), genera por `POST /orders/export`.
- Dashboard brochure + mocks ELIMINADO: `/` y `/dashboard` redirigen a `/orders`.
- Ruta vieja de 2 pasos (`/orders/review`) sacada; template quedo huerfano.
- Bug CSS: `display:flex/grid` pisaba el atributo `hidden` (modales y detalle de
  alertas siempre visibles). Fix: `[hidden]{display:none!important}`.
- CSS de compat para que control/sync/productos no queden sin estilo (tablas y
  paneles funcionales en la paleta nueva). Faltan pasar 1:1 al estilo nuevo.
- Verificado en navegador: cargar 284 productos SJ sem1, 17 tarjetas, metricas
  284/17/$1.716.066, generar habilitado, alertas colapsadas. Control rapido OK.

## Backlog / proxima sesion (anotado 2026-07-21)

### 0. Arranque de la proxima sesion
- [ ] SEGUIR con el rediseño a app operativa. Pasar fino Sync Dux y Productos sin
      datos al estilo nuevo (hoy funcionan con CSS de compat, falta pulido 1:1).
- [ ] PASADA DE BUGS: revisar toda la app buscando errores + oportunidades de mejora
      (el diff web vs desktop tiene que seguir dando IDENTICO; probar generar de
      verdad y abrir el zip; probar extraordinario en la pantalla nueva; celular).
- [ ] Limpiar huerfanos del rediseño: `orders/review.html`, `dashboard.html`,
      `dashboard_service` e import `build_dashboard_context` quedaron sin uso.

### 1. Captura de pendientes / encargues multi-canal (Telegram, Alexa, HomeAssistant)
Idea de Tati: cuando un empleado o ella notan que falta algo, o un cliente encarga
algo que no hay, mandar un mensaje al bot ("anota que tengo que comprar tal cosa") y
que caiga en una lista de pendientes que despues alimenta el pedido (sobre todo el
extraordinario).
- [ ] Bot de Telegram: recibe texto y notas de voz. Nota de voz -> texto (Whisper/IA).
- [ ] Endpoint webhook unico para que empujen Telegram / Alexa / Google / HomeAssistant.
- [ ] Lista de pendientes: `{ texto, quien, fecha, localidad?, estado }`. Estados:
      pendiente -> pedido -> recibido. Persistencia (JSON/DB con backup).
- [ ] Pestaña "Pendientes / encargues" en la app. Match difuso al catalogo por IA
      ("castañas" -> SKU real). Si no matchea, queda como "producto nuevo a evaluar".
- [ ] Volcar pendientes al pedido extraordinario con un clic.
- [ ] Confirmacion de vuelta por el mismo canal ("anotado: X, sumado a El Trebol").

### 2. Modulo IA copiloto de compras (el asistente que mira todo)
Que este mirando el Sheet (ideales, stock) + Dux via API (ventas, altas, stock,
costos) y le avise a Tati que pedir, que ajustar y que se esta olvidando.
- [ ] Altas nuevas en Dux sin ideal cargado -> sugerir ideal y proveedor.
- [ ] Sugerir stock ideal por historico (portar `_sugerir_stock_ideal_historico` de la
      desktop). Subir ideal si hay quiebres repetidos; bajar si hay sobre-stock.
- [ ] Productos que se dejaron de vender -> candidatos a bajar ideal / discontinuar.
- [ ] "Olvidos": proveedor que toca esta semana y no se le pidio; critico sin pedir.
- [ ] Cantidad mas fina que ideal-real: dias de cobertura / media movil de ventas.
- [ ] Resumen diario/semanal ("hoy conviene pedir a X e Y; ojo Z que se queda corto").
- [ ] Chat: "cuanto compre de X el mes pasado?", "que me falta del proveedor Y?".
- [ ] Deteccion de estacionalidad / picos.

### 3. Integraciones futuras (ecosistema)
- [ ] Vincular con el ASISTENTE DE CARGA a paginas de proveedores: el pedido generado
      se carga solo en la web del proveedor (ya existe ese proyecto en el ecosistema).
- [ ] Vincular con el ERP PROPIO (ERPNext) que se esta desarrollando: stock, compras,
      recepcion. Dux como fuente de ventas hasta el destete.

### 4. Pulido / afilado del pedido (mejoras que veo, para hacerle la vida mas facil)
- [x] Recordar ultima seleccion (localidad/semana/umbral) en el navegador (2026-07-22,
      localStorage por modo, verificado con recarga).
- [x] Buscador/filtro de productos dentro del pedido cargado (2026-07-22, filtra sin
      acentos, contador de coincidencias, verificado en navegador).
- [x] Editar cantidad tipeando (2026-07-22, input con coma decimal + botones +/- de
      siempre, verificado). Falta: colapsar/expandir y marcar/desmarcar TODO global.
- [ ] Mostrar por producto: ultima venta / dias de cobertura (contexto para decidir).
- [ ] Enviar el pedido directo por WhatsApp al proveedor (la Sheet ya dice metodo
      WSP/EXCEL y el telefono). Un clic -> mensaje armado.
- [ ] Historial de pedidos generados: consultar y re-descargar el zip.
- [ ] Borrador: guardar el estado del pedido a medio armar y retomar.
- [ ] Celular de verdad: cargar desde el deposito con el telefono (responsive / PWA
      instalable).
- [ ] Login real multiusuario (varios empleados, quien genero cada pedido).
- [ ] Desde "Productos sin datos": completar y volver al pedido sin recargar.

### 5. Calidad / infra
- [x] Cache de lectura del Sheet (2026-07-22): TTL 60s + reuso de cliente gspread en
      google_sheets.py. Carga 4.0s -> 0.1s en repeticiones, datos identicos. La sync
      invalida el cache antes del backup y despues de escribir.
- [ ] Test automatico de paridad web vs desktop (convertir el diff en test que corre
      solo).
- [ ] Deploy al VPS (uvicorn + reverse proxy + secretos). Ya en la seccion de abajo.
- [ ] Escrituras (sync Dux, guardar sugerencias) con backup fechado + confirmacion.

### 6. Ideas de productos similares del mercado / open source (para robar lo bueno)
- [ ] Min/max y punto de reorden por producto (replenishment clasico de inventario).
- [ ] Lead time por proveedor (cuanto tarda) para pedir con anticipacion.
- [ ] Clasificacion ABC de productos (los que mueven la plata primero).
- [ ] Sugerencia de bulto/pack optimo (comprar por bulto cerrado si conviene).
- [ ] Alertas de vencimientos (dietetica: productos con caducidad).
- [ ] Panel simple de KPIs: quiebres del mes, fill rate, plata comprada por proveedor.

---

## Estado actual (2026-07-20)

- La web es un andamiaje FastAPI + templates server-side, congelado desde marzo 2026.
- Se habia construido apuntando a Supabase y a la base v4.13. La local ya va en v4.17.
- Rutas que existen (parcial/mock): login, dashboard, setup, products (list/
  incomplete/edit), sync, orders, orders/review.
- `app/repositories/order_repository.py` ya tiene logica de faltantes (P1/P2 por
  semana) en camino mock y camino supabase. FALTA el camino "desde Sheets".
- NO existe export de Excel (el corazon de la app). `openpyxl` esta en requirements
  pero no hay una linea que lo use para el pedido.
- La app no esta corriendo (logs uvicorn en 0 bytes).

---

## Flujo de datos objetivo (igual que la local)

```
Dux API  -->  sync  -->  Google Sheet (Stock, Stock real y codigos de product)
Google Sheet  -->  web lee  -->  calcula faltantes  -->  Excel por proveedor (descarga)
```

Hojas que se usan:
- `Stock`: catalogo. Stock ideal por localidad, Proveedor 1/2, semanas.
- `Stock real y codigos de product`: stock real + costo (lo que trae Dux).

---

## Lista del clon (las 6 pestañas de la desktop)

Regla: cada funcion no se marca lista hasta que un diff contra la desktop (Sheet
real) de CERO diferencias. Depth-first: no arrancar la siguiente hasta cerrar la
anterior. Primero las de solo lectura, al final las que escriben la Sheet.

### 1. Generar pedidos (pedido semanal)
- [x] Calculo + Excel por proveedor. Diff web vs desktop: IDENTICO (San Jorge +
      El Trebol, semanas 1-4). `sheets_orders.py`, `order_export.py`.
- [x] Flujo interactivo (2026-07-21): tarjetas por proveedor colapsables, tilde por
      producto, cantidad +/- (0.5 kg frac / 1 u), toggle proveedor P1<->P2 (solo si
      ambos tocan), checkbox de proveedor entero, marcar/desmarcar todos, panel de
      alertas (datos incompletos), resumen en vivo (productos/proveedores/costo) +
      modal de confirmacion con top proveedores. Export desde la seleccion editada
      via POST /orders/export (no recalcula defaults). Verificado: POST con todos los
      items y cantidad default da el MISMO zip que el export por defecto (paridad
      intacta); destildar/editar se refleja. Archivos: `review.html`, `app.css`,
      `order_service.build_orders_zip_from_selection`, campos nuevos en
      `sheets_orders.build_order_review` (alt_supplier, both_available, metodo, step,
      unit_cost, stock_real_str, original_qty) + alertas portadas de `cargar_datos`.
      Pendiente menor: verificacion visual en navegador (server local en :8011).

### 2. Control rapido de stock (solo lectura)
- [x] Muestreo prioritario (Critico/Atencion/Control) por localidad y cantidad.
      `sheets_stock_control.py` + ruta `/control`. Diff vs desktop: IDENTICO
      (San Jorge + El Trebol x muestras 5/8/12).

### 3. Pedido extraordinario (solo lectura para calcular)
- [x] Urgencias fuera de semana. Port fiel de `cargar_pedido_extraordinario_v2`
      (con mask_completo). Diff vs desktop CERRADO 2026-07-21: IDENTICO en los 8
      combos (San Jorge + El Trebol x semanas 1-4), item por item por proveedor
      (CODIGO, producto, stock real, cantidad). Ambos lados leyendo la MISMA Sheet
      viva. Falta la UI interactiva (misma roca que el semanal).
      NOTA para la UI interactiva: `_cargar_extra_df` hoy NO trae `ProveedorExtra2`
      (la desktop lo usa para el toggle p1->p2 por producto, lineas 2371-2380).
      Cuando se arme la UI del extraordinario hay que agregarlo. Para el export por
      defecto (todo tildado, sin override) no hace falta: por eso el diff da igual.
- [ ] Pedido a proveedor puntual (nuevo v4.17). Port de `cargar_pedido_por_proveedor`.
- [ ] Recalibracion extra.

### 4. Base historica (lectura; el guardado escribe la Sheet)
- [ ] Top productos, top clientes, clientes a reactivar, cobros.
- [ ] Sugerir stock ideal historico (`_sugerir_stock_ideal_historico`).
- [ ] Completar proveedor faltante historico.
- [ ] (escribe Sheet) Guardar sugerencias de stock ideal / proveedores.

### 5. Sincronizar con Dux (ESCRIBE la Sheet) - va al final
- [x] Port de `_importar_dux` / `_sync_procesar` / `sincronizar_stock` (2026-07-22).
      La sync vieja escribia en Supabase (proyecto MUERTO, dominio no resuelve: ese
      era el error `getaddrinfo failed`). Reescrito `dux_sync_service.py`: Dux ->
      Sheet igual que la desktop. Log de progreso en vivo (poll `/api/sync/status`
      cada 2s), boton Cancelar (solo corta durante la descarga, antes de escribir),
      confirmacion en el navegador antes de arrancar, backup fechado automatico de
      las 2 hojas en `backups_sheet/` ANTES de escribir (si el backup falla, no se
      escribe). Pausa 6s entre paginas (paridad desktop; la vieja usaba 1.5s).
      Verificado: token Dux OK (3153 items), backup real OK, escritura round-trip
      probada en pestana descartable de la Sheet real (gspread 6.2.1, resize OK),
      encabezados de ambas hojas IDENTICOS a los de la desktop (dry-run con hoja
      Stock real, 3340 filas). Falta: primera corrida completa en vivo (la dispara
      Tati desde /sync; ~7 min por 64 paginas x 6s).

### 6. Productos sin datos (ESCRIBE la Sheet) - va al final
- [ ] Detectar y corregir stock ideal / proveedor. Port de `_cargar_sin_datos` /
      `_guardar_config`. Escribe la Sheet: mismas precauciones.

## Despues del clon: subir al VPS
- [ ] uvicorn + reverse proxy. Credenciales (DUX_TOKEN + service account Google)
      como secretos en el server.

---

## Diferido (polish, no core)
- Features de julio v4.17: tarjetas colapsables, checkbox de proveedor entero,
  pedido a proveedor puntual.
- Auth real (login.html hoy es cascara).
- Nota de control de productos incompletos en el export.
- Historial de pedidos consultable.

---

## Deuda / a limpiar del andamiaje viejo
- Camino Supabase en los repositorios: queda dormido (fallback a mock). Se saca o
  se aisla cuando entre el camino Sheets, sin apuro.
- Scripts Supabase-era (`apply_migrations.py`, `bootstrap_v5.py`, `run_dux_sync.py`
  que graba en Supabase): quedan como legacy, no son el camino actual.

---

## Notas de datos criticos
- La Sheet es dato critico. Etapa 1 es SOLO LECTURA a proposito: no toca nada.
- Cualquier escritura (Etapa 2) exige backup fechado previo.

---

## Hecho / log
- 2026-07-20: decision Opcion A (Sheet como fuente de verdad, Supabase descartado
  del camino critico). Diagnostico de paridad web vs local. Limpieza de docs
  brainstorm-era (BLUEPRINT Supabase-first, READMEs). Este ROADMAP como fuente de
  verdad.
- 2026-07-20: Etapa 1 COMPLETO para pedido semanal. Nuevo: order_math.py,
  sheets_orders.py, order_export.py, ruta /orders/export, boton en review, backend
  "sheets" en config/db. Verificado con datos reales: diff web vs desktop, 8 combos
  (San Jorge + El Trebol x semanas 1-4), IDENTICO por proveedor. Bug corregido:
  round(stock_real,2) corria el borde del .1f en fraccionados (la desktop usa float
  crudo).
- 2026-07-21: diff del extraordinario CERRADO. Script temporal comparo item por item
  (por proveedor) el output web vs desktop en los 8 combos, ambos leyendo la Sheet
  viva (desktop via _init_drive, no el xlsx local). 0 diferencias. Etapa 1 solo-lectura
  del extraordinario queda 100% verde. Detectado para tarea 1: falta ProveedorExtra2
  en _cargar_extra_df para el toggle de proveedor de la UI interactiva.
- 2026-07-22: Sync Dux -> Sheet portada de la desktop (ver seccion 5). Adios camino
  Supabase en la sync (el proyecto Supabase ya no existe). Nuevo: log en vivo +
  cancelar + confirmacion + backup automatico. `iniciar_app_web.bat` para levantar
  la app con doble click (sin --reload para no matar una sync en curso).
- 2026-07-22 (pt2): DECISION de Tati: la sync se sigue haciendo en la DESKTOP; la
  web lee la misma Sheet y no necesita escribir. El boton de sync web queda con su
  confirmacion, para el futuro VPS. Batch impacto/esfuerzo: cache Sheet (40x mas
  rapido, mata el 429), recordar seleccion, buscador en el pedido, cantidad
  tipeada. Todo verificado en navegador (Playwright) + export zip real integro.
- 2026-07-21: flujo interactivo del pedido semanal LISTO (gemela exacta de la desktop:
  las 5 funciones). ProveedorExtra2 agregado tambien al extraordinario (toggle). Nuevo
  camino de export POST desde la seleccion editada. .env local: DATA_BACKEND=sheets +
  GOOGLE_CREDENTIALS_PATH apuntando al service account de `app local`. Verificado con
  Sheet real (paridad POST-default == GET-default) y HTTP 200 en /orders/review.
- 2026-12-05: COMPARADOR AUTOMATICO (`scripts/comparador/`): baja una copia congelada de la
  planilla (solo lectura) y corre las dos apps sobre ella; la local por su pantalla real (Tk
  oculta). Compara Excel celda por celda, alertas, urgentes y control, con casos armados (bordes
  del umbral, comas, x100g, proveedores mal escritos, codigos repetidos) y cambios de Tati
  simulados. Mutante a proposito (web rota) -> da rojo: el comparador detecta errores.
  Encontro 2 errores REALES de la local (OK de Francisco, arreglados en las dos, backup en
  `../app local/_backup_20261205/`): (1) producto con 2 proveedores habilitados iba al proveedor
  del primer producto de la tarjeta (panes DESTACCADO de DARIDIET salian en el pedido de PEPINO);
  (2) proveedor escrito con otras mayusculas armaba otro Excel con el mismo nombre y en Windows
  uno pisaba al otro (urgentes CONSCIENCIA VEGANA perdia 100+ productos). Celda Stock!C2750
  corregida a "CONSCIENCIA VEGANA" (backup en backups_sheet/).
  Planilla real despues del arreglo: 0 diferencias (2 sucursales x 4 semanas, urgentes, control).
  Faltan en la web: NOTA DE CONTROL en el zip y pedido puntual por proveedor.
- 2026-12-05 (pt2): CODIGOS REPETIDOS en la hoja Stock (2, 4, 254, 365): eran filas viejas cuyo
  codigo perdio los ceros de adelante (Dux: 000000002, 0000004, 0254, 0365); las filas buenas ya
  existian. La vieja "NATURALMENTE TORTA FRUTOS ROJOS" (ideal SJ 2) se pedia mirando el stock del
  chocolate LIBRE (codigo 365). Con OK de Francisco: ideal SJ 2 pasado a la fila buena (0365),
  borradas las 3 filas viejas, codigo del peine SENTIDA corregido a 0254 (verificado en API Dux
  v2 /v2/stock). Backup: backups_sheet/Stock_20261205_204753_antes_codigos_repetidos.json.
  Planilla: 3746 -> 3743 filas, 0 codigos repetidos. Comparador con copia nueva: planilla real 0
  diferencias; 300 casos armados sin codigos repetidos: 0 diferencias. Con codigos repetidos
  inventados la local difiere (mezcla productos): deuda anotada, la web da bien.
