# ROADMAP - Asistente para carga de productos en paginas de proveedores

Sesion inicial: 2026-06-11, Claude Opus 4.7
Commit baseline: `9ccc1c5 chore: baseline snapshot pre-roadmap 2026-06-11`
Objetivo macro: pasar de "Tati confirma 1 producto cada 30-60 seg" a "Tati confirma carrito completo con >98% de confianza en 5 min".

---

## 0. Vision del ecosistema (contexto raiz)

Esto NO es un proyecto suelto. Es parte de un ecosistema Buena Vida:

```
+----------------------+    +----------------------+    +----------------------+
| ERP BUENA VIDA 1.0   |    | App gestion (V5 web) |    | Asistente pedidos    |
| (en construccion)    |    | FastAPI + Supabase   |    | Extension Chrome +   |
| reemplaza Dux        | <- | dashboard, calculo,  | -> | servidor backend     |
|                      |    | pedidos por sucursal |    | (local hoy, cloud)   |
+----------------------+    +----------------------+    +----------------------+
                                       ^                          |
                                       |                          v
                              +----------------+         +----------------------+
                              | v17 local      |         | Webs proveedores     |
                              | (genera Excel) |         | (Odoo, Woo, PHP API) |
                              | congelado      |         +----------------------+
                              +----------------+
```

Producto final = un solo producto, end-to-end. Sin Dux. Sin script local atado a una compu. Sin scraping fragil.

**IMPORTANTE: "un producto" = vision/UX/operacion unificada. NO = monolito en codigo.**

A nivel codigo, separacion estricta:
- Cada modulo es independiente. Tiene su propio README, tests, deploy.
- Modulos hablan entre si SOLO via contratos versionados (ej: `pedido_para_carga.v1`).
- Tocar un modulo no rompe otros. Cambios romper contrato = bump version + periodo de transicion.
- Reglas para evitar "choclo":
  - Sin imports cross-modulo (ej: asistente no importa de v17, lee JSON).
  - Capa repositorios desacopla almacenamiento (hoy JSON, manana Supabase) de logica.
  - Cada modulo testeable solo, sin levantar el resto.
  - Si un mismo concepto vive en 2 modulos (ej: producto, proveedor), cada uno tiene su modelo local + transformacion en frontera. No tipo compartido global.

---

## 1. Principios raiz

### 1.1. IA-first como puente, no como atajo

- IA pesada (Sonnet 4.6 / GPT-5 / similar) hoy resuelve TODO lo que la heuristica no resuelve.
- Esto permite OPERAR YA, no esperar 6 meses a tener motores perfectos.
- PARALELO: codigo limpio + motores API + datos limpios se siguen puliendo. No se barre nada abajo de la alfombra.

### 1.2. Distillation: IA pesada ensena, baby-IA hereda

- Cada decision que la IA pesada toma + Tati confirma = se persiste estructurada:
  - Equivalencia producto interno -> producto proveedor (campo: `producto_interno`, `proveedor_producto_id`, `package_size`, `cantidad_aprendida`, `razonamiento_breve`, `confianza`, `fecha_confirmacion`).
  - Reglas aprendidas (sinonimos, packs, variantes confusas).
  - Casos borde resueltos (ej: "chia 1kg x5u" != "chia 5kg suelto").
- `datos/` crece su certeza propia. Cada semana, mas casos resueltos sin IA.
- Meta 6-12 meses: IA pesada se invoca solo en productos nuevos o casos genuinamente unicos. El resto lo resuelve:
  - Lookup directo en equivalencias confirmadas (regla > IA, gratis).
  - Modelo chico / barato (baby-IA: Haiku, gpt-4-mini, o local) para casos similares.
  - Sin IA si la regla aprendida es suficiente.
- Costo IA tendiendo a 0. Operacion no depende de IA externa.

### 1.3. Cloud-friendly desde el dia 1

