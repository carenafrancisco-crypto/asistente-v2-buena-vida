# 2026-12-12 - Pendientes: "Llevado por duenos" claro (rama feat/llevado-duenos)

Pedido Francisco 12/12. "Llevado por duenos" + "Productos que vencieron" (este con el mismo buscador y aprendizaje:
el sku del vencido sirve despues para calibrar el stock ideal). No carga nada en Dux todavia.
- [x] 1. Nombres y origen: "Se llevaron" -> "Llevado por duenos (consumo propio)". Cada bloque dice de donde viene:
      Faltantes/Compras/Pagos/Tareas = Alexa, Telegram o a mano; Llevado por duenos/Productos que vencieron = Telegram.
      Cada renglon con etiqueta chica "Alexa" / "Telegram" / "A mano".
- [x] 2. Duenos: tabla duenos (nombre, sucursal) editable en la pantalla. Arranca: Tati y Fran (San Jorge), Mela (El Trebol).
- [x] 3. Cada renglon: "Se lo llevo: [Tati v]" (lista de duenos de esa sucursal). Columna nueva llevo. Si lo anoto un
      dueno por Telegram, arranca con ese nombre; si lo anoto un empleado, queda para elegir.
- [x] 4. Producto no reconocido: buscador con lista (escribis 2-3 letras y aparecen los de la planilla). Al elegir guarda
      sku + nombre en el renglon (columnas sku, producto) y lo aprende (tabla aprendidos: lo que dijeron -> producto).
      La proxima vez el bot ya lo reconoce solo (el buscador devuelve primero lo aprendido).
- [x] 5. Tests (store, API) + probar en navegador compu y 390px. Commit + push por paso. Publicar: con OK de Francisco.
      HECHO 12/12: pytest 166 ok (app) + 41 (bot). Navegador compu y 390px sobre base de prueba: dueno sale solo
      (Francisco -> Fran), buscador encuentra en la planilla real, elegir guarda y el buscador del bot devuelve lo
      aprendido; sin desborde. Falta: publicar (OK de Francisco).

# 2026-12-11 - Frescos parte 1: pantalla Calibrar (rama feat/frescos-calibrar)

Diseno aprobado 09/12 (ASISTENTE V2/diseno-frescos.html). Esta parte SOLO guarda la ficha; no cambia ningun pedido.
- [x] 1. Base: tablas ficha_fresco (proveedor, dias_pide, hora_limite, dias_llega, dura_dias) + ficha_historial
      (quien, cuando, antes/despues). Carga inicial solo con lo que dijo Tati: Buvas pide lun+mie, llega mar+jue;
      Naturalmente se pide lun a sab. Lo que no se sabe queda vacio ("falta"). Tests de store.
- [x] 2. API /api/frescos: GET abierto (el piloto lee), POST/DELETE solo persona con sesion (token piloto -> 401). Tests.
- [x] 3. Pantalla /calibrar + pestana: dias como botones, hora, cuantos dias dura, Guardar, ultimo cambio,
      sumar otro proveedor de la lista, sacar. 390px.
- [x] 4. Verificar: pytest, navegador 390px. Comparador: no aplica (build_order_review no se toca).
      HECHO 11/12: pytest 144 ok; navegador 390px: guardar (hora, dura, dia), sumar Alvaro, sacar con confirmacion,
      historial ok, sin desborde. Copia real del servidor 11/12: carga una vez, pedidos y asistente se leen igual. jsdom: no corre en esta compu (falta la libreria) y no se toco orders.js. Falta: publicar.
Despues (parte 2, aparte): "Frescos de hoy". Ojo: codigos de Buvas sin foto de stock (281, 283, 1749, 282,1, 6.4),
ventas que esconden faltantes (stock 0 y pocas ventas), El Trebol con ideal 0. Parte 3: sacarlos del semanal (comparador).

# 2026-12-09 - Paso 3: el piloto de los lunes deja borradores en la app (rama feat/borradores-piloto)

Orden ya aprobado (PLAN.md "ORDEN 09/12"). El piloto propone; Tati decide y genera. Comparador intacto (no se toca build_order_review).
- [x] 1. Store: guardar_borrador() (reemplaza solo borradores previos; si hay generado/mandado abierto -> lo saltea y avisa).
      origen piloto, stock_fecha, motivo por item, columna nueva pedido_items.duda (via _COLUMNAS) + dudas generales.
