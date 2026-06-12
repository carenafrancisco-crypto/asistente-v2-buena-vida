# Asistente para carga de productos en paginas de proveedores

## Que hace

Modulo posterior al generador de pedidos Buena Vida. El generador decide QUE pedir; este modulo decide COMO cargar ese pedido en la pagina web (o canal equivalente) de cada proveedor.

El flujo termina cuando Tati revisa el carrito y confirma manualmente. El asistente nunca confirma por si solo.

## Contexto de negocio

- Empresa: Buena Vida (dietetica/distribuidora naturista).
- Sucursales: San Jorge, El Trebol (al menos).
- Operacion: Tati genera pedidos semanales a multiples proveedores. Antes los cargaba a mano en cada web. Este modulo automatiza esa carga.
- Persona responsable: Tati, usa Chrome con perfil "Buena Vida Tienda" (internamente Profile 6) ya logueado en cada proveedor.

## Flujo general

```
App local (Excel) o generador web
  -> adaptador de entrada (leer_pedido_excel.py si viene de Excel)
  -> contrato pedido_para_carga.v1 (JSON normalizado)
  -> asistente del proveedor (extension Chrome o userscript)
  -> carrito web / WhatsApp / CSV
  -> revision y confirmacion manual por Tati
```

## Estructura del proyecto

```
app_local/                               <- backend Python local (servidor HTTP)
  server.py                              <- HTTP + coordinacion
  provider_registry.py                   <- config, canal, motor por proveedor
  dashboard_state.py                     <- sesion del dashboard, pestanas, seleccion
  catalog_store.py                       <- lectura/escritura de catalogos
  matcher_store.py                       <- logica de matching y equivalencias
  static/
    index.html                           <- UI del dashboard local
    app.js                               <- frontend del dashboard
    styles.css

contratos/
  pedido_para_carga.v1.schema.json       <- contrato estable entre generador y asistente
  ejemplo_pedido_para_carga_pepino.json

datos/                                   <- ZONA SAGRADA - no mover, no renombrar sin backup previo
  catalogo_buena_vida.json               <- productos internos de Buena Vida
  catalogo_pepino_extraido.json          <- catalogo scrapeado de Pepino
  catalogo_pepino_aprendido.json         <- version enriquecida con aprendizaje
  catalogo_babka_aprendido.json
  catalogo_qtv_aprendido.json
  catalogo_conscienciav_aprendido.json
  catalogo_zucchi_aprendido.json
  catalogo_cv-natural_aprendido.json
  catalogo_almacen-del-celiaco_aprendido.json
  catalogo_bensor-distribuidora_aprendido.json
  catalogo_nutrerfoods_aprendido.json
  -- CRITICOS (no mover, no renombrar, no editar sin backup previo) --
  equivalencias_pepino.json              <- mapeo confirmado producto interno -> Pepino
  equivalencias_pepino_sugeridas.json    <- sugerencias pendientes de confirmacion
  equivalencias_proveedores.json         <- equivalencias multi-proveedor consolidadas
  matches_pepino_sugeridos.json
  matches_pepino_catalogo_completo.json
  matcheador_productos.json              <- estado del matcheador (con historial de cambios)
  proveedores_config.json                <- config operativa por proveedor (motor, canal, URL)
  -- RUNTIME / SESION (regenerables, pero no borrar sin confirmar) --
  sesion_dashboard_asistente.json        <- sesion activa del dashboard
  pedido_actual_asistente.json           <- pedido en proceso
  estado_actualizacion_catalogos.json
  pedido_pepino_generado.json
  pedido_pepino_para_panel.txt           <- formato texto para panel del userscript
  server_runtime.json

docs/
  ARQUITECTURA_MODULO.md
  ENTRADAS_SOPORTADAS.md
  BASE_CENTRAL_PRODUCTOS.md
  MATCHING_Y_APRENDIZAJE.md
  CONTEXTO_REVISION_IA.md
  REVISION_PROVEEDORES_NUEVOS_IA.md
  PROMPT_SUGERIDO_PARA_CLAUDE.md
  ESTADO_ACTUAL_BUGS_2026_05_01.md
  DIFF_ARCHIVO_VS_ACTUAL_2026-05-07.md   <- reporte Fase 0

extension_chrome_buena_vida/             <- extension Chrome instalada en Chrome de Tati
  manifest.json                          <- 9 proveedores en host_permissions, 2 content_scripts
  background.js                          <- service worker
  pepino-shared.js (184 LOC)             <- libreria compartida para Pepino (globalThis.BVPepinoShared)
  pepino-content.js (2668 LOC)           <- content script dedicado Pepino
  pepino-panel.css                       <- estilos panel Pepino
  web-unified-content.js (3460 LOC)      <- content script unificado 8 proveedores restantes
  INSTALAR.md
  pepino-content.js.bak                  <- version anterior (2641 LOC), no se usa
  pepino-panel.css.bak

proveedores/
  _legacy_userscripts/                   <- 6 userscripts Tampermonkey movidos 2026-06-12 (Fase 1b)
    asistente_web_unificado.user.js (1125 LOC)   <- LEGACY (Tampermonkey unificado)
    asistente_pepino.user.js (386 LOC)           <- LEGACY (standalone Pepino)
    asistente_babka.user.js (387 LOC)            <- LEGACY (standalone Babka)
    asistente_qtv.user.js (221 LOC)              <- LEGACY (standalone QTV)
    asistente_conscienciav.user.js (166 LOC)     <- LEGACY (standalone ConscienciaV)
    asistente_zucchi.user.js (168 LOC)           <- LEGACY (standalone Zucchi)
  pepino/
    README.md
  babka/
    README.md
  qtv/
    README.md
  conscienciav/
    README.md
  zucchi/
    README.md
  php_custom_almacen_del_celiaco/
    adapter.js (stub 4 LOC)              <- logica real esta inline en unificado
    README.md
  php_api_custom_nutrerfoods/
    adapter.js (stub 4 LOC)
    README.md
  woocommerce_bensor/
    adapter.js (stub 4 LOC)
    README.md
  php_api_custom_cv_natural/
    adapter.js (stub 4 LOC)
    README.md

scripts/
  leer_pedido_excel.py                   <- convierte PEDIDO - PROVEEDOR.xlsx a JSON/txt
  extraer_catalogo_pepino.py             <- scraping del catalogo de Pepino
  matchear_pedido_pepino.py              <- sugiere equivalencias entre productos
  exportar_catalogo_buena_vida.py        <- exporta catalogo interno de Buena Vida
  consolidar_equivalencias_proveedor.py
  quitar_equivalencia.py
  generar_equivalencias_proveedor.py
  importar_catalogo_dux.py

tests/
  test_pepino_shared.js                  <- tests de pepino-shared.js
  test_matcher_store.py

criticas de revisores.txt                <- en raiz (copia identica en _archivo_limpieza_*)

_backup_datos_2026-05-07/               <- backup de datos/ creado 2026-05-07 (Fase 0)
_archivo_limpieza_2026-05-07/           <- cuarentena: capturas, duplicados, pyc
  capturas_proveedores/                  <- HTML snapshots de tiendas (referencia DOM)
  paquetes_revision/                     <- copias de datos y docs identicas a actuales (verificado)
  runtime_y_cache/                       <- __pycache__ Python

PEDIDOS GENERADOS SAN JORGE/            <- output operativo (xlsx generados). No es codigo.
```