- Backend del asistente expone API REST (ya lo hace: `/api/...` en `server.py`).
- Extension Chrome consulta `BV_BACKEND_URL` configurable (hoy `http://127.0.0.1:8765`, manana `https://api.buenavida.app`).
- Misma logica corre local o cloud. Solo cambia URL + auth.
- Capa repositorios (donde viven equivalencias y catalogos): hoy JSON files, manana Supabase. Patron repositorio ya planteado en blueprint V5.

### 1.4. Modularidad estricta (no choclo)

- Cada fase de este roadmap respeta limites de modulo. No "metemos esto aca rapido" si pertenece a otro modulo.
- Antes de tocar codigo: identificar el modulo dueño. Si no esta claro -> crear contrato + ticket de coordinacion en lugar de cruzar limites.
- Refactor cross-modulo solo si: (a) contrato esta obsoleto y (b) hay test del contrato que vive y se actualiza junto.
- "Funciona" no alcanza. Tiene que estar en el modulo correcto.

### 1.5. Restricciones fisicas que no van a cambiar

- Cookies del proveedor viven en Chrome de quien hace la carga. Extension Chrome es el unico brazo ejecutor en el navegador. No es removible.
- Tati confirma siempre la compra final. No se automatiza ese click ultimo.
- Productos siempre puede haber alguno nuevo. Catalogo no es estatico.

---

## 2. Diagnostico real (basado en lectura de codigo, no especulacion)

### 2.1. Lo que YA esta bien

| Componente | Linea de evidencia | Comentario |
|---|---|---|
| Contrato `pedido_para_carga.v1` | `contratos/pedido_para_carga.v1.schema.json` | 132 LOC. Solido. Desacopla generador y asistente. |
| Backend con IA integrada | `app_local/server.py:944-1043` | `call_chat_completion` con fallback openrouter/groq. Ya existe. |
| Auditoria de carrito con IA | `app_local/server.py:1119-1274` | `audit_cart_locally` + `audit_cart_with_ai`. Busca alternativas mas baratas. |
| Persistencia segura | `app_local/server.py:104, 1440-1457` | `write_json_atomic` + `EQUIVALENCES_LOCK` + journal.jsonl. |
| Shared lib JS Pepino | `extension_chrome_buena_vida/pepino-shared.js` | 184 LOC. `packageSizeFromTitle` + `quantityForProviderInput` bien hechas. |
| Shared lib JS generica | `extension_chrome_buena_vida/bv-shared.js` | 109 LOC. Pero `web-unified-content.js` NO la usa todavia. |
| `proveedores_config.json` | `datos/proveedores_config.json` | ORO. Endpoints API documentados para 4 proveedores PHP custom. |
| Datos sagrados | `datos/equivalencias_proveedores.json` + journal | 127k LOC. Conocimiento acumulado real. |

### 2.2. Lo que duele

| Problema | Severidad | Evidencia | Como ataca este roadmap |
|---|---|---|---|
| Bug "chia 1kg x5u" | Alta | `server.py:1393` acepta primer candidato score>=0.62 sin validar package_size vs cantidad pedida | Fase 2 (IA-first valida) |
| Selectores Odoo fragiles | Alta | `pepino-content.js` depende de `.o_wsale_*`, `#add_to_cart` | Fase 4-5 (motor API > DOM) |
| Autocarga `delay(1800)` ciego | Media | `pepino-content.js` documentado en `criticas de revisores.txt` | Fase 4 (verificacion post-add real) |
| Codigo duplicado 7-way | Media | `PROJECT.md:187` | Fase 6 (cuando IA + motores limpios validan que la base anda) |
| `web-unified-content.js` sin `bv-shared.js` | Media | Comentario interno: "Fase 2b lo resuelve" | Fase 6 |
| v17 -> Excel -> asistente paso manual | Media | `app local/app_buena_vida_v4_17.py` no genera contrato JSON | Fase 7 (v17 exporta JSON ademas de Excel) |
| Chrome Profile en config | Baja | `proveedores_config.json:18` | Fase 0 (mover a `.env`) |
| Submodulo `pedidos online` no documentado | Baja | `git ls-files` muestra `160000` mode | Pendiente decision usuario |

