# ROADMAP - Asistente para carga de productos en paginas de proveedores

Autor: sesion 2026-06-11 con Claude Opus 4.7
Estado: borrador inicial, validado con lectura de codigo real (no especulacion).
Objetivo macro: pasar de "Tati confirma 1 producto cada 30-60 seg" a "Tati confirma carrito completo con >98% de confianza en 5 min".

---

## 0. Reglas de oro (no cambian nunca)

- El asistente NUNCA confirma compras. Tati siempre confirma.
- `datos/` es zona sagrada. Backup fechado antes de tocar.
- Aprendizaje solo con confirmacion explicita.
- v17 (app local generadora) NO se toca en esta etapa. Sigue siendo fuente verdad.
- No perder lo que ya anda. Lo que se agrega es transparente para Tati.
- Cobertura proveedores intacta: los 9 actuales siguen.

---

## 1. Diagnostico real (lo que vi en el codigo)

### Lo que YA esta bien y se aprovecha

| Componente | Estado | Comentario |
|---|---|---|
| Contrato `pedido_para_carga.v1` | Solido | 132 LOC schema JSON. Desacopla generador y asistente. |
| `bv-shared.js` | Existe (109 LOC) | Funciones compartidas. NO se usa todavia en `web-unified-content.js` (deuda confirmada en comentario interno). |
| `pepino-shared.js` | Activo (184 LOC) | Logica `packageSizeFromTitle` + `quantityForProviderInput` con `requiresConfirmation`. Bien hecha. |
| Servidor local `server.py` | 2123 LOC | Tiene IA integrada (`call_chat_completion`, fallback openrouter/groq), auditoria de carrito local + IA, write atomic + journal.jsonl en equivalencias. |
| `matcher_store.py` | 1320 LOC | Logica matcheador con backup automatico. |
| `proveedores_config.json` | ORO | Endpoints API documentados para Almacen, Nutrer, Bensor, CV Natural. Viene de analisis de .HAR. |
| `datos/equivalencias_proveedores.json` | 127k LOC | Conocimiento acumulado real. Tiene journal.jsonl (write-ahead log). |
| Backup `_backup_datos_2026-05-07/` | OK | Existe respaldo previo. |

### Lo que duele

| Problema | Severidad | Linea de evidencia |
|---|---|---|
| Bug "chia 1kg x5u" | Alta | `suggest_match_from_catalog` (server.py:1393) acepta primer candidato con score>=0.62, sin validar que package_size case con cantidad pedida. |
| Codigo duplicado 7-way | Alta | `normalizeText`, `addToCart`, `parsePedido` repetidos en `web-unified-content.js`, 5 userscripts standalone, extension Pepino, userscript unificado. |
| `web-unified-content.js` no usa `bv-shared.js` | Media | Comentario interno: "Fase 2b lo resuelve". Pendiente. |
| Autocarga `delay(1800)` ciego | Media | No verifica que el carrito haya recibido el producto. Race conditions documentadas en `criticas de revisores.txt`. |
| Selectores Odoo fragiles | Media | `.o_wsale_product_btn`, `#add_to_cart`. Rompe silencioso si proveedor actualiza. |
| Userscripts standalone vs extension | Media | 1328 LOC en userscripts legacy + 3561 LOC en extension. PROJECT.md dice "CONFIRMAR si legacy". |
| Adapter stubs (4 proveedores) | Baja | `proveedores/*/adapter.js` con 4 LOC. Logica real esta inline en `web-unified-content.js`. |
| `chrome_profile_directory` en config | Baja | Dato operativo de la maquina de Tati en el archivo del proveedor. Deberia ir en `.env`. |
| v17 -> asistente flujo manual | Media | v17 genera Excel. Tati corre `leer_pedido_excel.py`. Podria generar contrato JSON directo. |

---

## 2. Arquitectura objetivo (de aca a 6-8 meses)