- [x] 2. API: POST /api/pedidos/borradores (token del piloto, ruta exacta en PILOTO_ESCRIBE) y GET por sucursal.
      Tests: token sube borrador y sigue con 401 en generados/mandado/llego/descartar.
- [x] 3. /orders: si hay borrador de esa sucursal y semana (<= 7 dias) y Tati no tiene revision guardada, se aplica:
      cantidades del piloto, porque en cada fila, cartel "preparado por el asistente el dd/mm, stock del dd/mm" + dudas.
      Lo que el piloto no nombra queda como lo calcula la app. Test jsdom.
- [x] 4. Script del piloto subir_borrador.py (como proponer_planilla.py) + probado contra la app local.
- [x] 5. Verificado 09/12: pytest 131 ok, jsdom ok (2 tests), navegador 390px + generar real local (reemplaza = id del
      borrador), script con token: sube, re-sube reemplaza, SALTEADO si Tati ya genero, sin token 401. Comparador: no aplica
      (build_order_review y el export no se tocaron). Falta: publicar con backups.
      Limite: si Tati genera y nunca toca "Lo mande", ese proveedor queda salteado para el piloto hasta que lo descarte.

# 2026-12-07 - Planillas de Tahona y Vitalia en la app (rama feat/planillas-app)

Francisco dijo "si" a conectarlas. El Excel de siempre NO cambia: la planilla va como archivo EXTRA en el zip.
- [ ] 1. Tabla planilla_codigos en pedidos.sqlite (sku nuestro -> codigo del distribuidor, solo lo que confirma una persona).
- [ ] 2. Plantillas en DATA_DIR/planillas: Tahona se baja en la sync de las 5:00 y con un boton; Vitalia se sube.
- [ ] 3. Pantalla "Planillas": productos sin unir con hasta 3 sugerencias, elegir / "no esta" / buscar. Marca solo con sesion.
- [ ] 4. Export: suma "PLANILLA TAHONA - para mandar.xlsx" al zip; si falla, zip normal. Aviso de lo que no se cargo.
- [ ] 5. Verificar: comparadores 0 diferencias, tests, 390px, planilla real celda por celda. No publicar sin OK.

# Sesion 2026-07-22 - Confiabilidad (pendientes ROADMAP seccion 0 + 5)

Objetivo: que la web sea mas confiable que la desktop. Sync web queda como esta
(boton con confirmacion; uso normal = sync desde la desktop, la web lee la misma Sheet).

## Plan (reordenado por Tati: primero gran impacto / minima complejidad)

- [x] 1. Cache de lectura de la Sheet (anti-429). TTL 60s + reuso cliente gspread.
      Verificado: 1ra carga 4.0s, 2da 0.1s, items y totales IDENTICOS. El backup
      de la sync invalida el cache antes de leer (siempre fresco). La escritura
      tambien invalida.
- [x] 2. Recordar ultima seleccion (localidad/semana/umbral) en localStorage por
      modo. Verificado en navegador: recarga y quedan El Trebol / semana 3.
- [x] 3. Buscador dentro del pedido cargado. Filtra por nombre sin acentos,
      muestra "N coinciden", oculta proveedores sin matches, expande los que
      tienen. Verificado: "almendra" -> 5 en 3 proveedores; "harina" -> 9.
      Bug encontrado y arreglado: con filtro activo, "Desmarcar todos" y el
      checkbox del proveedor tocaban tambien las filas OCULTAS (sacaban del
      pedido productos que no veias). Ahora solo tocan lo visible. Verificado:
      190 filas, filtro deja 2, desmarcar saca solo esas 2 (190 -> 188); sin
      filtro sigue tocando las 190.
- [x] 4. Editar cantidad tipeando (input + los botones +/- de siempre). Acepta
      coma decimal. Verificado: "12,5" -> 12.5, marcado como cambiado.
- [x] Export real verificado: POST con 284 items SJ s1 -> zip integro, 17 excel.

## Proximos candidatos (mismo criterio impacto/esfuerzo)
- [ ] Limpiar huerfanos rediseño (dashboard_service, dashboard.html,
      orders/review.html, import sin uso en web.py) + test_smoke del dashboard.
- [ ] Marcar/desmarcar TODO global + colapsar/expandir todo.
- [ ] Celular (responsive fino).
- [ ] Historial de pedidos generados.

## Historial sesiones previas: ver ROADMAP.md (Etapa 1 completa, semanal + extra
   + control con diff IDENTICO vs desktop; sync Dux portada 2026-07-22).