---

## 3. Arquitectura objetivo (de aca a 6-8 meses)

```
+----------------------+
| ERP propio (V1)      |  Reemplaza Dux. Stock real por sucursal.
| o v17 / V5 web       |  Decide QUE pedir basado en ventas + prioridad.
+----------+-----------+
           | contrato pedido_para_carga.v1
           v
+----------------------+
| Backend asistente    |  Recibe contrato. Enriquece con:
| (Python, hoy local,  |  - Equivalencias confirmadas (lookup, sin IA, gratis)
|  manana cloud)       |  - Sugerencias matcheo local (heuristica)
|                      |  - Validacion package_size vs cantidad
|                      |  - IA pesada SOLO cuando confianza < umbral
|                      |  - Cada confirmacion Tati -> persiste reglas
+----------+-----------+
           | comando por linea (que pedir, cuanto, en que producto)
           v
+----------------------+
| Motor por proveedor  |  Brazo ejecutor. Capa fina.
| (extension Chrome)   |  - Prefiere API directa (proveedores con API)
|                      |  - DOM como fallback (Odoo, Woo si API no expuesta)
|                      |  - Sin logica de negocio aca, solo ejecucion
+----------+-----------+
           |
           v
+----------------------+
| Carrito armado       |  Tati ve pantalla unica con:
|                      |  - Productos cargados con confianza
|                      |  - Alertas (variante distinta, precio anomalo)
|                      |  - Pendientes que requieren su revision
|                      |  - 1 click final para confirmar compra
+----------------------+
```

---

## 4. Plan por fases

Principio que se aplica a TODAS las fases:
> Cada vez que IA pesada resuelve un caso + Tati confirma -> se persiste estructurado.
> Cada vez que un caso queda resuelto -> en el futuro lo resuelve la baby-IA / lookup directo.
> Cada fase agrega capacidad sin perder lo que ya anda.

### Fase 0 - Salvavidas [DONE PARCIAL 2026-06-11]

Objetivo: snapshot completo + repo git operativo.

| Tarea | Estado |
|---|---|
| `safe.directory` git config | [X DONE] (usuario corrio comando) |
| `.gitignore` expandido para todo el ecosistema | [X DONE] |
| Commit baseline `9ccc1c5` | [X DONE] |
| Mover v4_10 a v4_16 a `_archivo_versiones_anteriores/` | PENDIENTE (no urgente, esta documentado) |
| Mover Chrome Profile de `proveedores_config.json` a `.env` | PENDIENTE Fase 0b (5 min) |

Criterio aceptacion (cumplido): `git log` muestra commit baseline, v17 sigue corriendo igual, codigo y datos sagrados estan trackeados.

---

### Fase 1 - Inventario LEGACY vs VIVO

Objetivo: confirmar que usamos extension Chrome (no userscripts standalone).

| Tarea | Estado |
|---|---|
| Tati confirma uso: extension Chrome | [X DONE] (respondio en chat 2026-06-11) |
| Mover los 5 userscripts standalone a `proveedores/_legacy_userscripts/` | PENDIENTE Fase 1b (proxima sesion, simple mv) |
| Mover `asistente_web_unificado.user.js` a `_legacy_userscripts/` si no se usa | PENDIENTE confirmar |
| Actualizar `PROJECT.md` con decision | PENDIENTE Fase 1b |

Riesgo: bajo. Solo organizacion. No se borra nada.

PENDIENTE TATI: confirmar si `asistente_web_unificado.user.js` (Tampermonkey) tambien es legacy. Default: si.

---

### Fase 2 - Bug "chia 1kg x5u" via IA pesada [PROXIMA SESION]

Objetivo: el matcheador NO confunde producto cuando el package_size es incompatible con la cantidad pedida. IA pesada decide. Si confirma Tati, regla se persiste.