```
+----------------------+
| v17 / V5 web         |  Genera contrato pedido_para_carga.v1
| (decide QUE pedir)   |  por proveedor, por sucursal
+----------+-----------+
           |
           v
+----------------------+
| Servidor local       |  Recibe contrato. Enriquece con:
| (Python 8765)        |  - Equivalencias confirmadas (sagradas)
|                      |  - Sugerencias matcheo local
|                      |  - Validacion package_size vs cantidad
|                      |  - IA solo cuando hay duda (confianza < umbral)
+----------+-----------+
           |
           v
+----------------------+
| Motor por proveedor  |  Elige canal: API directa (preferido) o DOM
|                      |  Por proveedor:
|                      |   - API: Almacen, Nutrer, Bensor, CV Natural
|                      |   - DOM: Pepino, Babka, QTV, ConscienciaV (Odoo)
|                      |   - DOM: Zucchi (Woo) -> migrar a API si .HAR lo permite
+----------+-----------+
           |
           v
+----------------------+
| Carrito armado       |  Tati revisa pantalla unica con totales,
|                      |  alertas (variante distinta, precio anomalo),
|                      |  confirma con 1 click.
+----------------------+
```

---

## 3. Plan por fases

Cada fase tiene: objetivo, archivos tocados, criterio de aceptacion, riesgo y como verificar.

### Fase 0 - Salvavidas (BLOQUEANTE, antes de tocar nada)

Objetivo: snapshot completo + repo git operativo.

Tareas:
1. Usuario corre: `git config --global --add safe.directory "C:/Users/Usuario/Desktop/sandbox de codex/SISTEMA DE GESTION DE DIETETICAS-NEGOCIOS"` ← PENDIENTE
2. Commit baseline en monorepo: "snapshot pre-roadmap 2026-06-11".
3. Backup nuevo `datos/_backup_2026-06-11/` antes de cualquier cambio en archivos criticos.
4. Mover v4_10 a v4_16 a `app local/_archivo_versiones_anteriores/` (NO borrar). v17 queda activa.
5. Documentar en CLAUDE.md de cada modulo: "el repo es monorepo, .git esta en SISTEMA DE GESTION...".

Criterio aceptacion:
- `git log` muestra commit baseline.
- v17 sigue corriendo igual (test: Tati genera un pedido como siempre).
- `datos/` con backup nuevo del dia.

Riesgo: bajo. No se toca codigo. Solo orden + foto de seguridad.

Verificacion: `ls app local/_archivo_versiones_anteriores/` muestra 8 archivos. `app local/app_buena_vida_v4_17.py` sigue ahi.

---

### Fase 1 - Inventario LEGACY vs VIVO (sin tocar codigo)

Objetivo: confirmar que userscripts standalone son legacy. Que solo se usa la extension Chrome.

Tareas:
1. Tati confirma: ¿usa extension Chrome o userscripts Tampermonkey?
2. Si extension: marcar los 5 userscripts standalone como `LEGACY_2026-06-11` (mover a `proveedores/_legacy_userscripts/`, no borrar).
3. Si userscripts: confirmar cual proveedor con cual userscript. Marcar el resto.
4. Documentar en `PROJECT.md` la decision con fecha.

Criterio aceptacion:
- 1 sola fuente de verdad de motor web por proveedor.
- README de cada proveedor dice cual es el motor vivo.

Riesgo: bajo. Solo organizacion.

PENDIENTE TATI: confirmar uso real (extension vs userscripts).

---

### Fase 2 - Matar el bug "chia 1kg x5u" (el dolor mas concreto hoy)

Objetivo: que el matcheador NO acepte un producto con package_size incompatible con la cantidad pedida.

Diagnostico:
- `server.py:1393` `suggest_match_from_catalog` acepta primer candidato con score>=0.62 sin chequear package_size.
- Resultado: si Tati pide "5kg de chia" y el catalogo tiene "Chia 1kg x 5u" (= pack de 5 unidades de 1kg = 5kg total), el matcheador puede confundirse con "Chia 5kg" si ambos tienen score similar, y pedir 5 packs (= 25kg).

Solucion:
1. En `suggest_match_from_catalog`, despues de elegir best candidate, calcular `purchase_plan_for_candidate(requested, best)`. Si el plan da `unidades_a_comprar` ridiculo (>3x lo razonable) o `requiresConfirmation`, NO devolver como match automatico. Devolver como "requiere revision IA" o "requiere confirmacion Tati".
2. Endpoint nuevo `/api/match/validate` que recibe `producto_interno + cantidad + best_candidate` y devuelve veredicto: `ok` / `pedir_confirmacion` / `descartar`.
3. Para los `pedir_confirmacion`: si IA configurada, llamar IA con el contexto (producto pedido, cantidad, candidato, package_size). Si no, mostrar a Tati dialogo claro.
4. Test unitario en `tests/test_matcher_store.py` con caso "chia 1kg x5u" + "chia 5kg" + cantidad pedida "5kg" -> debe pedir confirmacion.