## Tecnologias

- Python 3: backend local y scripts de adaptacion/scraping.
- JavaScript: extension Chrome (content scripts) + userscripts Tampermonkey.
- JSON Schema (draft 2020-12): contrato pedido_para_carga.v1.
- Chrome: navegador de Tati, con sesion de proveedor ya activa (perfil "Buena Vida Tienda").
- Plataformas de proveedores: Odoo eCommerce (Pepino, Babka, QTV, ConscienciaV), WooCommerce (Zucchi, Bensor), PHP custom (Almacen del Celiaco), PHP API custom (NutrerFoods, CV Natural).

## Contrato de datos (pedido_para_carga.v1)

Campos requeridos:
- `schema_version`: "pedido_para_carga.v1"
- `origen.sistema`: quien genero el pedido
- `pedido.id`, `pedido.tipo` (weekly/extraordinary), `pedido.sucursal`
- `proveedor.nombre`, `proveedor.modalidad` (web/whatsapp/email/csv/manual)
- `items[]`: cada item requiere `linea_id`, `producto_interno`, `cantidad.valor`, `cantidad.texto`

Campos opcionales por item: `sku_interno`, `proveedor_producto_id`, `proveedor_sku`, `proveedor_nombre`, `stock_real`, `observaciones`.

## Proveedores conocidos