Diagnostico exacto:
- `server.py:1393` `suggest_match_from_catalog` toma best candidate por score local (tokens) y lo da por match si score >= 0.62. NO valida package_size.
- Ejemplo concreto: Tati pide `5kg de chia`. Catalogo tiene `CHIA 1KG X 5U` (pack 5 unidades de 1kg = 5kg total) y `CHIA 5KG` (bolsa de 5kg). Score similar. Sistema elige el primero. Si carga 5 packs, son 25kg, no 5kg.

Solucion IA-first:
1. En `suggest_match_from_catalog`, despues del best candidate, calcular `purchase_plan_for_candidate(requested, best)`. Si el plan da `unidades_a_comprar` x `package_size.value` muy distinto de lo pedido, NO devolver como match directo.
2. Si confianza baja: invocar IA pesada con prompt estructurado:
   ```
   Input:
     producto_pedido: "5kg chia"
     cantidad_pedida: {valor: 5, unidad: "kg", texto: "5kg"}
     candidatos_top: [{nombre, sku, package_size, score_local}, ...]
   Output esperado:
     {
       mejor_candidato_index: int,
       cantidad_a_pedir: number,
       razonamiento: string (1 linea),
       confianza: float [0-1],
       pedir_confirmacion_humana: bool
     }
   ```
3. Cuando Tati confirma la sugerencia de IA, persistir:
   - Equivalencia (ya pasa hoy con `save_confirmed_equivalence`).
   - NUEVO: regla aprendida `{producto_buena_vida, proveedor, package_size_correcto, cantidad_correcta_por_unidad_pedida}` en archivo `datos/reglas_aprendidas_<proveedor>.jsonl`.
4. Antes de invocar IA, consultar `reglas_aprendidas_*.jsonl` por si ya hay regla. Si si: lookup directo, sin IA.
5. Test unitario en `tests/test_matcher_store.py` con caso "chia 1kg x5u" + "chia 5kg" + cantidad "5kg" -> debe pedir confirmacion o devolver "chia 5kg" como prefferido.

Archivos a tocar (4, dentro del scope autonomo):
- `app_local/server.py` (modificar `suggest_match_from_catalog`, agregar endpoint `/api/match/validate`)
- `app_local/matcher_store.py` (logica `purchase_plan_for_candidate` + lookup reglas aprendidas)
- `tests/test_matcher_store.py` (nuevo caso)
- `extension_chrome_buena_vida/pepino-content.js` (mostrar veredicto IA en panel claro, no `window.alert`)

Modo SHADOW (semana 1):
- IA corre y guarda lo que hubiera sugerido en `datos/sombra_decisiones.jsonl`.
- Comportamiento del sistema NO cambia para Tati.
- Tati confirma como siempre. Al final de la semana se compara: cuando coincide IA con Tati = la IA habria acertado.
- Si tasa coincidencia > 90%, activar IA en modo ACTIVO. Si no, ajustar prompt.

Criterio aceptacion:
- Test "chia 1kg x5u" + cantidad "5kg" pasa.
- Modo SHADOW corre 1 semana en pedidos reales sin afectar Tati.
- Tasa coincidencia IA vs Tati > 90%.
- Cada confirmacion Tati graba regla aprendida en `reglas_aprendidas_*.jsonl`.
- Tras 4 semanas, % de casos que NO necesitan llamar IA (resueltos por regla aprendida) > 60%.

Riesgo: medio. Mitigacion: SHADOW mode.

PENDIENTE TATI: 1-2 ejemplos mas similares al de chia (ya confirmaste que tenes ejemplos parecidos. Hace falta el detalle: producto_pedido + cantidad_pedida + lo que el sistema cargo mal + lo que tendria que haber cargado).

---

### Fase 3 - Motor por proveedor con IA delante (decide IA, motor ejecuta)

Objetivo: por cada proveedor, definir contrato motor `ejecutar_comando(producto_proveedor_id, cantidad)` -> resultado. Que la IA arme la lista, el motor solo ejecute.