Archivos a tocar (4 archivos, dentro del scope autonomo segun CLAUDE.md):
- `app_local/server.py` (modificar `suggest_match_from_catalog` + endpoint nuevo)
- `app_local/matcher_store.py` (logica auxiliar)
- `tests/test_matcher_store.py` (nuevo caso)
- (opcional) `extension_chrome_buena_vida/pepino-content.js` (mostrar dialogo nuevo)

Criterio aceptacion:
- Test "chia 1kg x5u" + cantidad "5kg" pasa: matcheador NO sugiere "Chia 1kg x5u" como match automatico.
- Si Tati pide manualmente, el sistema muestra advertencia clara: "Esta presentacion da 25kg, vos pediste 5kg. Confirmas?".

Riesgo: medio. Cambia comportamiento del matcheador. Posible regresion en matches que antes funcionaban. Mitigacion: correr matching en SHADOW MODE primero (loggear que hubiera pasado) antes de cambiar comportamiento real.

PENDIENTE TATI: 1 a 2 ejemplos reales mas de productos que confundieron al matcheador (no solo chia). Para armar test suite real.

---

### Fase 3 - Unificar codigo duplicado (sin cambiar UX visible)

Objetivo: que `web-unified-content.js` use `bv-shared.js`. Reducir 7-way duplicacion a 1.

Tareas:
1. Migrar `normalizeText`, `loadJson`, `parsePedido`, `escapeHtml` de `web-unified-content.js` a usar `globalThis.BVShared.*`.
2. Verificar que la extension carga `bv-shared.js` ANTES (manifest.json content_scripts orden).
3. Eliminar copias locales en `web-unified-content.js`.
4. Mismo para `pepino-content.js` con `BVPepinoShared`.

Archivos a tocar:
- `extension_chrome_buena_vida/manifest.json` (orden carga)
- `extension_chrome_buena_vida/web-unified-content.js` (sacar duplicado)
- `extension_chrome_buena_vida/pepino-content.js` (sacar duplicado)
- `extension_chrome_buena_vida/bv-shared.js` (agregar `packageSizeFromTitle`, `quantityForProviderInput` si se quiere unificar con pepino-shared)

Criterio aceptacion:
- Tati prueba flujo Pepino: identico a hoy.
- Tati prueba flujo Babka: identico a hoy.
- LOC totales bajan ~15-20%.

Riesgo: medio. Tocar codigo que funciona. Hacer en una rama git separada `fase-3-shared`. Si rompe, revertir.

---

### Fase 4 - Motores via API directa (donde el .HAR lo permite)

Objetivo: para los 4 proveedores con API documentada en `proveedores_config.json`, dejar de scrapear DOM. Hablar API directo.

Proveedores objetivo:
- Almacen del Celiaco: `GET /json/articulos.json`, `POST /add_carrito.php`.
- Nutrer Foods: `GET /buscador/getProductosBuscador/<termino>/0`, `POST /carrito/addProducto`.
- Bensor: `GET /wp-admin/admin-ajax.php?action=flatsome_ajax_search_products`, `POST /?wc-ajax=wooaa_add_to_cart`.
- CV Natural: `POST /assets/api/index.php?c=search&a=search` (requiere login).

Como funciona:
1. Servidor local (Python) HACE las llamadas API en lugar de la extension.
2. La extension solo muestra panel y confirma con Tati.
3. Sesion (cookies) sigue siendo de Chrome de Tati. La extension le pasa al servidor las cookies por mensaje, o el servidor levanta sesion compartida.

Decision tecnica pendiente: como se comparten cookies. Opciones:
- A) Extension manda cookies al servidor en cada call (rapido, simple, expone cookies a localhost).
- B) Servidor usa Selenium headless con perfil Chrome de Tati (mas complejo, mas robusto).
- C) Extension hace el call API directo en su contexto (mas simple, pero deja codigo en JS).

Recomendacion: empezar con C (extension hace call API). Eso mata DOM scraping pero mantiene la sesion en Chrome. Servidor solo recibe resultado.