| Proveedor | Motor | Canal | Extension | Userscript standalone | Estado |
|---|---|---|---|---|---|
| Pepino | Odoo | web | pepino-content.js (separado) | si - LEGACY/RESPALDO | Activo via extension |
| Babka | Odoo | web | web-unified-content.js | si - LEGACY/RESPALDO | Activo via extension |
| QTV | Odoo | web | web-unified-content.js | si - LEGACY/RESPALDO | Activo via extension |
| ConscienciaV | Odoo | web | web-unified-content.js | si - LEGACY/RESPALDO | Activo via extension |
| Zucchi | WooCommerce | web | web-unified-content.js | si - LEGACY/RESPALDO | Activo via extension |
| Almacen del Celiaco | PHP custom | web | web-unified-content.js | no | logica inline en extension; adapter.js es stub intencional |
| NutrerFoods | PHP API custom | web | web-unified-content.js | no | logica inline en extension; adapter.js es stub intencional |
| Bensor | WooCommerce | web | web-unified-content.js | no | logica inline en extension; adapter.js es stub intencional |
| CV Natural | PHP API custom Angular | web | web-unified-content.js | no | logica inline en extension; adapter.js es stub intencional |

Proveedores en pedidos Excel pero sin modulo todavia: DARIDIET, TAHONA, RAIZ, VITALIA, GLUTEN FREE, REAL, TRAFUL, FL DISTRIBUIDORA, CRESFOOD, DON KEFIR, ESTEBAN SBODIO STAFE, BISCOTTI, HELENA.

## Logica duplicada detectada (deuda tecnica)

Las funciones `normalizeText`, `loadJson`, `saveState`, `parsePedido`, `addToCart`, `buildPanel`, `renderStatus`, `nextItem`, `previousItem` existen en 7 lugares cada una (5 userscripts standalone + asistente_web_unificado + extension). Ver informe de auditoria en historial de sesion.

Patron correcto ya implementado en Pepino: `pepino-shared.js` expone `globalThis.BVPepinoShared`. A extender al resto cuando se aborde Fase 2.

## Como se usa hoy

### Flujo con extension Chrome (recomendado)

1. Abrir pagina del proveedor en Chrome (sesion activa).
2. Extension inyecta panel automaticamente.
3. Importar pedido desde dashboard local o pegar texto del panel.
4. Usar "Buscar siguiente" -> confirmar producto -> "Agregar al carrito".
5. Tati revisa carrito y confirma.

### Flujo con scripts Python + userscript (alternativo)

```powershell
python scripts/leer_pedido_excel.py "C:\ruta\PEDIDO - PEPINO.xlsx" --output datos\pedido_pepino.json --panel-output datos\pedido_pepino_para_panel.txt
```
Luego cargar userscript en Tampermonkey y pegar texto del panel.

### Dashboard local

```powershell
python app_local/server.py
# acceder a http://127.0.0.1:<puerto>
```

## Estado actual (2026-05-07)

- Extension Chrome: activa con 9 proveedores. Pepino separado (pepino-content.js). Resto unificado (web-unified-content.js).
- Userscripts standalone: existen para 5 proveedores. PENDIENTE confirmar si son legacy o activos.
- Backend local (app_local/): existente con server.py, provider_registry, dashboard_state, catalog_store, matcher_store.
- Catalogos aprendidos: 9 proveedores tienen catalogo en datos/.
- Equivalencias: hay confirmaciones para Pepino y confirmaciones multi-proveedor en equivalencias_proveedores.json. El grado de cobertura varia por proveedor. matcher_store.py mantiene historial de cambios y backup automatico de equivalencias.
- Adapters (4 proveedores PHP/WooCommerce): stubs de 4 LOC. Logica real esta inline en web-unified-content.js.
- Generador web: no integrado. Adaptador Excel cubre mientras tanto.
- Fase 0 completada: backup datos/, diff archivo vs actual (todo identico), docs actualizados.

## Zona sagrada datos/

**Regla**: antes de cualquier modificacion en `datos/`, crear nuevo backup con fecha. No renombrar archivos. No mover carpeta. Los catalogos aprendidos y equivalencias son el conocimiento acumulado del sistema; perdidos son irrecuperables sin re-entrenamiento manual.

## Proximos pasos (fases acordadas)

- Fase 1: inventario LEGACY vs VIVO de userscripts standalone. Tati confirma cual usa.
- Fase 2: factorizar shared/ en extension. Sin apagar nada viejo.
- Fase 3 (con decision): mover PEDIDOS GENERADOS SAN JORGE/ fuera del modulo asistente.
- Fase 3: llenar adapters stub o documentar que son deliberadamente vacios.
- Fase 3: mover .bak de extension a subcarpeta _archivo/.

## Reglas de diseno

- El asistente no guarda usuarios ni contrasenas.
- El asistente no confirma compras; Tati siempre confirma.
- El modulo funciona mientras el contrato v1 se respete, independiente del generador.
- Un motor compartido (Odoo, WooCommerce) se reutiliza via configuracion, no codigo duplicado.