Motor por proveedor (engines):
- `motor_pepino` (Odoo, DOM hoy, API en Fase 5)
- `motor_babka_qtv_conscienciav` (Odoo unificado)
- `motor_zucchi` (Woo)
- `motor_almacen_celiaco` (PHP custom API, ver `notas_tecnicas`)
- `motor_nutrer` (PHP API custom)
- `motor_bensor` (Woo + Flatsome API)
- `motor_cv_natural` (PHP API custom Angular)

Cada motor expone:
- `search(termino)` -> [{id, nombre, sku, precio, package_size_estimado, url}]
- `add_to_cart(producto_id, cantidad)` -> {ok, cart_total_items, error?}
- `get_cart_state()` -> {items: [{producto_id, cantidad, precio}], total}

Backend orquesta:
- Lee contrato.
- Para cada item: lookup equivalencias confirmadas / regla aprendida -> si no resuelve, candidatos locales -> si confianza baja, IA pesada.
- Manda comando al motor (extension).
- Verifica con `get_cart_state()` que el cambio ocurrio (no `delay(1800)` ciego).
- Reporta al panel: cargado / pendiente / fallo.

Archivos a tocar:
- `extension_chrome_buena_vida/motors/motor_<proveedor>.js` (uno por proveedor o por engine compartido).
- `extension_chrome_buena_vida/orchestrator.js` (recibe comandos desde backend).
- `app_local/server.py` (endpoint `/api/orchestrator/next-command`, `/api/orchestrator/report-result`).

Criterio aceptacion:
- Sin tocar v17, Tati abre Pepino, ve panel, le da "Cargar todo".
- Carrito se llena automaticamente con cada item que tiene equivalencia confirmada.
- Items dudosos quedan en lista de pendientes con sugerencia clara.
- Tati confirma pendientes uno a uno (no producto a producto, los dudosos solamente).
- Confianza > 98% en los items confirmados sin intervencion.

Riesgo: alto. Es el cambio mas grande. Mitigacion: shadow + flag por proveedor (activar Pepino primero, ver semana, despues Babka, etc).

---

### Fase 4 - Motores API directa para los 4 proveedores con endpoints documentados

Objetivo: ditch DOM scraping para Almacen del Celiaco, Nutrer, Bensor, CV Natural. Usar APIs documentadas en `proveedores_config.json:notas_tecnicas`.

Estado endpoints (ya documentado en config):
- Almacen del Celiaco: `GET /json/articulos.json`, `POST /add_carrito.php`.
- Nutrer Foods: `GET /buscador/getProductosBuscador/<termino>/0`, `POST /carrito/addProducto`.
- Bensor: `GET /wp-admin/admin-ajax.php?action=flatsome_ajax_search_products`, `POST /?wc-ajax=wooaa_add_to_cart`.
- CV Natural: `POST /assets/api/index.php?c=search&a=search`.

Decision tecnica: extension hace fetch directo en su contexto. Tiene cookies de Chrome de Tati. Servidor no toca cookies.

Archivos:
- `extension_chrome_buena_vida/motors/motor_almacen_celiaco.js`
- `extension_chrome_buena_vida/motors/motor_nutrer.js`
- `extension_chrome_buena_vida/motors/motor_bensor.js`
- `extension_chrome_buena_vida/motors/motor_cv_natural.js`

Criterio aceptacion:
- Carga producto via API es 5-10x mas rapida que via DOM.
- Si proveedor cambia template visual, motor no se rompe.
- Fallback DOM si API rompe.

Riesgo: medio. APIs no oficiales pueden cambiar. Mitigacion: telemetria simple (cuantas calls fallaron por dia) + alerta a Tati si tasa > 5%.

PENDIENTE TATI: 4 ya respondida (sesion siempre, hay que loguearse): no es problema, las cookies estan en Chrome cada vez que entra.

---

### Fase 5 - Motor Odoo unificado (Pepino, Babka, QTV, ConscienciaV)

Objetivo: 4 proveedores Odoo comparten endpoints internos. Un solo motor Odoo, 4 configs.