Archivos:
- `proveedores/<id>/api_engine.js` (motor API por proveedor, ~150 LOC cada uno).
- `extension_chrome_buena_vida/web-unified-content.js` (orquestar: si proveedor tiene `api_engine`, usar; si no, DOM).

Criterio aceptacion:
- Buscar producto en Bensor pasa de "click + esperar render + parsear DOM" a "fetch API + parsear JSON". Mas rapido. Mas confiable.
- Test: cambiar tema/template del proveedor en local, motor sigue funcionando.

Riesgo: medio. APIs no oficiales pueden cambiar sin aviso. Mitigacion: si API rompe, fallback a DOM (mantener motor DOM como respaldo).

PENDIENTE TATI: confirmar que sesion (login) en Bensor y CV Natural se mantiene en Chrome semanas (cookies persisten).

PENDIENTE: leer .HAR completo de NutrerFoods + Bensor para confirmar payload exacto de POST add cart.

---

### Fase 5 - Motor Odoo unificado por API (Pepino, Babka, QTV, ConscienciaV)

Objetivo: 4 proveedores Odoo comparten endpoints internos (Odoo eCommerce 16-17 expone `/shop/cart/update_json`, `/shop?search=`). Un solo motor Odoo, 4 configs.

Tareas:
1. Leer .HAR de Pepino, ConscienciaV. Identificar endpoints reales.
2. Implementar `motor_odoo.js` con: `searchProduct(term)`, `getProductDetail(id)`, `addToCart(productId, qty)`.
3. Refactor Pepino + Babka + QTV + ConscienciaV para usar motor unificado con config por proveedor.
4. Verificar fallback DOM si endpoint rompe.

Criterio aceptacion:
- Pepino sigue funcionando IGUAL para Tati visualmente.
- LOC `pepino-content.js` cae a ~800 (vs 2668 hoy).
- Si Pepino cambia template Odoo, Babka/QTV/ConscienciaV NO se rompen.

Riesgo: alto. Pepino es el motor mas usado. Cambio puede regresionar. Mitigacion: hacer en rama separada, probar 1 semana en paralelo (Tati elige cual usar con flag), apagar el viejo solo cuando confianza.

---

### Fase 6 - WooCommerce Zucchi

Objetivo: motor Woo limpio. Si Zucchi expone REST API estandar Woo (`/wp-json/wc/store/cart/add-item`), atacar API. Si no, DOM.

PENDIENTE: capturar .HAR de Zucchi (hoy no hay). Tati hace una carga real y exporta .HAR del DevTools.

---

### Fase 7 - Integracion v17 -> contrato JSON directo

Objetivo: eliminar paso intermedio Excel.

Hoy: v17 genera Excel -> Tati corre `leer_pedido_excel.py` -> JSON -> asistente.
Manana: v17 genera JSON `pedido_para_carga.v1` directo -> asistente lo levanta del filesystem.

Tareas:
1. En `app_buena_vida_v4_17.py` agregar funcion `exportar_contrato_v1(pedido, proveedor, sucursal)` que escribe JSON al lado del Excel.
2. Servidor del asistente detecta archivos nuevos en directorio convenido y los ofrece en dashboard.
3. No reemplazar Excel. Se mantiene como entregable visual para Tati / archivo.

Criterio aceptacion:
- v17 sigue generando Excel.
- v17 ademas genera JSON.
- Asistente puede levantar de cualquiera de los dos.
- Tati no nota diferencia salvo "ahora aparecen automaticamente en el dashboard".

Riesgo: bajo. Solo se agrega funcion nueva. No se toca lo viejo.

---

### Fase 8 - Meta-orquestador IA (lo que pidio Tati explicitamente)

Objetivo: IA mira Dux por sucursal + ventas historicas + prioridad producto y genera lista de pedidos por proveedor con cantidades correctas.

Esto NO es parte del asistente. Es parte de V5 web (FastAPI + Supabase). Va aca como recordatorio.

Mision concreta para la IA en V5:
- Input: stock real Dux por sucursal, stock ideal, ventas ultimo mes, prioridad producto (Pareto), proveedores activos por semana.
- Razonamiento: "que faltante urgente, que pedir semanal, que proveedor tiene mejor precio (cross-catalogo), que pack size minimiza costo".
- Output: 1 contrato `pedido_para_carga.v1` por proveedor por sucursal. Tati revisa.