Tareas:
1. Capturar trafico en Pepino, identificar endpoints reales (`/shop/cart/update_json`, `/shop?search=...`).
2. Implementar `motor_odoo.js` con `search`, `add_to_cart`, `get_cart_state`.
3. Migrar Pepino primero. Babka, QTV, ConscienciaV con misma logica, configs distintas.

Criterio aceptacion:
- Pepino sigue visualmente igual para Tati.
- LOC `pepino-content.js` cae de 2668 a ~800.
- Si proveedor cambia DOM, motor sigue funcionando.

Riesgo: alto. Pepino es el motor mas usado. Mitigacion: flag de "usar motor nuevo / usar motor viejo" por proveedor, rollback rapido.

---

### Fase 6 - Refactor JS compartido (al final, no al principio)

Objetivo: eliminar duplicacion 7-way de `normalizeText`, `parsePedido`, etc.

Por que va al final:
- Con motores nuevos (Fase 3-5), gran parte del codigo viejo cae naturalmente.
- Hacer Fase 6 antes seria optimizar codigo que se va a borrar.
- Una vez que motores estan limpios, queda claro que es realmente compartido.

Tareas:
1. Migrar `web-unified-content.js` a `bv-shared.js`.
2. Migrar `pepino-content.js` a `bv-shared.js` + `BVPepinoShared`.
3. Borrar duplicados.

Criterio aceptacion: LOC total cae 40%+. Tests siguen pasando.

---

### Fase 7 - Integracion v17 -> contrato JSON directo

Objetivo: eliminar paso intermedio Excel.

Hoy: v17 -> Excel -> Tati corre script -> JSON -> asistente.
Manana: v17 -> Excel + JSON contrato -> asistente lo levanta automatico.

Archivos:
- `app local/app_buena_vida_v4_17.py` agregar funcion `exportar_contrato_v1(...)`.
- `asistente/app_local/server.py` detectar archivos nuevos en directorio convenido.

Riesgo: bajo. No se toca lo viejo. Se agrega export adicional.

---

### Fase 8 - Meta-orquestador IA (corazon de la vision de Tati)

Objetivo: IA mira stock ERP/Dux por sucursal + ventas + prioridad y genera lista de pedidos por proveedor.

Esto NO es asistente. Es la app gestion (V5 web). Va aca como recordatorio.

Mision:
- Input: stock real por sucursal, stock ideal, ventas ultimo mes, prioridad producto, proveedores activos esta semana.
- Razonamiento IA: "que urgente, que semanal, que proveedor con mejor precio cross-catalogo, que pack minimiza costo".
- Output: contratos `pedido_para_carga.v1` por proveedor por sucursal.

Recien aca el dolor "armar pedido tarda horas" muere.

PENDIENTE: armar en V5 web. NO antes de Fase 2-5 del asistente.

---

### Fase 9 - Migracion local -> cloud

Objetivo: backend deja de correr en compu de Tati. Corre en cloud (Supabase Edge o servidor propio).

Por que va al final:
- Toda la complejidad nueva (Fases 2-8) ya se valido en local.
- Solo cambia `BV_BACKEND_URL` en extension.
- Si todo el codigo es portable (es), la migracion es trivial.

Pendientes:
- Auth (hoy 127.0.0.1 sin auth, manana token).
- Migrar JSON files a Supabase tables (mantener compatibilidad write atomic).
- Configurar HTTPS, CORS, rate limit.

---

## 5. Orden recomendado de ejecucion

```
Fase 0     [DONE 2026-06-11]
Fase 1     [SEMANA 1]    *** organizacion limpia, simple
Fase 2     [SEMANA 1-3]  *** golpe rapido de dolor, mata bug chia
Fase 3     [SEMANA 3-6]  *** orquestador IA, motor fino
Fase 4     [SEMANA 6-8]  *** robustez 4 proveedores via API
Fase 5     [SEMANA 8-11] *** Odoo unificado, mantenimiento bajo
Fase 6     [SEMANA 11-12]*** refactor JS limpio (al final)
Fase 7     [SEMANA 12-14]*** v17 exporta JSON directo
Fase 8     [MES 4-6]     *** meta-IA en V5, valor maximo
Fase 9     [MES 6-9]     *** migracion cloud
```