Recien aca el dolor "armar el pedido tarda horas" muere.

PENDIENTE: armar este modulo en `app generadora de pedidos buena vida/app web/` (V5). NO antes que Fase 0-3.

---

## 4. Orden recomendado de ejecucion

```
Fase 0 (Salvavidas)            [DIA 1]
  -> Fase 1 (Inventario)        [DIA 1-2]
  -> Fase 2 (Bug chia)          [SEMANA 1-2]  *** golpe rapido de dolor
  -> Fase 3 (Unificar JS)       [SEMANA 2-3]
  -> Fase 4 (Motores API)       [SEMANA 3-5]  *** mas robustez por proveedor
  -> Fase 5 (Odoo unificado)    [SEMANA 5-7]  *** golpe grande en mantenimiento
  -> Fase 6 (Zucchi)            [SEMANA 7-8]
  -> Fase 7 (v17 -> JSON)       [SEMANA 8-9]
  -> Fase 8 (Meta IA en V5)     [MES 3-6]    *** valor maximo final
```

Si tuvieras tiempo solo para 1 fase: Fase 2 (bug chia). Es el que mas dolor causa hoy y es contenido.
Si pudieras 2: 2 + 4 (motores API). Da robustez real a 4 proveedores en 1 mes.

---

## 5. Pendientes que necesito de Tati (los voy anotando aca)

| Pendiente | Para fase |
|---|---|
| Correr `git config --global --add safe.directory ...` | Fase 0 |
| Confirmar: extension Chrome vs userscripts (cual usa hoy) | Fase 1 |
| 1-2 ejemplos reales mas de matches confundidos (no solo chia) | Fase 2 |
| Confirmar: sesion en Bensor y CV Natural persiste semanas | Fase 4 |
| Capturar .HAR de Zucchi en una carga real | Fase 6 |

---

## 6. Criterios de aceptacion globales (cuando estamos "listos")

- Tati arma pedido completo (1 proveedor, ~50 items) en < 5 min, no en horas.
- Productos pedidos coinciden con generador con >98% confianza (validable comparando: pedido_v17.xlsx vs lo que el carrito tiene).
- Si hay match dudoso, IA o Tati lo resuelven en < 30 seg cada uno.
- Si proveedor cambia DOM, no se rompe todo (API fallback).
- Equivalencias confirmadas: 0 perdida historica garantizada (journal + backups).
- Codigo: 1 motor Odoo, 1 motor Woo, 1 motor PHP custom por proveedor PHP, mas adapters de selectores/payload por proveedor. No mas duplicacion 7-way.

---

## 7. Lo que NO entra en este roadmap (y por que)

- Reescribir v17 desde cero -> ya anda, congelar. V5 web lo reemplaza gradual.
- Cambiar contrato `pedido_para_carga.v1` -> esta bien, no tocar.
- Migrar extension a Manifest V3 puro / Web Components -> mejora estetica, no impacto operativo. Despues.
- Bot WhatsApp completo -> Fase 8+. Hoy WhatsApp se asiste con texto formateado y Tati pega.
- Cualquier proveedor nuevo (DARIDIET, TAHONA, RAIZ, etc) -> despues de Fase 5 cuando el motor base sea solido.

---

## 8. Comentarios de las criticas externas que se incorporaron

Del `criticas de revisores.txt`:
- Race condition autocarga (Claude) -> Fase 2 y Fase 5 incluyen verificacion post-add real.
- ThreadingHTTPServer sin lock (Gemini) -> `EQUIVALENCES_LOCK` ya existe (server.py:1440). Confirmado. Otros writes a JSON usan `write_json_atomic` (server.py:104). OK.
- Selectores Odoo fragiles -> Fase 5 con API + fallback DOM.
- `window.alert/confirm` invasivos -> Fase 3 incluye reemplazo por dialogo en panel.
- Barra de progreso en `updateCatalog` -> entrara en Fase 3.
- Chrome Profile hardcodeado en config -> Fase 0 lo pasa a `.env` (5 min, no es bloqueante).

---

Cierre: este documento se actualiza cada sesion. Cada fase completada se marca con `[X DONE 2026-MM-DD]` al final del titulo. Cada bug nuevo que aparezca se agrega al diagnostico (seccion 1).