Si solo pudieras hacer 1 fase: Fase 2 (bug chia + distillation arranca).
Si pudieras 2: 2 + 3 (orquestador IA hace que carrito se arme solo).
Si pudieras 3: 2 + 3 + 4 (4 proveedores robustos en 2 meses).

---

## 6. Pendientes de Tati (se actualiza cada sesion)

| Pendiente | Para fase | Estado |
|---|---|---|
| Correr `safe.directory` | Fase 0 | [X DONE 2026-06-11] |
| Confirmar extension Chrome (vs userscripts) | Fase 1 | [X DONE 2026-06-11] |
| 1-2 ejemplos similares al de chia (detalle) | Fase 2 | PENDIENTE |
| Confirmar si `asistente_web_unificado.user.js` es legacy | Fase 1b | PENDIENTE |
| .HAR de Zucchi en carga real | Fase 5 | PENDIENTE (mañana segun confirmaste) |
| Confirmar si `pedidos online` (submodulo) debe quedar como submodulo o embebido | - | PENDIENTE |

---

## 7. Distillation: medir progreso de aprendizaje

Metrica clave: **% de items resueltos SIN llamar IA pesada**.

Tracking semanal:
- `datos/sombra_decisiones.jsonl` registra cada decision con flag `fuente: ["lookup_equivalencia", "regla_aprendida", "heuristica_local", "ia_pesada"]`.
- Tablero simple en panel asistente: "Esta semana: 87% sin IA, 13% con IA pesada (-3% vs semana anterior)".
- Meta semestre 1: pasar de 0% (hoy todo IA o heuristica) a 70% sin IA.
- Meta semestre 2: > 90% sin IA. IA pesada solo productos nuevos.

---

## 8. Criterios de aceptacion globales (sistema "listo")

- Tati arma pedido completo (1 proveedor, ~50 items) en < 5 min, no en horas.
- Productos pedidos coinciden con generador con > 98% confianza.
- Cuando hay match dudoso, IA o Tati lo resuelven en < 30 seg cada uno.
- Si proveedor cambia DOM, no se rompe (API fallback).
- 0 perdida de equivalencias confirmadas (journal + backups + repo).
- Codigo: motor unificado por engine + adapters de selectores/payload por proveedor. No mas duplicacion 7-way.
- % decisiones sin IA pesada > 90%.
- Sistema funciona local O cloud sin reescritura.

---

## 9. Lo que NO entra (y por que)

- Reescribir v17 desde cero -> ya anda. V5 web reemplaza gradual.
- Cambiar contrato `pedido_para_carga.v1` -> esta bien.
- Manifest V3 puro / Web Components -> mejora estetica, no impacto operativo. Despues.
- Bot WhatsApp completo automatizado -> Fase 8+. Hoy mensaje formateado y Tati pega.
- Proveedores nuevos (DARIDIET, TAHONA, RAIZ, etc) -> despues de Fase 5.

---

## 10. Comentarios de criticas externas que se incorporaron

Del `criticas de revisores.txt` (Claude y Gemini):
- Race condition autocarga -> Fase 3 (motor verifica `get_cart_state` post-add).
- ThreadingHTTPServer sin lock -> `EQUIVALENCES_LOCK` ya existe. OK.
- Selectores Odoo fragiles -> Fase 4-5 (API > DOM con fallback).
- `window.alert/confirm` invasivos -> Fase 3 (panel propio).
- Chrome Profile hardcodeado -> Fase 0b.

---

Documento se actualiza cada sesion. Cada fase completada marcar `[X DONE YYYY-MM-DD]`. Cada bug nuevo agregar a seccion 2.2. Cada pendiente Tati resuelto marcar `[X DONE]`.
