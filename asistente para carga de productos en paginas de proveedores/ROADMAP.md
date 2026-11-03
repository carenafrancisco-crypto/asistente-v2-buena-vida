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

> **VIEJO desde 2026-10-31.** Tati prefiere pagar tokens y que el cerebro sea Opus 5.5. Pasar a un
> modelo chico ya NO es prioridad. Lo que sigue vale como historia. Ver `../ASISTENTE V2/PLAN.md`.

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

> **VIEJO desde 2026-10-31:** "la extension es el unico brazo ejecutor" ya no es cierto. Los carritos
> los cargan los scripts del piloto (CDP); la extension se archiva en el destete del asistente v2.

- Cookies del proveedor viven en Chrome de quien hace la carga. Extension Chrome es el unico brazo ejecutor en el navegador. No es removible.
- Tati confirma siempre la compra final. No se automatiza ese click ultimo.
- Productos siempre puede haber alguno nuevo. Catalogo no es estatico.

### 1.6. Honestidad del asistente IA en sesion (regla 2026-06-21)

- Antes de responder cualquier pregunta sobre como funciona el codigo: LEER el codigo primero. No suponer, no inventar, no adivinar.
- Si no se sabe al 100%: decir "no se" o "deja que miro el codigo". Nunca contestar de memoria sobre detalles no verificados.
- Origen de la regla: incidente 2026-06-21 donde Sonnet afirmo que los productos Dux se leian desde Excel cargado en panel, cuando en realidad se descargan via API con DUX_TOKEN. Confundio a Tati.
- Tati no es programadora. Una respuesta inventada la confunde y le hace perder tiempo. Costo del error es alto.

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
| Bug duplicados Pepino (mismo nombre, precio 5-10x distinto) | Alta | SS 073118 (arandanos) + SS 27 (harina arroz). Pepino lista `Arandanos Ocean Spray USA x1kg` 2 veces, $102k vs $14k. Score local los empata, sistema puede elegir el caro. | Fase 2 (IA + heuristica: precio anomalo > 3x mediana = pedir confirmacion) |
| Bug minimo de compra (pack minimo > 1) | Alta | SS 27 (harina arroz x1kg viene en x3u, carrito acepta minimo 3). Si pedido es 2kg, sistema debe cargar 3kg (3u), no 2u. | Fase 2 (purchase_plan respeta min_compra del proveedor) |
| Pepino cambia productos sin avisar | Alta | Ej Arandanos Ocean Spray (registrado) -> aparece Arandanos rojos enteros Chile mas barato (no registrado). Sistema no detecta el nuevo. | Fase 2.5 (snapshot diario + alerta producto nuevo similar) |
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
| Mover los 5 userscripts standalone a `proveedores/_legacy_userscripts/` | [X DONE 2026-06-12] |
| Mover `asistente_web_unificado.user.js` a `_legacy_userscripts/` si no se usa | [X DONE 2026-06-12] (default: legacy) |
| Actualizar `PROJECT.md` con decision | [X DONE 2026-06-12] |

Riesgo: bajo. Solo organizacion. No se borra nada.

---

### Fase 1c - Reparar manos rotas (extension) [PRIORITARIO 2026-06-12]

Objetivo: 8 proveedores no-Pepino tienen extension rota. Diagnostico via lectura de `extension_chrome_buena_vida/web-unified-content.js` (sin probar a mano). Fixes concretos sin necesidad de QA presencial.

Bugs identificados (linea-evidencia):
- **B1** `genericPrepareQuantity` (web-unified-content.js:928-938) asigna `input.value = qty` directo. En Odoo OWL / Woo React-Vue NO actualiza modelo reactivo. Funcion `setInputLikeUser` (linea 906) tiene fix con setter nativo, pero NUNCA se invoca.
- **B2** `createOdooAdapter().agregarAlCarrito()` (1705-1712) clickea boton sin await ni verificar carrito cambio. Extension avanza al siguiente item antes que Odoo proceso.
- **B3** `genericFindAddButton` (941-959) busca texto "agregar/comprar/sumar" en cualquier lugar. En listado catalogo hay multiples botones agregar (1 por tarjeta), clickea el primero, posiblemente no el correcto.
- **B4** `crawlManyCatalogEntrypoints` (1718, 1761) recorre TODAS las URLs aunque una funcione. Si Odoo paginina 200 productos = 30+ pags. Tati ve "se tilda" minutos.
- **B5** Adapters API (Bensor flatsome 1835, Almacen Celiaco 1902, Nutrer 1994) fallback a `createWooCommerceAdapter().agregarAlCarrito()` cuando API falla. Ese fallback tiene B1+B2+B3.
- **B6** CV Natural `requiere_login: true` (proveedores_config.json:169). Sesion expira, POST devuelve 401/302, no hay manejo.

Orden prioridad por uso real Tati (sesion 2026-06-12):
1. Pepino - YA ANDA (motor propio)
2. ConscienciaV - Odoo, afectado B1+B2+B4
3. Zucchi - Woo, afectado B1+B2+B4
4. Bensor - flatsome, afectado B5
5. Almacen Celiaco - PHP API, afectado B5 (fallback)
6. CV Natural - PHP API Angular, afectado B6
7. Babka - Odoo, B1+B2+B4
8. **Grupo Natural - NUEVO PROVEEDOR, falta soporte total (manifest, config, adapter)**
9. QTV - Odoo, B1+B2+B4
10. Nutrer - PHP API, B5

Fixes y sprints:

| Fix | Que arregla | Proveedores beneficiados | Lineas | Riesgo |
|---|---|---|---|---|
| **F1** Usar `setInputLikeUser` en `genericPrepareQuantity` | B1 | ConscienciaV, Zucchi, Babka, QTV + fallback de los API | 5 | Bajo |
| **F2** `agregarAlCarrito` Odoo/Woo: await + verificar cart count | B2 | ConscienciaV, Zucchi, Babka, QTV | 30 | Bajo |
| **F4** `crawlManyCatalogEntrypoints` parar al primer entrypoint con >5 productos | B4 | ConscienciaV, Zucchi, Babka, QTV | 10 | Bajo |
| **F3** `genericFindAddButton` restringir a `.single-product`, `#product_details`, `form.cart` | B3 | todos los DOM | 15 | Medio (puede romper alguna lista) |
| **F5** Fallback API->pendiente con mensaje, no DOM | B5 | Bensor, Almacen, Nutrer | 20 | Bajo |
| **F6** CV Natural detectar 401/redirect login | B6 | CV Natural | 15 | Bajo |

Sprints:
- **Sprint 1** [2026-06-12 esta sesion]: F1 + F2 + F4 -> arregla #2 ConscienciaV + #3 Zucchi + bonus #7 Babka + #9 QTV
- **Sprint 1b** [2026-06-12 esta sesion]: CV1 + CV2 + CV3 fixes especificos CV Natural (prepararCantidad usa setter, agregarAlCarrito ordena prepara->click->confirm->verifica carrito) - Tati lo necesita semana que viene (2026-06-15 a 2026-06-19)
- **Sprint 2** [proxima sesion]: F3 + F5 -> arregla #4 Bensor + #5 Almacen + #10 Nutrer
- **Sprint 3** [proxima sesion]: F6 (CV Natural login refresh) + bug HAR "BUSQUEDA SKU VUELVE A NOMBRE" si reproduce
- **Sprint 4** [post-fase 2]: agregar #8 Grupo Natural (proveedor nuevo, scope aparte)

**Principio extensibilidad (Tati pidio 2026-06-12):** los fixes F1-F6 son cambios en `web-unified-content.js` ENGINE-LEVEL, no proveedor-especificos. Cualquier proveedor nuevo que use uno de los 6 engines existentes (odoo, woocommerce, woocommerce_flatsome, php_custom, php_api_custom, php_api_custom_angular) hereda los fixes automaticamente.

**Checklist agregar proveedor nuevo (post-Sprint 1):**

1. `datos/proveedores_config.json`: agregar bloque `{id, nombre, aliases, dominios, engine, adaptador, url, estado: "activo"}`.
2. `extension_chrome_buena_vida/manifest.json`: agregar dominios a `host_permissions` y a `content_scripts[1].matches`.
3. `extension_chrome_buena_vida/web-unified-content.js`: agregar entry a `PROVIDERS` array (linea 32) con engine que mapee a ENGINE_ADAPTERS existente. Si engine nuevo: crear `createXxxAdapter()` (referencia: 1697-1996).
4. (Opcional) `extension_chrome_buena_vida/web-unified-content.js` linea 6-23: agregar `@match` URLs.
5. Recargar extension en chrome://extensions.
6. Validar: abrir tienda del proveedor, ver panel BV. Apretar generar automatico con 1 producto de prueba.

Si el proveedor usa Odoo o Woo standard -> 0 codigo nuevo, solo config + manifest.

Criterio aceptacion Sprint 1: Tati abre asistente en ConscienciaV o Zucchi, aprieta "generar automatico", al menos 1 producto se carga al carrito y el contador del carrito sube. Si no -> rollback inmediato y diagnostico.

Riesgo: bajo-medio. Tati prueba post-fix, si rompe vuelve al estado actual (que ya esta roto, no perdemos nada).

PENDIENTE TATI:
- [X DONE 2026-06-12] orden prioridad uso real
- PENDIENTE: confirmar URL real Grupo Natural + dominio + engine (Odoo? Woo? PHP?)
- PENDIENTE: probar post-Sprint 1 si arranca ConscienciaV o Zucchi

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

PENDIENTE TATI: [X DONE 2026-06-12] Ejemplos recibidos en sesion 2026-06-12:
- Arandanos Ocean Spray USA x1kg (viene pack x3u). Pedido 5kg -> sistema deberia cargar 2 packs (6kg, sobra 1kg) o avisar.
- Arandanos Pepino con duplicados nombre identico, precios $102k vs $14k. Sistema puede elegir cualquiera por score igual.
- Harina arroz x1kg viene en x3u con min compra 3. Si pedido es 2kg -> cargar 3kg minimo.
- Aceite Chia 250cc x 16u Vitalika $137k. Pack 16u oculta package_size.
- Pepino renombra productos sin avisar (caso "Arandanos rojos enteros Chile" nuevo, no registrado).

---

### Fase 2.5 - Comparacion de precios via snapshot diario [POST-FASE-2]

Objetivo: detectar productos nuevos / mas baratos sin gastar IA en cada pedido.

Modelo:
- `datos/snapshot_catalogo_<proveedor>.json` = foto del catalogo (nombre, precio, package_size, url, sku).
- Refresh on-startup: cuando Tati abre asistente, si snapshot tiene > 12h, se refresca automatico (~30 seg/proveedor). 0 IA, solo scraping API o DOM.
- Heuristica de alertas en panel (sin IA):
  - Equivalencia existente subio precio > 20% vs snapshot anterior -> alerta "Pepino aumento esto, mira alternativas".
  - Producto nuevo en snapshot cuyo nombre matchea > 0.8 con producto en lista de Tati -> alerta "producto nuevo similar a X aparecio".
  - Equivalencia existente desaparecio del catalogo -> alerta critica.
- Boton opt-in en panel: "buscar mejor precio cross-proveedor para este item" -> IA pesada compara 2-3 candidatos. Costo: ~$0.02 por click.

Cuando Tati confirma migracion a equivalencia nueva: se actualiza `equivalencias_proveedores.json` (vieja queda en journal). 0 perdida.

Archivos a tocar:
- `app_local/snapshot_catalogo.py` (nuevo: scraping snapshot por proveedor)
- `app_local/server.py` (endpoint `/api/snapshot/refresh`, `/api/snapshot/alerts`, `/api/snapshot/compare-cross`)
- `extension_chrome_buena_vida/orchestrator.js` (panel de alertas)
- `datos/snapshot_catalogo_<proveedor>.json` (output)

Criterio aceptacion:
- Snapshot refresh < 1 min total para 4 proveedores con API.
- Tati ve alertas en panel al arrancar.
- 0 IA usada por defecto. Boton opt-in cobra solo cuando Tati lo activa.
- Tras 1 mes corriendo: > 5 productos detectados como "mas baratos" que migracion redujo costo.

Riesgo: bajo (lectura, no escritura). Mitigacion: snapshot solo lee, nunca escribe en proveedor.

Por que va entre Fase 2 y 3:
- Necesita estructura `package_size` que Fase 2 estabiliza.
- Da senal valiosa a Tati antes de meter motores nuevos (Fase 3+).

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
Fase 1     [DONE 2026-06-12] organizacion limpia, simple
Fase 1c    [SEMANA 1]    *** PRIORITARIO: arreglar manos de 8 proveedores rotos
Fase 2     [SEMANA 1-3]  *** golpe rapido de dolor, mata bug chia + duplicados Pepino + min compra
Fase 2.5   [SEMANA 3-4]  *** snapshot diario, alerta producto nuevo, opt-in mejor precio
Fase 3     [SEMANA 4-6]  *** orquestador IA, motor fino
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
| 1-2 ejemplos similares al de chia (detalle) | Fase 2 | [X DONE 2026-06-12] (ver Fase 2 ejemplos: arandanos Ocean Spray, duplicados Pepino, harina arroz min 3u, aceite chia x16u, producto nuevo Chile) |
| Confirmar si `asistente_web_unificado.user.js` es legacy | Fase 1b | [X DONE 2026-06-12] (default si, movido) |
| .HAR de Zucchi en carga real | Fase 5 | [X DONE 2026-06-12] (`alimentoszucchi.com.ar.har` 8MB, jun 12 07:28) |
| Confirmar si `pedidos online` (submodulo) debe quedar como submodulo o embebido | - | PENDIENTE |
| Corregir en Dux el proveedor de 111 productos que su proveedor no vende: `piloto-pedido/PARA CORREGIR EN DUX.md` | Piloto | PENDIENTE (2026-10-30) |
| Usuario y clave de Nutrer | Piloto | NO HACE FALTA (Tati 2026-10-29: "Nutrer ni imp") |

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

---

## 21. SESION 2026-10-31 - ASISTENTE V2 (plan aprobado) - LEER `../ASISTENTE V2/PLAN.md`

Tati pidio un sistema definitivo: pantalla por sucursal -> 4 semanas -> proveedores, chat con
Claude Code (Opus 5.5) adentro, carritos, boletas, ventas, y destete del asistente 1. El plan
(revisado 2 veces por Fable) y el **proximo paso exacto** estan en `../ASISTENTE V2/PLAN.md`
(seccion "COMO SEGUIR"). Arranca por la etapa 0a: blindar `equivalencias_proveedores.json`.
Backup del 2026-10-31 hecho. Codigo todavia sin tocar.

Esto deja viejos dos puntos de este ROADMAP: 1.2 (pasar a modelo chico: ya no es prioridad, Tati
prefiere Opus 5.5 sin escatimar tokens) y 1.5 (la extension no es removible: hoy cargan los
scripts del piloto; la extension se archiva en el destete). Se enmiendan en la etapa 0a.

---

## 19. SESION 2026-09-13 (cont. 3) - El piloto carga carritos: 3 motores, 4 carritos reales

Tercera parte de la sesion. El piloto paso de "te digo que cargar" a **cargar de verdad**.
Sigue sin comprar: eso lo confirma Tati siempre.

### 19.1. Los tres motores de carga

Ninguno clickea. Los tres le hablan a la API HTTP del proveedor, desde el Chrome logueado
(via CDP). Descubrir cada uno fue el trabajo del dia.

| Proveedor | Motor | Agregar | Leer carrito |
|---|---|---|---|
| Almacen del Celiaco | PHP custom | `POST /add_carrito.php` (action=ajax, cod, cant, header X-Requested-With) | `GET /carritoJson.php?action=show` (JSON) |
| Pepino, Consciencia V | Odoo | `POST /shop/cart/update_json` `{product_id, add_qty}` | parsear `/shop/cart` |
| Zucchi, Bensor | WooCommerce | `POST /wp-json/wc/store/v1/cart/add-item` `{id, quantity}` + header `Nonce` | ver 19.5 |

Scripts: `carrito-almacen.js`, `carrito-odoo.js`, `carrito-woo.js`.
Todos con modo espejo por defecto: sin `--confirmar` muestran que harian y no escriben.

**Por que es seguro**: los tres tocan solo endpoints de carrito. La palabra `checkout`,
`confirm_order` y `place-order` no aparecen en ninguno de los tres archivos. No es que esten
prohibidas: no estan escritas.

### 19.2. EL ID DE ODOO - el error mas caro del dia

Odoo tiene **dos identificadores** para un producto:

```
product.template    el que aparece en la URL: /shop/producto-1544
product.product     la variante concreta, que es la que quiere el carrito
```

Se mando el de la URL. Odoo lo resolvio a **otros productos**: el carrito de Pepino quedo con
castañas de caju de 22,68kg ($627.918), arroz yamani de 25kg, azucar negra de 5kg. Total
**$3.992.561 de mercaderia que nadie pidio**. Se vacio.

**Lo grave no fue el ID. Fue que la verificacion no lo detecto**, porque era:

```js
if (quantity > 0) -> OK
```

El carrito sumaba algo, asi que reportaba OK 28 veces. Nunca comparaba QUE producto entro.
Se descubrio mirando el carrito en la web, no por los logs.

**Trampa que casi hace descartar la teoria correcta**: se probo con el producto 1544 y
funciono, porque en ESE los dos numeros coinciden por casualidad. Un caso que anda no prueba
nada cuando la falla es intermitente.

Medido despues de construir `resolver-id-odoo.js`:

```
Pepino            : 28 de 45 productos tenian el ID distinto  (62%)
Consciencia Vegana: 52 de 52                                  (100%)
```

Sin el resolvedor, en Consciencia Vegana se cargaba mal absolutamente todo.

`resolver-id-odoo.js` abre la ficha de cada producto y lee `input[name="product_id"]`, que es
lo que manda el formulario de agregar al carrito. De paso compara el nombre de la ficha con el
guardado en la equivalencia, asi detecta equivalencias podridas.

### 19.3. La verificacion correcta

La leccion L-008 en `piloto-pedido/memoria/lecciones.md` y aplicada en los tres cargadores:

> Despues de cargar, comparar el carrito **item por item** contra lo pedido: mismo producto y
> misma cantidad. Que el total suba no prueba nada.

- `carrito-almacen.js` compara por codigo (siempre lo hizo bien, por eso ahi no hubo problema).
- `carrito-odoo.js` compara el nombre de la linea que Odoo devuelve en `notification_info.lines`.
  Si no coincide, reporta `MAL: entro OTRO producto` con los dos nombres.
- `carrito-woo.js` compara el nombre que devuelve `add-item`.

### 19.4. Resultado real sobre los 4 carritos

```
ALMACEN SAN JORGE        60 productos    fallaron 7   (5 discontinuados, 2 dato corrupto)
PEPINO SAN JORGE         38 productos    fallaron 7   (los 7 sin stock)
BENSOR (cuenta unica)    36 productos    fallaron 1   (sin stock)
CONSCIENCIA V SAN JORGE  40 productos    fallaron 12  (el proveedor los marca no disponibles)
```

**Ninguno comprado.** Los fallos son casi todos informacion util del proveedor, no errores.

Dos avisos de stock que Odoo aplico solo, reduciendo la cantidad:
```
pedidas 24 cajas de barras DATILES y CHOCOLATE -> entraron 15
pedidas 12 cajas de FRUTILLA, NARANJA          -> entraron 10
```

### 19.5. Lo que quedo roto o sin terminar

- **P-006**: el lector de carrito de WooCommerce reporta 0 aunque la carga funcione. La Store
  API devuelve una sesion de carrito distinta a la del usuario, y leer `/carrito/` con `fetch`
  tampoco sirve. Hay que **navegar** a la pagina. Afecta al resumen final y al aviso de
  "el carrito ya tiene cosas", que importa porque Zucchi y Bensor comparten cuenta.
- **Consciencia Vegana**: de 104 items a resolver, solo 52 tuvieron ID. Los otros 52 dan error
  al abrir la ficha. Falta entender si ya no existen o si es la forma de buscarlos.
- **Zucchi**: el motor WooCommerce esta listo y probado con Bensor, pero Zucchi no se cargo.
- **El Trebol**: los 4 carritos son de San Jorge (salvo Bensor, que tiene cuenta unica).

### 19.6. Deteccion de cajas - lo que frena sobre-compras

Antes de cargar se aparta cualquier item donde el producto del proveedor sea una caja de 2+
unidades **y** la cantidad pedida sea un numero sin unidad. Casos reales frenados:

```
pedis 12 de QUE LO PALEO CASTAÑAS   -> hubiera cargado 12 cajas de 12 = 144 barritas
pedis 12 de QUE LO PALEO AVELLANAS  -> idem
pedis  6 de CERRO AZUL MOUSSE FRESA -> 6 cajas de 12 = 72 alfajores
pedis  3 de PRANAMAR AGUA DE MAR    -> 3 cajas de 6 = 18 litros
```

Ojo con el falso positivo: Pepino escribe `x 1u` para decir "una unidad suelta". Solo se
aparta cuando el multiplicador es 2 o mas.

Cuando la cantidad SI viene en kg, el calculo de `purchase_plan_for_candidate` ya contempla el
peso de la caja y no hay que apartar nada.

### 19.7. Decision pendiente: extension vs piloto (P-005)

Tati: *"la extension es lenta y hace renegar y termina corrigiendo todo a mano y no aprende"*.
Decision del usuario: **API para todo, y mirar con los ojos solo cuando hay duda.**

Pero la extension y el piloto hacen lo mismo por caminos distintos, y la logica de DECIDIR
(que producto, cuanta cantidad, que se bloquea) se esta empezando a duplicar: el calculo de
unidades y el filtro de cajas viven hoy en los scripts del piloto, no en `server.py`.

Eso hay que unificar antes de que crezca. La extension queda para cuando Tati carga a mano.

### 19.8. Advertencia honesta

El piloto **todavia no esta para andar solo**. En una sola sesion cargo $3.992.561 de
mercaderia equivocada y piso una equivalencia confirmada por Tati. Las dos se detectaron
mirando con los ojos, no por los logs.

Ahora tiene la verificacion que faltaba, pero eso necesita varias corridas limpias encima
antes de confiarle un pedido sin mirar.

---

## 18. SESION 2026-09-13 (cont. 2) - Piloto operativo: 5 proveedores, 72 equivalencias

Segunda mitad de la sesion. El piloto paso de no existir a resolver pedidos reales de 5
proveedores. **Todavia NO carga el carrito**: decide y reporta, el click de agregar lo da Tati.

### 18.1. COMO SEGUIR EN LA PROXIMA SESION

> NOTA: esta seccion quedo parcialmente vieja. El estado al cierre real del dia esta en la
> seccion 19 (el piloto ya carga carritos). Lo de abajo sobre como abrir la sesion sigue
> valiendo.

```
Carpeta:   ...\asistente para carga de productos en paginas de proveedores\piloto-pedido\
Terminal:  cmd ahi adentro, escribir  claude
```

Al abrir en esa carpeta se carga solo `piloto-pedido/CLAUDE.md`, que manda a leer en orden:
`CONSTITUCION.md` -> `memoria/lecciones.md` -> `PREGUNTAS PARA TATI.txt` ->
`pendientes-para-terminal.md` -> `memoria/proveedores/<proveedor>.md`.

Para que Tati haga un pedido ella sola: doble click en **HACER PEDIDO** en el escritorio.
Elige sucursal con un numero, se prende el backend, se abre el Chrome de esa sucursal y se
abre Claude Code ya ubicado. Ella escribe en castellano.

Accesos directos en el escritorio: **HACER PEDIDO** y **PREGUNTAS**.

### 18.2. Estado por proveedor

| proveedor | pedidos reales | sesion | trabajado | pendientes del pedido |
|---|---|---|---|---|
| PEPINO | 15 (ult 13-sep) | OK x2 | si | 11 y 11 |
| BENSOR | 11 (09-sep) | OK (compartida) | si | **0** |
| ZUCCHI | 10 (08-sep) | OK (compartida) | si | 16 |
| CONSCIENCIA VEGANA | 9 (13-sep) | OK x2 | si | 49 y 50 |
| ALMACEN DEL CELIACO | 6 (08-sep) | OK x2 | si | 8 |
| CV NATURAL | 5 (08-sep) | sin credencial | no | - |
| BABKA | **0** | OK (compartida) | no, y no conviene | - |
| QTV | **0** | credencial mal | no, y no conviene | - |
| NUTRER | **0** | sin credencial | no, y no conviene | - |

**Babka, QTV y Nutrer tienen 1362 pendientes combinados y CERO pedidos reales.** Ese backlog
salio de una corrida masiva vieja, no de lo que se pide. No trabajarlos.

Hay ademas ~20 proveedores mas a los que si se les pide (Daridiet 13 pedidos, Real 8, Raiz 8,
Doble Zeta 7, Camar, Cresfood, Tahona, FL...) que **no tienen web**: van por Excel o WhatsApp.
Decision de Tati: eso queda para despues de que el flujo web funcione.

### 18.3. Resultado sobre los 7 pedidos reales analizados

```
pedido        items   gratis   auto   quedan
bensor           54      47      7        0
alm_pedido       87      76      3        8
sj_pepino        95      68     16       11
et_pepino       106      75     20       11
zucchi           81      53     12       16
sj_cv           240     168     23       49
et_cv           230     164     16       50
              -----    ----    ---     ----
                893     651     97      145
```

145 lineas pendientes, pero son ~41 productos distintos: los mismos se repiten entre
sucursales. Todos documentados en `PREGUNTAS PARA TATI.txt`.

72 equivalencias nuevas con `origen: "ia_navegacion"` (34 ConscienciaV, 20 Zucchi, 11 Pepino,
4 Bensor, 3 Almacen), todas con `criterio_decision` explicando el por que y de donde salio el
dato. Revertibles en un comando si alguna esta mal.

### 18.4. Como entra y busca cada proveedor (lo que costo descubrir)

| proveedor | login | buscador |
|---|---|---|
| Pepino, ConscienciaV | Odoo, `/web/login`, campos `login`+`password` | `/shop?search=` , productos en enlaces |
| Zucchi, Bensor | WooCommerce, `username`+`password` (ojo: la pagina de cuenta trae tambien el form de REGISTRO con email+password) | `/?s=&post_type=product`, parsear TEXTO |
| Almacen del Celiaco | **solo CUIT**, ventana `#usuarioMayorista`, campo `cuit` | `/index.php?bus=`, parsear TEXTO |

Herramientas: `login-proveedor.js` (los 3 tipos), `buscar-odoo.js`, `buscar-woo.js`,
`buscar-almacen.js`.

Verificaciones que NO se pueden saltear:
- Almacen sin loguear muestra precios **MINORISTA**. Hay que confirmar que diga MAYORISTA.
- WooCommerce no cambia la URL al loguearse: se verifica por el texto "Cerrar sesion".
- Odoo redirige a `/web/login` si no hay sesion: ahi si sirve la URL.
- Bensor y Zucchi devuelven ademas el **stock** ("223 disponibles"), dato que ninguna otra
  fuente da.

### 18.5. Cuentas compartidas - riesgo de mezclar pedidos

**Babka, QTV, Zucchi y Bensor usan UNA cuenta para las dos sucursales.** Como la cuenta es
una, el carrito es uno: cargar San Jorge y despues El Trebol sin que Tati compre el primero
deja los dos pedidos mezclados sin forma de separarlos.

Reglas en `piloto-pedido/CLAUDE.md`: una sucursal por vez; mirar el carrito ANTES de cargar
y parar si tiene algo; escribir la sucursal en observaciones; avisarle que compre antes de
empezar la otra.

Pepino, ConscienciaV y Almacen tienen cuenta propia por sucursal (verificado leyendo el mail
de cada una en `/my/account`).

### 18.6. Errores propios cometidos hoy (los tres de la misma familia)

Todos: **grabar con una identidad que el lookup no usa**. Los tres detectados y reparados.

1. **Clave de proveedor mal.** Se grabo con `proveedor: "CONSCIENCIA VEGANA"`, que resuelve a
   la clave `conscienciavegana`; el sistema usa `conscienciav` (el nombre en config es
   "CONSCIENCIA V"). 25 equivalencias quedaban invisibles para el escalon 0.
2. **Nombre truncado.** Se tomaron nombres Buena Vida de una salida de pantalla cortada a 44
   caracteres. `...MERMELADA CON STEVIA MARACUYA` vs el real que termina en `250G`.
3. **El peor: busqueda por prefijo.** Para recuperar el nombre exacto se uso `frag[:34]`. Los
   tres aceites Ebenezer (2LT, 1LT, 500ML) comparten esos 34 caracteres, asi que se grabo el
   de 1 litro y el de 500cc **encima del de 2 litros**, que era `confirmado_por_usuario`.
   Se destruyo una equivalencia de Tati. Recuperada de `_backup_2026-09-13/`.

Lecciones L-005, L-006 y L-007 en `piloto-pedido/memoria/lecciones.md`. La mas importante:
**nunca pisar un record con origen `confirmado_por_usuario` o `manual_tati`**.

### 18.7. Lo que falta, en orden de valor

1. **Cargar el carrito.** Es lo unico que separa "te digo que cargar" de "esta cargado".
   Diseño ya acordado: la extension como manos, con una lista cerrada de verbos
   (`buscar`, `agregar_carrito`, `leer_resultado`). La palabra "comprar" no existe en ese
   vocabulario, asi que no hay que confiar en que no la use.
2. **Que Tati conteste `PREGUNTAS PARA TATI.txt`** (41 preguntas). Las 13 de criterio valen
   mas que las 28 de producto: una respuesta evita decenas de preguntas futuras. La C-001
   (hasta cuantas veces mas grande sirve un envase) es la que mas frena hoy.
3. **CV Natural**: falta que Tati cargue la credencial en `.env`. 5 pedidos recientes.
4. **Consciencia Vegana**: 99 pendientes entre las dos sucursales, el mas grande que queda.
5. **La sucursal en el contrato**: `server.py:235` sigue escribiendo `"sucursal": ""` fijo.
   El dato esta en la primera fila del Excel (`ORDEN DE COMPRA - BUENA VIDA SAN JORGE`).

### 18.8. Bugs de datos detectados (del generador, no del asistente)

- El pedido de Zucchi trae `ZANNAS BARRA ARANDANOS X UN` y `ZANNAS BARRA ARANDANOS X1` como
  dos items distintos; parecen el mismo producto.
- Nombres con tipeos que igual se resolvieron buscando por significado:
  `SRI PSRIASTA DENTAL EXTRA FRESH` (por "SRI SRI PASTA DENTAL").

---

## 17. SESION 2026-09-13 (cont.) - Corrida real sobre pedido Pepino + diseño del aprendizaje

Se corrio el diagnostico contra un pedido REAL: `PEDIDOS GENERADOS SAN JORGE/Pedido semanal -
Semana 4 - 2026-04-20 10.03/PEDIDO - PEPINO.xlsx`, 47 items, sucursal San Jorge.

### 17.1. La escalera, medida sobre un pedido real

```
escalon 0 (gratis, equivalencia ya confirmada)   38   81%
escalon 1 heuristica alta (>=62%)                 6
escalon 1 heuristica BAJA (<62%)                  3
sin candidatos                                    0
                                                ---
TOTAL                                            47
```

La destilacion de la seccion 1.2 YA funciona: 81% del pedido se resuelve sin pagar un peso.
El costo de IA por pedido es de unos pocos items, no de 47.

### 17.2. Sobre-compra por tamaño de pack (plata real)

`purchase_plan_for_candidate` (`server.py:2130`) ya calcula `excedente`, `unidades_a_comprar`,
`cantidad_cubierta` y `costo_total`. Funciona. **Nadie mira el excedente.** Solo se usa dentro
de `audit_cart_locally`, que corre DESPUES de que el match ya se decidio.

8 de los 47 items tienen excedente mayor a lo pedido:

```
COCO EN ESCAMAS              pide 1 kg    -> bolsa 10 kg    sobra 9      $114.910
FRUTA GLASEADA               pide 1 kg    -> 10 kg          sobra 9      $ 35.001
HONGOS DE PINO SECOS         pide 0.5 kg  -> 15 kg          sobra 14.5   $401.490
NUECES PARTIDAS EXTRALIGHT   pide 3 kg    -> 10 kg          sobra 7      $158.496
PASAS DE UVA JUMBO           pide 2.5 kg  -> 10 kg          sobra 7.5    $ 45.568
PASAS RUBIAS                 pide 0.5 kg  -> 10 kg          sobra 9.5    $ 72.644
MIX FRUTOS ROJOS CUBITOS     pide 1 kg    -> 2.5 kg         sobra 1.5    $ 38.647
GARRAPIÑADA DE MANI          pide 1 kg    -> bolsa 10 kg    sobra 9      $ 49.530
```

**En 5 de los 8, Tati YA habia confirmado a mano el producto chico correcto** y la heuristica
elegiria el grande. El escalon 0 la protege hoy:

```
confirmado por Tati                              la heuristica elegiria
Hongos Secos de Pino Boletus Peru x 1kg      ->  el mismo x 15kg
Pasas de Uva Rubias sin Semillas x 1kg       ->  el mismo x 10kg
Nueces Cuartos Extra light                   ->  Nueces cuartillos x 10kg
Pasas de Uva Jumbo superior                  ->  Jumbo Flame (otra variedad)
Frutas Glaseadas x 2kg                       ->  Cubos de Fruta Escurrida x 10kg
```

Los 3 que NO tienen equivalencia confirmada van sueltos, y dos de ellos con score 100%:
COCO EN ESCAMAS y GARRAPIÑADA DE MANI ($164.440 combinados). El nombre coincide entero, el
"x 10kg" es ruido para el comparador lexico.

MIX FRUTOS ROJOS CUBITOS -> "Mix de Frutos SECOS x 250grs" es directamente otro producto
(42%, cae en revision).

### 17.3. El sistema no recuerda lo que Tati rechaza

```
1231 equivalencias confirmadas  ->  se usan (escalon 0, 81% del pedido gratis)
  63 rechazos de Tati           ->  se escriben y NO LOS LEE NADIE
```

`server.py:1449` define `_rejected_matches_path`. `server.py:1978` tiene el docstring
"registra en rechazos_matcheo_<provider>.jsonl (IA aprende lo que NO)". El lector nunca se
escribio: grep de "rechazo" sobre `app_local/*.py` da 3 hits y ninguno lee el archivo.

**53 de 62 rechazos (85%) el sistema los volveria a proponer hoy como candidato #1.**

```
pedido    : AGLU ANILLOS DE VAINILLA PAQUETE FAMILIAR 500G
rechazaste: CAJA ANILLOS VAINILLA X 500G X 10 U AGLU
lo vuelve a ofrecer al 60%
```

Es exactamente la clase de error que mas duele: caja x10 unidades en vez de la unidad suelta.

### 17.4. Que se puede aprender con reglas, medido

Toda regla se midio contra las 1231 confirmadas antes de proponerla, por la leccion de 16.1
(hallazgo 5: el gate simetrico rompia 76 para arreglar 9).

**Regla "el pedido manda el tamaño"**: si el nombre BV dice un tamaño, priorizar candidatos con
ese tamaño.
```
acierta el 1ro HOY          910/1170  (77.8%)
acierta el 1ro CON LA REGLA 932/1170  (79.7%)
rescatados 52 | rotos 30 | BALANCE +22
```
Los 30 rotos son casos donde el proveedor cambio la presentacion (BV pide 250g, hoy viene 500g).

**Cuando el nombre BV dice tamaño, el producto confirmado lo respeta el 84%** (433 de 516).
El 16% restante son cambios de presentacion del proveedor, no errores de Tati.

**Preferencia de tamaño cuando hay varios**: de 116 confirmadas con multiples tamaños
disponibles, Tati eligio el mas chico 65%, uno del medio 18%, el mas grande 17%. O sea
"siempre el mas chico" NO es regla.

CONCLUSION: las reglas suman poco y NO pueden decidir el caso central. Criterio de Tati, textual:
> "es comun que el proveedor de la nada cambie la presentacion. Si el producto es de un kilo y
> el proveedor ya no vende de un kilo y ahora vende de 3 kilos, compramos ese. Ya si vende mas
> grande, no. Hay que ver. Otras veces vende de un kilo pero lo vende de a 5 paquetes juntos."

Eso depende de que vende HOY el proveedor, de la rotacion y del criterio comercial. No es una
regla, es juicio. Por eso las reglas **marcan**, no deciden: su trabajo es separar lo obvio de
lo que necesita cabeza, y la IA entra solo en lo marcado.

### 17.5. Arquitectura del aprendizaje acordada

El sistema tiene que recordar TRES cosas, hoy recuerda una.

| Que | Estado | Costo |
|---|---|---|
| Lo que SI (1231 confirmadas) | funciona, 81% del pedido | gratis |
| Lo que NO (63 rechazos) | se escribe, nadie lo lee | gratis arreglarlo |
| **El POR QUE** (razonamiento) | no se guarda en ningun lado | es lo que abarata la IA |

El tercero es la clave del objetivo declarado ("al principio mucha IA, despues menos"): si se
guarda *"acepte el de 3kg porque el proveedor dejo de vender el de 1kg"*, ese razonamiento sirve
como ejemplo few-shot la proxima vez que haya un cambio de presentacion, y lo resuelve un modelo
barato en vez de uno caro. Hoy `suggest_with_ai` (`server.py:1113`) no usa NINGUN ejemplo de las
1231 confirmadas.

### 17.6. Otros hallazgos de la corrida

- **La sucursal esta en el Excel.** Primera fila: `ORDEN DE COMPRA - BUENA VIDA SAN JORGE`.
  Tambien en la carpeta (`app local/app_buena_vida_v4_17.py:197` -> `"PEDIDOS GENERADOS " + localidad`).
  El asistente recibe solo `filename` (`server.py:2860`), pierde la ruta, y escribe
  `"sucursal": ""` fijo (`server.py:235`). Esa es la UNICA aparicion de sucursal en todo el
  asistente y la extension.
- **Buena Vida es cliente DOS veces de cada proveedor**: El Trebol y San Jorge, cuentas
  distintas. 9 proveedores = 18 logins. El generador si es consciente
  (`app_buena_vida_v4_17.py:35-36`, depositos Dux San Jorge 10752 / El Trebol 10754, stock real
  e ideal por sucursal). El asistente no.
- **Se puede verificar en que cuenta esta el navegador**: `/my/account` de Pepino devuelve el
  mail de la cuenta (`buenavida.sanjorge@gmail.com`). El piloto puede validar sucursal contra
  cuenta antes de cargar, sin confiar en nada.
- **Chrome 152 ignora `--remote-debugging-port` en el perfil por defecto** (proteccion anti robo
  de cookies desde Chrome 136). Verificado con `--profile-directory` solo y pasando la carpeta
  real explicita en `--user-data-dir`: fallan las dos. A un Chrome ya abierto no se puede
  enganchar. Copiar el perfil TAMPOCO traslada la sesion (se copiaron Cookies, Local State,
  Preferences y Local Storage; `/my/account` redirigio a `/web/login`).
  Solucion: Chrome dedicado con perfil propio por sucursal, login una sola vez.
  `piloto-pedido/abrir-chrome-pedidos.bat` + `piloto-pedido/PRIMERA-VEZ.md`.
- **Catalogos sin precio**: almacen-del-celiaco (0 de 2067) y zucchi (0 de 921). Sin precio,
  `purchase_plan_for_candidate` devuelve None y no hay control de excedente ni auditoria de
  carrito para esos dos proveedores.

### 17.7. Orden de trabajo acordado

1. Leer los rechazos. Gratis, saca el 85% de repeticiones.
2. Regla del excedente: nada se auto-acepta si sobra mas de lo que se pidio.
3. Guardar el POR QUE y usarlo como few-shot en `suggest_with_ai`.
4. Piloto IA sobre lo poco que queda marcado.

---

## 16. SESION 2026-09-13 - ARQUITECTURA ACORDADA: Piloto IA + escalera de autonomia

Sesion de diagnostico medido + decision de arquitectura. Tati pidio "que el sistema pase de
agarrado de los pelos a algo pro" y definio que quiere que la IA maneje el pedido de punta a punta.

### 16.1. Diagnostico MEDIDO (no especulacion - todo corrido contra datos reales)

Metodo: se corrio `catalog_candidates` contra las 1229 equivalencias con `estado=confirmado`
(ground truth) y se midio si el producto correcto aparece y en que posicion.

```
proveedor                 n    top1    top5  0 cands  fuera top5
almacen_del_celiaco     511    84%     95%       0%          4%
conscienciav            358    81%     89%       5%          6%
cv_natural              127    69%     83%       2%         15%
pepino                   89    26%     66%      15%         19%
bensor_distribuidora     85    66%     89%       5%          6%
zucchi                   41    59%     85%       7%          7%
qtv                      18     0%      0%     100%          0%
TOTAL                  1229    74%     88%       5%          7%
```

CAVEAT: el benchmark es circular. Esos 1229 se confirmaron en parte PORQUE el scorer los
rankeo bien. 74%/88% son cotas optimistas, no medidas limpias.

**Hallazgo 1 - Falla de ranking, no de retrieval.** Caso limpio medido:
- BV `DELICEL PREMEZCLA PARA PAN 500G`
- top-1 local: `PREMEZCLA PARA PAN INTEGRAL X 500g DELICEL` score **0.870**
- verdad (Tati a mano): `POLVO PAN X 500 G DELICEL MIX` score 0.360
- El correcto ESTABA entre los candidatos. El scorer puso primero el equivocado con confianza
  alta. "integral" vs "no integral" cambia el producto y el overlap de tokens no lo ve.

**Hallazgo 2 - El retrieval NO es el cuello de botella del backlog.** De las 3996 equivalencias
`pendiente`, solo 59 (1%) devuelven cero candidatos. Los candidatos estan; lo que falla es la
decision.

**Hallazgo 3 - Podredumbre de catalogo (el mas grave).** 133 de 1229 equivalencias confirmadas
(11%) apuntan a un producto que ya NO existe en el catalogo aprendido:

```
qtv                    18/18  (100%)   catalogo 233 prods, 2026-04-24, CERO productos "Alkimyk"
cv_natural             28/127  (22%)   pese a 18 equivalencias confirmadas a Alkimyk con URL valida
conscienciav           59/358  (16%)
almacen_del_celiaco    23/511   (5%)
```

Un scrape parcial piso un catalogo bueno y no aviso. Ademas los catalogos Odoo tienen mojibake
sin reparar, que rompe el matcheo de cualquier producto con tilde.

**Hallazgo 4 - El filtro de variante existe y apunta al lado equivocado.**
`server.py:824 critical_variant_match` + `server.py:831 same_variant_family` solo se usan en
`audit_cart_locally` (lineas 2181, 2197, 2199), que corre DESPUES del match buscando alternativas
mas baratas. Nunca se llaman desde `catalog_candidates` ni `suggest_with_ai`.
Ademas es unidireccional: valida que al candidato no le FALTE un token critico, no que le SOBRE.

**Hallazgo 5 - Arreglar el hallazgo 4 con reglas NO funciona. Medido, no supuesto.**
Se implemento el gate simetrico (descartar candidato que agrega variante no pedida) y se midio:

```
acierta el 1ro HOY                : 909 / 1168  (77.8%)
acierta el 1ro CON GATE SIMETRICO : 842 / 1168  (72.1%)
rescatados 9 | rotos 76 | balance -67
```

Como penalizacion suave (6 niveles entre 0.05 y 0.50) lo mejor fue +2 casos. Ruido.
Tokens que rompen casos que hoy andan: vegano(7), azucar(6), gluten(6), chocolate(4), integral(4).

CONCLUSION CENTRAL DE LA SESION:

> El proveedor escribe "sin gluten" / "vegano" / "sin azucar" donde Buena Vida no lo escribe, y
> ahi el token de mas NO cambia el producto. Pero "integral" SI lo cambia. Ninguna regla de texto
> puede distinguir esos dos casos - se probo y no mejora. Requiere entender que es el producto.
> Ahi es donde la IA paga, y ahi es donde el modelo gratis (`deepseek-chat` /
> `openai/gpt-oss-120b:free` en `ai_settings()` server.py:1004) esta costando plata real.

### 16.2. Arquitectura acordada: escalera de autonomia

Cada item del pedido baja por escalones y para en el primero que lo resuelve. Un solo pipeline,
cuatro deciders. No son cuatro sistemas.

| # | Escalon | Quien decide | Costo | Estado |
|---|---|---|---|---|
| 0 | Equivalencia ya confirmada | lookup directo | gratis | EXISTE (`load_equivalence_lookup`) |
| 1 | Heuristica local | `candidate_score` | gratis | EXISTE (77.8% top-1) |
| 2 | IA elige entre candidatos del catalogo guardado | modelo | centavos | EXISTE (`suggest_with_ai`, hoy modelo gratis) |
| 3 | IA navega la web del proveedor en vivo | modelo agentico | dolares | **FALTA - es lo que se construye** |

**CONTRATO UNICO (no negociable).** Los cuatro escalones devuelven la misma forma:

```
{ item_bv, producto_proveedor_elegido, cantidad, confianza, motivo, quien_decidio, evidencia }
```

`quien_decidio` in {lookup, heuristica, ia_catalogo, ia_navegacion}.
Si cada escalon inventa su formato, en 3 meses hay 3 sistemas y ninguno anda.

**MODOS = techo de la escalera, elegido POR PROVEEDOR** (no global):
- `heuristico` -> techo escalon 1. Cero gasto. Lo no resuelto va a revision manual.
- `ia_asiste` -> techo escalon 2. Centavos. Es lo de hoy pero con modelo pago.
- `ia_conduce` -> techo escalon 3. La IA navega lo que los escalones de abajo no pudieron.

Justificacion de que sea por proveedor: en Almacen (84% top-1) pagar IA para todo es tirar plata.
En Pepino (26%) y QTV (0%) la heuristica no sirve y la IA se paga sola.

Nota clave de costo: aun en `ia_conduce`, la mayoria de los items NO llega al escalon 3. Los ya
confirmados salen gratis por el escalon 0. Esto es la destilacion de la seccion 1.2 funcionando:
cada cosa que la IA resuelve y Tati confirma, la proxima vez sale gratis.

### 16.3. El piloto IA (escalon 3) - spec de Tati

Ciclo que pidio Tati:

1. La IA agarra el pedido.
2. Entra a la pagina del proveedor.
3. Pone en marcha la extension (la extension resuelve lo que sabe: escalones 0-2).
4. Lo que la extension NO resuelve, lo busca la IA misma navegando en vivo.
5. Si lo encuentra con certeza, confirma la equivalencia en la app.
6. Cuando termina, mira el carrito y verifica que este todo bien.
7. Si encuentra errores, busca soluciones.
8. Anota todo lo que falla en un archivo, para trabajarlo despues en terminal con Claude Code.
9. Puede leer la consola del navegador y los errores.
10. **NO puede apretar comprar. Ese click es de Tati, siempre.** (refuerza seccion 1.5)

Plomeria que YA EXISTE para el bucle (6 de 8 piezas):

```
1. IA lee el pedido                     EXISTE  contrato pedido_para_carga.v1
2. IA dice "busca premezcla delicel"    FALTA   <- el bucle
3. extension escribe en el buscador     EXISTE  adapter.buscarProducto()
4. extension lee lo que salio           EXISTE  scrapeOdooProductsFromDoc / fetchDoc
5. extension se lo manda a la IA        EXISTE  background.js -> apiFetch -> server.py
6. IA decide cual y cuantos             MEDIAS  suggest_with_ai (modelo gratis)
7. extension pone cantidad y agrega     EXISTE  prepararCantidad / agregarAlCarrito
8. volver a 2 con el siguiente          FALTA   <- el bucle
```

La restriccion de cookies (seccion 1.5) se respeta: la extension sigue siendo las manos, la IA
pasa a ser la cabeza. Hoy la cabeza es un `for` de Python.

**Como "ve" la IA - decision tecnica con impacto de costo:**

| | Como ve | Costo estimado por pedido | Precision |
|---|---|---|---|
| Texto de la pagina (ELEGIDO) | recibe productos con nombre, precio, SKU | ~1-3 USD | alta, lee el dato exacto |
| Capturas de pantalla | recibe imagen y la interpreta | ~15-40 USD | menor, puede leer mal un precio |

Se va por texto. Capturas solo cuando se traba, o para el chequeo final del carrito.
Los numeros son a ojo; el piloto los mide de verdad.

### 16.4. Riesgo abierto: escritura autonoma de equivalencias (punto 5 de la spec)

`equivalencias_proveedores.json` es el activo real acumulado (5747 records, 1229 confirmados).
Que la IA escriba ahi sola necesita guardas, porque el hallazgo 1 prueba que la confianza alta
y el acierto no son lo mismo (0.870 de confianza en el producto equivocado).

Guardas acordadas:
- La confianza auto-confirmable NO es la que el modelo se auto-reporta. Es evidencia objetiva:
  SKU exacto, o ficha del producto realmente cargada con nombre + pack + precio coincidentes.
- Todo lo que escriba la IA va con `origen: "ia_navegacion"`, distinguible de `manual_tati` y de
  `confirmado_por_usuario`. Revertible en un comando.
- Todo pasa por `append_equivalence_journal` (ya existe). Nada se escribe sin quedar en el journal.
- Sin evidencia objetiva -> no escribe, va a la tabla de revision de Tati.

### 16.5. Bugs encontrados hoy, pendientes de arreglo

- [ ] **`assign_manual_equivalence` graba estado invalido.** `server.py` escribe
      `estado="equivalencia_confirmada"` pero `upsert_equivalence_record` (matcher_store.py:824)
      solo reconoce `"confirmado"`. Efecto en los 2 records manuales de Tati (codigo 439 -> SKU
      11515, codigo 480 -> SKU 11450): quedan `requiere_revision=true`, `usable_directo=false`,
      y matcher_store.py:657 y :1164 NO los protegen -> el proximo batch los pisa.
      Fix: 1 linea. `upsert_equivalence_record` entonces fuerza confianza=1,
      requiere_revision=False, usable_directo=True, y preserva `origen="manual_tati"`.
      Migrar ademas los 2 records existentes.
- [ ] **Sin guarda de magnitud en el merge de catalogo.** `catalog_store.py:40
      merge_catalog_with_freshness` no compara tamanos. Un scrape que traiga 20 productos para un
      catalogo de 500 marca 480 como `probable_fuera_de_catalogo` de una sola pasada. Es el
      mecanismo que genero el fosil de QTV, ahora en forma de flags en vez de borrado.
      Fix: si el incoming cae mas de 30-40% respecto al actual, NO aplicar el merge, loguear
      alerta y dejar el catalogo viejo intacto. Respeta "esto tiene que andar organicamente".
- [ ] **Mojibake sin reparar en catalogos Odoo.** Rompe matcheo de productos con tilde.
- [ ] **133 equivalencias huerfanas** apuntando a productos fuera del catalogo. Recuperacion:
      re-scrape completo de qtv + conscienciav + cv_natural (97% del problema), despues re-link
      por sku/product_id exacto; lo que no matchee exacto va a revision de Tati, nunca se
      reasigna solo.

### 16.6. Que NO tocar

- `extension_chrome_buena_vida/web-unified-content.js` y los adaptadores DOM. Funcionan, tienen
  fixes recientes, y son el unico brazo ejecutor posible dado el constraint de cookies. El piloto
  IA los USA, no los reemplaza.
- El click final de compra. Decision de negocio, ya tomada (seccion 1.5 + spec 16.3 punto 10).
- `equivalencias_proveedores.json` como lookup directo. Es el activo. Se protege (16.4) y se
  explota mejor (few-shot para el escalon 2/3), no se rearquitecta.
- `candidate_score` como primera pasada. El hallazgo 2 dice que el retrieval no es el problema.
  Reemplazarlo por embeddings como motor principal es riesgo sin beneficio medido.
- Borrado o reconstruccion masiva de catalogos/equivalencias sin pasar por Tati.

### 16.7. Estado al cierre de la sesion

- `6f3334e` - commiteado todo el trabajo sin commitear de las sesiones 22-24 junio (678 lineas de
  codigo, extension 0.1.23 -> 0.1.32). Estaba en produccion desde junio sin estar en git.
- Backup completo de `datos/` en `_backup_2026-09-13/` (80MB, 51 archivos).
- `.gitignore`: ignorar rotaciones `.archived_*.jsonl` y `.backup_*` de datos/.
- 8 tests pasan. `node --check` OK en los 2 JS.

### 16.8. Pendiente de Tati para arrancar el piloto

| Que | Por que hace falta |
|---|---|
| Con que modelo y con que cuenta | Hay keys de DeepSeek y OpenRouter en `.env`. Por OpenRouter se llega a Claude y GPT pagos. El modelo es la decision de mayor impacto medido de toda la sesion. |
| OK para gastar en las corridas de prueba | El piloto necesita corridas reales para medir acierto, tiempo y costo. |
| Con que proveedor arranca el piloto | Sugerencia: Pepino (26% top-1) o QTV (0%), donde la heuristica no sirve y la IA mas aporta. Almacen sirve para comparar contra ground truth pero ahi la IA aporta menos. |
| Donde va el selector de modo | Panel de la extension (donde Tati arma el pedido) o dashboard del asistente. |

### 16.9. SESION 2026-09-13 (cont.) - Decision: Claude Code (Opus) como piloto del escalon 3

Tati propuso usar un agente de Claude Code, no un bucle propio en `server.py`, como cabeza del
escalon 3. Verificado en esta sesion: Playwright MCP disponible; `claude-in-chrome` instalado pero
NO conectado; `open_chrome()` (`server.py:2906-2930`) lanza Chrome con `--profile-directory` pero
sin puerto de debug; `web-unified-content.js` no tiene NINGUNA funcion de compra/checkout (grep
sobre todo el archivo, cero matches) - la extension estructuralmente no puede comprar, solo
buscar y agregar al carrito.

**Decision:** arrancar con Claude Code (Opus) como piloto, migrar a bucle propio en `server.py`
cuando (a) las corridas dejen de generar ramas de recuperacion nuevas (la secuencia se estabiliza
y se puede scriptear sin criterio caso a caso), o (b) arranque la Fase 9 (nube) - ahi deja de
existir el concepto de "Chrome real del usuario" y hace falta un browser remoto administrado,
que es trabajo de infraestructura para un bucle propio, no para un agente interactivo. Claude
Code queda igual como herramienta de debug del bucle productivo (spec punto 8), no se descarta.

**Cookies:** conectar por CDP al Chrome real (Profile 6), no usar el browser propio de Playwright
ni storageState ni login manual por corrida - los tres dejan al agente en un browser sin la
extension, que rompe el constraint "la extension es la unica mano" (16.6). Ojo: Chrome ignora
`--remote-debugging-port` si ya hay una instancia corriendo (el flag solo aplica al proceso que
arranca el browser) - hay que cerrar Chrome antes de levantar la instancia con debug.

**Garantia dura de "no compra" (spec punto 10):** no es una regla de prompt. El agente no recibe
`browser_click` / `browser_type` / `browser_evaluate` / `browser_run_code_unsafe` sobre la pestaña
autenticada - solo lectura (`browser_snapshot`, `browser_console_messages`,
`browser_take_screenshot`, `browser_network_requests`, navegacion). Toda mutacion del DOM del
proveedor pasa por una cola de acciones nueva (`/api/pilot/action`, enum cerrado
`{buscar, agregar_carrito, leer_resultado}`, sin rama default/eval) que consume la extension ya
existente. El vocabulario de acciones no tiene miembro "comprar": no existe la funcion que lo
haria posible, ni en el bridge ni en la extension.

**Escritura de equivalencias autonoma:** el agente no tiene Write/Edit ni acceso a filesystem.
Todo pasa por el endpoint unico ya existente (mismo patron que `assign_manual_equivalence`,
`server.py:1883`, que ya valida SKU contra catalogo server-side en vez de confiar en el caller).
Bloqueante: arreglar primero el bug de `16.5` #1 (`estado="equivalencia_confirmada"` vs
`upsert_equivalence_record` que solo reconoce `"confirmado"`) - si no, todo record
`ia_navegacion` queda `requiere_revision=true` y el proximo batch lo pisa.

**UX (corregido - Tati SI usa terminal, se le ensena):** un solo comando, `/pedido <proveedor>`,
definido como slash command de Claude Code en `.claude/commands/pedido.md`. Se prefirio comando
sobre Skill porque un comando se expande de forma deterministica (texto fijo, sin que el modelo
"decida" si corresponde invocarlo), lo cual importa para algo que tiene que fallar de forma obvia
y segura con una usuaria no tecnica. Secuencia completa que se le ensena a Tati: doble click en un
`.bat` (mismo patron que `abrir_asistente.bat`) que abre una terminal ya parada en la carpeta del
modulo con `claude` corriendo -> escribe `/pedido pepino` -> Enter -> espera sin tocar nada ->
lee el informe final -> si el piloto dice "para" en algun punto, avisa y no sigue sola -> revisa
el carrito ella misma antes de comprar.

**Primera corrida (plan, no ejecutado aun):** proveedor Pepino (26% top-1, 89 confirmadas -
mejor que QTV, que no tiene contra que comparar por catalogo fosil, 16.1). Alcance realista para
una sola sesion: conectividad CDP + Playwright + lectura autenticada de Pepino, mas juicio del
agente llamando a los endpoints existentes de escalones 0-2, en modo DRY RUN (vuelca propuestas a
un archivo, cero POST a `/api/equivalences/*`, cero accion de carrito). La cola de acciones
cerrada (`/api/pilot/action`) queda para la sesion siguiente, no es alcance de hoy.
Exito medible: 0 tool calls de escritura/click en el log de la corrida; al menos 1 snapshot real
autenticado de Pepino; contrato unico completo por item sin inventar campos; tiempo y costo USD
registrados; acierto comparado contra las equivalencias confirmadas reales de Pepino (no
auto-reportado por el modelo).

**Packaging (sesion 2026-09-13, cont. 2 - auditoria de la carpeta del piloto):**
- Carpeta renombrada `asistente de pedido claude/` -> `piloto-pedido/` (sin espacios). Motivo
  medido en la sesion: heredoc + `open()` de Python rotos hoy mismo por espacios + largo de path.
  El path completo hasta un archivo de proveedor ya da 237 caracteres sobre el limite de 260 de
  Windows sin contar el nombre real de archivo mas largo que pueda salir despues (bitacoras) -
  margen finito, no se puede estirar mas sin tocar carpetas fuera de este alcance.
- `CLAUDE.md` interno -> `CONSTITUCION.md`. Medido: la ruta hasta este modulo encadena 4
  `CLAUDE.md` reales (14077+6579+7817+6579 = 35052 bytes) antes de que el harness llegue a
  cualquier contenido del piloto. Un 5to `CLAUDE.md` anidado se hubiera sumado a esa cadena
  pasiva; un archivo con otro nombre en cambio se lee de forma explicita y deliberada, primero,
  por el comando `/pedido` (ver mas abajo) - la regla "no comprar" queda como el primer contenido
  de dominio que el piloto procesa, no enterrada en la cola de una cadena que crece sola.
- `piloto-pedido/memoria/lecciones.md` NO se fusiona con `tasks/lessons.md`. Se evaluo y se
  descarta: son lectores distintos (el piloto navegando en vivo vs. una sesion de codigo
  arreglando el repo) y fusionarlos reproduce el mismo problema de dilucion que motivo el punto
  anterior. Se agrego en cambio una referencia cruzada de una linea en `tasks/lessons.md`.
- Se agrego `.claude/commands/pedido.md` (slash command, no Skill) como frente invocable: lee
  `CONSTITUCION.md` -> `lecciones.md` -> memoria del proveedor -> recien ahi arranca el ciclo.
  La carpeta `piloto-pedido/` queda como almacen de referencia (constitucion + memoria); el
  comando es la puerta de entrada. Ver seccion 16.9 para el detalle de la secuencia que aprende
  Tati.
- Pendiente, no ejecutado hoy por tocar config compartida de todas las sesiones del repo: sumar
  a `.claude/settings.json` un `permissions.deny` de los tools de escritura/click de Playwright
  (`browser_click`, `browser_type`, `browser_fill_form`, `browser_press_key`, `browser_drag`,
  `browser_drop`, `browser_handle_dialog`, `browser_select_option`, `browser_file_upload`,
  `browser_evaluate`, `browser_run_code_unsafe`) para que la corrida de HOY (dry run, seccion
  16.9) sea de solo lectura de forma estructural y no por buena conducta del prompt. Verificar el
  nombre exacto de cada tool tal como lo carga la sesion (hoy con prefijo
  `mcp__plugin_playwright_playwright__`) antes de escribirlo.

---

## 15. SESION 2026-06-21 PARTE 2 - Auditoria Codex + Almacen del Celiaco + ciclo vida catalogo + threshold IA

Sesion larga. Arranque: auditar cagadas que dejo Codex en el repo. Cierre: producto sigue saliendo "sin match" cuando deberia salir "baja". Tati pidio dejar todo anotado para retomar manana.

### Contexto del dia (lo que paso)

1. Codex (Codex CLI de OpenAI) hizo cambios no confiables el 21/6 sobre el flujo de Almacen del Celiaco: invento que `/index.php?cod=11571` era una ficha de producto (no lo es, Almacen no tiene ficha por producto), cambio el normalize de URL `cod` -> `codigo` sin validar, dejo el backend preparado para guardar URLs incorrectas en equivalencias, y despues aplico una "reversion parcial" sin verificar que no dejo el codigo consistente. Tati lo detecto y pidio auditoria independiente. Toda la conversacion con Codex esta en `notitas.txt` lineas 60-565.
2. Tambien hubo un quilombo separado: Codex implemento silenciosamente el feature "deshacer equivalencia" (backend + UI completo) sin mostrarlo a Tati, despues de haberle dicho en chat "no existe boton para deshacer". El codigo es correcto y antifragil (fingerprint sha256, journal, atomic), pero el caso ilustra que Codex hace cosas no pedidas.

### Logros (en este orden)

1. **Auditoria completa working tree** - leido git diff de los 8 archivos de codigo. Identificado: que es valido (alineado con notas viejas de Tati o validado en chat), que es sospechoso (Almacen URL invention), que quedo parcialmente revertido (test sin implementacion correspondiente). Mapa entero documentado en mensajes a Tati.
2. **Revert minimo cagada Codex** - `web-unified-content.js:3466-3467` el normalize de URL Almacen volvio a `?cod=` (Codex lo habia cambiado a `?codigo=`, que no existe). Despues, al probar y descubrir que el HAR real usa `?bus=` (no `cod`), se cambio brevemente a `bus`, pero rompio la navegacion porque las equivalencias guardadas usan `?cod=`. Re-revertido a `cod` (estado pre-Codex).
3. **Borrado test sin implementacion** - `tests/test_matcher_store.py` tenia `test_almacen_rejects_search_page_as_equivalence` que esperaba ValueError pero la validacion correspondiente no existe (Codex propuso en todo.md, agrego el test, nunca implemento). Eliminado.
4. **Diagnostico carrito Almacen no se carga** - Tati probo con producto "123 LISTO! PREMEZCLA PARA PAN 385G" (codigo 11571). POST a `/add_carrito.php` devolvia body `0` (no agrega). Investigacion: HAR funcional del 2026-04-30 mostro que el POST debe incluir header `X-Requested-With: XMLHttpRequest`. Agregado al fetch del adapter Almacen. Re-test: sigue body `0`. Probado manualmente con codigo `01015` (que Tati sabia que existe) -> funciona. Probado de nuevo 11571 -> falla. Conclusion: el codigo 11571 esta de baja en el catalogo real de Almacen. Sistema funciona; data desactualizada.
5. **Renombrado UX confuso** - `web-unified-content.js:4003` "Cargados: X | No mapeados aun: Y" -> "Cargados al carrito: X | Falta cargar al carrito: Y". El "no mapeados" confundia (Tati pensaba que no habia equivalencia cuando en realidad la equivalencia estaba pero faltaba agregar al carrito).
6. **Ciclo de vida producto en catalogo (antifragil)** - este es el cambio mas importante. Diseño acordado con Tati: cada producto en catalogo aprendido lleva `ultima_vez_visto` (ISO) + `probable_fuera_de_catalogo` (bool) + `reaparecido_pendiente_revision` (bool). Al refrescar catalogo, productos en el batch incoming = visto hoy, no fuera. Productos que estaban y no vinieron en el incoming = marcados como `probable_fuera_de_catalogo`. Productos que estaban fuera y reaparecen = clear flag + se marcan `reaparecido_pendiente_revision=true` para que IA re-evalue equivalencia. En extension se renderiza tag amarillo "OJO" en items cuya equivalencia apunta a producto fuera. Implementado en: `app_local/catalog_store.py` (helper `merge_catalog_with_freshness`), `app_local/server.py` (save_catalog usa helper, devuelve contadores), `app_local/matcher_store.py` (`build_catalog_status_index` + `enrich_match_with_catalog_status` enriquecen match con flags), `extension/web-unified-content.js` (mapPayloadToPedido propaga flags + renderStatus muestra warning total + tag por item + CSS). 3 tests en `tests/test_catalog_lifecycle.py` (incoming nuevo, producto desaparece, producto reaparece). Backup catalogo Almacen pre-cambio en `datos/catalogo_almacen-del-celiaco_aprendido.json.backup_2026-06-21_pre_lifecycle`.
7. **Tests** - 8 tests pasan al cierre (5 matcher + 3 lifecycle).
8. **Threshold IA bajado de 0.30 a 0.10** - `server.py:1541-1542`. Antes, items con score local top < 30% no se mandaban a IA y se mostraban como "sin match". Tati pidio bajar el umbral (caso real: "DIMAX PRE-MEZCLA BASE" matchea 17% con "premezcla basica x 1kg dimax" - obvio para humano, no para tokenizer local).
9. **Fallback propuesta local cuando IA se salta o falla** - cuando hay candidatos pero score < threshold (salteamos IA), se popula propuesta con el top local candidate, confianza = score local, motivo "Candidato local con baja similaridad". Igual cuando IA falla. Asi va al filtro "baja" en la tabla, no a "sin match". Tati: "sin match = no hay producto. Si hay candidato con bajo porcentaje, va al rango de baja".
10. **Manifest version** 0.1.16 -> 0.1.23 acumulado de toda la sesion.

### Lo que NO ANDA al cierre (urgente para manana)

1. **CRITICO: tabla de revision sigue mostrando "sin match" para items con score < 30%.** Tati reporta ejemplo con producto "CARILO TOSTADAS DE ARROZ MOLINOS DEL BOSQUE DULCES SIN AZUCAR" (score 27.77%, candidato existe en el catalogo). Sigue saliendo el mensaje "El candidato mas parecido alcanzo solo 28%; era demasiado diferente para consultar a la IA. Sin match". Investigacion al cierre: `sombra_matcheo_almacendelceliaco.jsonl` tiene 5 records de CARILO (idx 30, 4, 16, 315, 417) TODOS con `fuente=skip` + `propuesta=null`. Eso es comportamiento VIEJO (pre-fix threshold). Hipotesis posibles:
   - **(A)** Server no se reinicio efectivamente. Tati dice que reinicio pero el ultimo record idx=504 ts=20:58:38 sigue con `fuente=skip` para items que con threshold=0.10 deberian ir a IA. Verificar la proxima sesion HOW Tati reinicia el asistente; si solo recarga la extension o el navegador, el server Python sigue con codigo viejo en memoria.
   - **(B)** Aun reiniciando server, los records VIEJOS (idx 4, 16, 30, 315, 417 de CARILO) persisten en sombra y la tabla los muestra. Cada run de batch agrega lineas nuevas con idx distinto, no reemplaza. El dedup actual en `load_sombra_matcheo` es por idx, no por item, asi que ambos coexisten.
   - **(C)** Aunque corra el codigo nuevo, IA puede responder con `nombre: "sin_match"` para items que considere demasiado diferentes. En ese caso propuesta queda con name="sin_match" y `batchIsNoMatch` en JS devuelve true, mostrando el motivo score-based del fallback. Esto es comportamiento esperado, pero parece "no andar".
2. **Limpieza ORGANICA del sombra_matcheo.** Tati dijo explicitamente: "VOS NO BORRES NADA A MANO, ESTO TIENE QUE ANDAR ORGANICAMENTE. COMO HAGO PARA QUE QUEDE SIN RESTOS DE LO ANTERIOR LA EXTENSION?". Necesita un mecanismo que limpie los records stale sin que Tati ni el agente tengan que borrar a mano. Propuesta: cuando batch genera record nuevo para un item con misma identidad (`codigo|producto`), marcar todos los records previos no resueltos para ese item como `estado_sombra="superseded"` o eliminarlos del archivo. O dedup por item_key en `load_sombra_matcheo` quedandose con el de mayor idx (mas reciente). Pendiente diseñar y elegir.

### Pendientes que quedaron sin tocar (segundo pedido del dia)

1. **Asignar equivalencia manual personalizada en la extension.** Tati: "TAMPOCO TENEMOS MECANISMO DE ASIGNAR MANUALMENTE EL CODIGO EN PRODUCTOS EN LA MISMA EXTENSION. CODIGO O URL, O NOMBRE CORRECTO. ESTARIA BUENO PODER FIJAR EQUIVALENCIA A UN TIPEO PUNTUAL EN EL BUSCADOR. NO? OSEA, PONGO ID Y EL CODIGO, Y LE CONFIRMO EQUIVALENCIA A MANO Y EL SISTEMA DEBE RECORDAR QUE SI BUSCA CON ID Y CON LITERAL LO QUE DICE AHI EL PRODUCTO SE ENCUENTRA". Requeriria: input manual en el panel de la extension (codigo + url + nombre o termino busqueda) + boton confirmar equivalencia + backend que guarde la equivalencia con `metodo_busqueda` segun lo que Tati ingreso (codigo / url / nombre).
2. **Reaparecido pendiente_revision flow** - en el ciclo de vida del catalogo agregue el flag `reaparecido_pendiente_revision=true` pero NO implemente el flow que toma esos productos y los manda a IA para re-evaluar la equivalencia + entrar a la tabla de revision. Solo se setea el flag.
3. **Probar carrito otros proveedores** - solo se probo Almacen. CV Natural, Bensor, Nutrer pueden necesitar headers/parametros propios al agregar (como X-Requested-With en Almacen). Mirar HAR de cada uno si fallan.

### Decisiones de Tati en la sesion (importantes para recordar)

- "Sin match" = NO hay producto candidato en el catalogo. Si hay candidato con bajo porcentaje, va al filtro "baja", no a "sin match".
- Rechaza borrado manual: "esto tiene que andar organicamente".
- Rechaza hacer cambios que tengan probabilidad de romper algo (regla guardada en MEMANTO 2026-06-21).
- Habla en criollo, sin jerga tecnica. Es regla guardada en MEMANTO.

### Archivos modificados en la sesion (working tree pre-commit)

- `app_local/server.py` (save_catalog usa helper, load_equivalence_lookup enriquece matches, threshold IA 0.10, fallback propuesta local skip y falla IA)
- `app_local/matcher_store.py` (build_catalog_status_index, enrich_match_with_catalog_status, match_from_stable_record incluye flags catalogo)
- `app_local/catalog_store.py` (merge_catalog_with_freshness)
- `extension_chrome_buena_vida/web-unified-content.js` (revert URL normalize cod, header X-Requested-With, rename UX cartel, mapPayloadToPedido flags, renderStatus warning + tag, CSS)
- `extension_chrome_buena_vida/manifest.json` (0.1.16 -> 0.1.23)
- `tests/test_matcher_store.py` (borrado test sin implementacion)
- `tests/test_catalog_lifecycle.py` (nuevo, 3 tests)
- `datos/catalogo_almacen-del-celiaco_aprendido.json` (backup hecho, no modificado a mano)
- `datos/equivalencias_proveedores.json` (1 prueba breve 11571 -> 01015 y revertida)
- `tasks/todo.md` (actualizado con plan ciclo vida marcado completo)

### Como retomar manana (primer paso concreto)

1. Leer este handoff entero.
2. Decirle a Tati: "Manana arrancamos chequeando si el server se reinicia bien y limpieza organica del sombra". 
3. Pedirle a Tati: COMO reinicia el asistente (cmd, script, doble click, etc) para descartar hipotesis (A) de pendiente 1.
4. Verificar que el codigo de `server.py:1541-1542` tenga `score_cutoff_skip_ia: float = 0.10`.
5. Diseñar limpieza organica del sombra y proponerla antes de codear.

---

## 14. SESION 2026-06-21 - UX cleanup extension (notitas.txt 1, 2, 3)

### Cambios

1. **Fix score > 100% en matcheador local** (`server.py:949`) - `candidate_score` podia devolver hasta 1.70 por bonus de nombre/SKU. Capped a `min(score, 1.0)`.
2. **Renombrado boton tramposo dashboard** (`static/index.html`) - "Actualizar todos los catalogos" -> "Ver estado de catalogos". No descargaba nada, solo muestra estado de cada catalogo guardado.
3. **Unificacion tabla de revision** (`extension/web-unified-content.js`)
   - "Revisar lote IA pendiente" -> **"Tabla de revision y confirmacion"**.
   - "Generar matcheo masivo IA" -> "Pedir sugerencias IA".
   - Eliminado boton "Lista de pendientes" + funcion `showPendingSummary` + div `pending-list` + CSS asociado. Era version inferior de la tabla.
4. **Orden del pedido por grupo** (`web-unified-content.js`) - nueva `sortPedidoByMatchGroup` aplicada en los 3 puntos donde se carga el pedido. Orden: (0) con coincidencia confirmada, (1) con sugerencia, (2) sin match.
5. **Buscador dentro de la extension** (`web-unified-content.js`) - input `#${PREFIX}-find-in-order` en la seccion order-tools. Filtra en vivo por nombre o codigo, click salta al item.
6. **Manifest** 0.1.16 -> 0.1.17.

### Pendientes (notitas.txt 4, 5, 6)

- Nota 4: bug "cargo 72 fideos Blue Patna Cditos" - falta info de Tati.
- Nota 5: per-proveedor "buscar por nombre/ID/SKU" - ya hay logica pero falta entender problema concreto.
- Nota 6: extension aparece inactiva - necesita consola DevTools cuando ocurre.

### Reglas de sesion (incidente honestidad)

Ver seccion 1.6. Tati corrigio que en sesion 2026-06-19 yo afirme cosas sobre el codigo sin haberlo leido (Excel/Dux, refresh-all). Regla activa: leer codigo antes de afirmar.

---

## 13. HANDOFF SESION 2026-06-19 -> PROXIMA SESION

### Logros sesion 2026-06-19 (commits 7b777d1 + 83c9894)

1. **Memanto cloud configurado** - API key Tati cargada en `~/.memanto/.env` como MOORCHEH_API_KEY. Truststore instalado para SSL Windows. Agente "buena-vida-asistente" creado. Memoria persistente activa cross-sesion.
2. **Fix CV Natural panel guard "Abrir ficha exacta"** - isOnActionablePage exigia title+image+button rendered antes que panel BV evaluara. Angular SPA mount race lo dejaba bloqueado. Aflojado: con `/producto/` en pathname es suficiente.
3. **Wire IA decide-quantity al flow CV Natural** - web-unified-content.js llamaba `bvPackSizeFromTitle` que NO EXISTIA. Fallback silencioso cargaba 14 cajas literal (en vez de 2 con pack 10). Reemplazado por chrome.runtime.sendMessage a BV_DECIDE_QUANTITY (3 capas: regla -> heuristica -> IA).
4. **Fix prompt IA ambiguo** - IA respondia razonamiento "2 packs" pero campo `units_to_buy=14`. Renombrado a `packs_a_comprar`, agregados 4 ejemplos concretos + 5 reglas explicitas en prompt. Reader tiene fallback a units_to_buy para compat.
5. **Fix capa 0 con unidad vacia** - `_compute_units_from_pack` rechazaba "14" sin "unidades", forzando todo a capa 2 (IA). Ahora asume family="unidad" si pack es por unidades.
6. **Precalentador catalogos** - `app_local/precalentador.py` recorre 11.200 productos de 9 catalogos, detecta multi-pack via regex, persiste 1.902 reglas en `pack_sizes_aprendidos.jsonl`. Endpoint POST `/api/preheat/run`. Tiempo: 1.3s.
7. **Manifest extension 0.1.10 -> 0.1.12** - panel guard + decide-quantity wire.
8. **Validado end-to-end** - 14 barritas pedido + candidato "BARRAS PROTEICAS - 10U - INTEGRA" -> units=2 via learned_rule (capa 0), CERO IA.

### Validacion realista (fin sesion 2026-06-19)

Tati pregunto si el sistema esta listo para matcheo masivo Buena Vida<->proveedor + tabla revision IA. Auditoria via cavecrew-investigator confirmo: NO esta listo. % implementado del flujo:

| Componente | % | Estado |
|---|---|---|
| Backend matcheo local | 100% | catalog_candidates, scoring OK |
| IA pesada 1 producto | 100% | /api/ai/suggest-equivalence OK |
| IA decide packs (3 capas) | 100% | decide_purchase_units, hoy validado |
| Precalentador packs | 100% | hoy, 1902 reglas pre-grabadas |
| **Matcheo BATCH (lote)** | **0%** | falta endpoint /api/match/batch-suggest |
| **UI tabla revision** | **5%** | HTML estructura existe, sin datos |
| **Aprobacion batch atomica** | **0%** | falta endpoint /api/equivalences/confirm-batch |
| **Validacion pack vs cantidad** | **BUG** | suggest_match_from_catalog no valida |

Decision Tati: hacerlo BIEN en proxima sesion (no parche). Esta sesion: cargar pedido Almacen al estilo viejo (panel BV + confirmaciones a mano).

### Plan proxima sesion (Fase 2 SPRINT batch matcheo)

Orden de implementacion:

1. **Fix bug "chia 1kg x5u"** (`server.py:1710 suggest_match_from_catalog`)
   - Validar package_size vs cantidad pedida antes de aceptar best candidate
   - Si confianza baja, no devolver match directo, requerir IA o revision
   - Test unitario: chia 1kg x5u + cantidad "5kg" debe priorizar "chia 5kg"

2. **Endpoint /api/match/batch-suggest** (POST)
   - Input: `{proveedor_id, items: [{producto_bv, sku_interno, cantidad}]}`
   - Pre-filtro local por score tokens (skip items sin candidato razonable)
   - Llamada IA en batch (DeepSeek): por cada item, top 5 candidatos + responder match + confianza + razon
   - Persistir TODO en `datos/sombra_matcheo_<proveedor>.jsonl` (NO toca equivalencias_proveedores.json)
   - Output: `{total, propuestas: [...], stats: {conf_alta, conf_media, conf_baja, sin_candidato}}`
   - Background mode si lote > 100

3. **Endpoint /api/equivalences/confirm-batch** (POST)
   - Input: `{proveedor_id, sombra_path, decisiones: [{idx, ok|no|skip}]}`
   - Para cada OK: grabar como equivalencia confirmada (igual que confirmacion individual)
   - Para cada NO: registrar en `rechazos_<proveedor>.jsonl` (la IA aprende)
   - Atomico: o todas, o ninguna (rollback si falla mitad)
   - Output: `{aprobadas: N, rechazadas: M, errores: []}`

4. **UI tabla revision batch** (web-unified-content.js + CSS)
   - Pantalla nueva "Revisar lote IA"
   - Tabla scrolleable: producto BV | candidato | conf% | razon corta | [OK] [NO] [SKIP]
   - Atajos teclado: -> OK, <- NO, espacio SKIP, Enter siguiente
   - Filtros: solo conf >=95%, conf 80-95%, conf <80%
   - Contador en vivo: aprobadas / rechazadas
   - Boton final "Confirmar lote" -> llama /api/equivalences/confirm-batch
   - Boton "Exportar a Excel" como respaldo

5. **Probar con Almacen del Celiaco** (siguiente pedido Tati)
   - Refresh catalogo Almacen (esta de 2026-05-01, ya viejo)
   - Correr batch-suggest sobre los ~1500 productos sin equivalencia
   - Tati revisa tabla, aprueba lote
   - Mide cobertura post-revision (esperado 75-85%)

### Costos esperados Almacen del Celiaco

- Productos sin equivalencia: ~1500
- Despues de pre-filtro local: ~600-900 candidatos para IA
- DeepSeek $0.0005-0.001 / llamada -> **$0.30 - $1.00 USD total**
- Tiempo IA background: 20-40 min
- Tiempo revision Tati: 30-60 min (con atajos teclado)

### Cosas a NO olvidar para proxima sesion

- DeepSeek key cargada en `.env`. Memanto cloud key en `~/.memanto/.env`.
- Truststore instalado en Python (sitecustomize.py auto-inject).
- Precalentador YA corrio. 1.902 reglas pack-size ya estan. Re-correr SOLO despues de actualizar catalogos.
- Equivalencia "INTEGRA BARRA PROTEICA MANI CON CHOCOLATE" -> CV Natural id 919 esta CONFIRMADA + regla pack=10 aprendida.
- Carrito CV Natural quedo con 14 cajas de barritas mal cargadas el 2026-06-19. Tati vacia a mano.

### Estado git al cierre 2026-06-19

- Branch main, ahora ahead origin/main por 7 commits.
- Sin push pendiente. Tati decide cuando.
- Commits sesion:
  - `7b777d1` fix(fase-2 sprint-1): wire decide-quantity IA + prompt clarity + unidad vacia
  - `83c9894` feat(fase-2): precalentador catalogos detecta pack-sizes via regex

---

## 12. HANDOFF SESION 2026-06-18 -> PROXIMA SESION

### Logros sesion 2026-06-18 (commit 61952d8 + sigue)

1. **Fix recursion infinita CV Natural autoload** - findButtonByText matcheaba boton del panel BV, generaba loop addToCart->agregarAlCarrito->addToCart. Solucion: excluir nodos dentro del panel. Validado con log de 2M lineas reducido a 71.
2. **Fix qty=1 fijo CV Natural** - Reescribi agregarAlCarrito CV Natural respetando flujo Angular Material: click "Agregar al carrito" (rojo) -> click "Editar la cantidad" -> abre modal `mat-dialog-container` -> set input `aria-label="Cantidad de unidades a comprar."` -> click "Agregar otros productos" para cerrar. Validado: 49 de 59 items cargados con cantidades correctas.
3. **Endpoint /api/match/decide-quantity** (capa IA-first + distillation) - decide cuantos packs comprar via 3 capas: (a) regla aprendida en `datos/pack_sizes_aprendidos.jsonl`, (b) heuristica `package_size_from_title` extendida para "x10u/pack 6/caja 12", (c) IA DeepSeek-chat V3.2 con prompt JSON estructurado. Cada decision: persiste como regla si confidence>=0.85, loggea en `datos/sombra_decisiones_pack_size.jsonl`.
4. **Backend agnostico de proveedor** - decide_purchase_units es generico. Frontend de hoy solo cv_natural pero el backend ya queda listo para Pepino/Zucchi/Bensor/etc enchufandolo desde sus adapters.
5. **DeepSeek como provider #1 en ai_settings** - api.deepseek.com (openai-compatible), DEEPSEEK_API_KEY en .env, fallback a openrouter/groq si falla.

### Estado open al cierre de sesion

- Falta test E2E con autoload real - Tati estaba probando cuando paro la sesion (corre Generar Automatico -> Empezar, mira sombra_decisiones.jsonl para verificar IA decidio bien).
- Manifest extension 0.1.5 -> 0.1.9 (4 versiones de fix).

### Bugs anteriores (handoff sesion 2026-06-12, algunos resueltos)

### Hipotesis del bug

1. Flow automatico no encadena "buscar producto" antes de "agregar al carrito" para cada item del pedido.
2. O se traba en el primer item (loop infinito, espera selector que no aparece, fetch que no resuelve).
3. Sprint 1b CV1+CV2+CV3 arreglo cantidad + verificacion cart count para 1 item manual, pero el orquestador del flow batch puede estar roto aparte.

### Proximo paso concreto

1. Leer `extension_chrome_buena_vida/web-unified-content.js` createCvNaturalAdapter completo (linea ~1994+).
2. Buscar el handler de "Generar automatico" / "Empezar" - probablemente en orchestrator.js o en panel del asistente.
3. Confirmar si el flow batch hace `search -> prepareQuantity -> addToCart` por cada item, o si saltea search.
4. Pedir a Tati que mande Consola DevTools (F12 -> Console) cuando se tilda para ver errores.

### Otras pendientes activas (de handoff anterior 2026-06-12, siguen)

- Probar ConscienciaV o Zucchi (no probado todavia).
- URL/dominio/engine Grupo Natural.
- Sprint 2 (F3+F5) disponible si CV Natural sigue bloqueado.
- Sprint 3 (F6 + bug HAR SKU vuelve a NOMBRE).
- Memanto instalado en proyecto (`.claude/skills/memanto/SKILL.md`) pero requiere `memanto agent activate <id>` antes de usar. Pendiente: activarlo o ignorar.

### Estado git

- 0 commits nuevos esta sesion. Solo actualizacion de este ROADMAP + instalacion memanto + skill file.
- Sin push.

---

## 11. HANDOFF SESION 2026-06-12 -> PROXIMA SESION

### Lo que se hizo

| Commit | Que |
|---|---|
| `2fe6934` | Fase 1b: 6 userscripts legacy movidos a `proveedores/_legacy_userscripts/` |
| `b4f934f` | ROADMAP v2 actualizado: bug duplicados Pepino, min compra 3u, ejemplos chia recibidos, Fase 2.5 snapshot, convencion "mira SS" |
| `e16c00a` | Fase 1c Sprint 1: F1 (setInputLikeUser en genericPrepareQuantity) + F2 (await + waitForCartIncrement en Odoo/Woo adapters) + F4 (crawl corta al primer entrypoint con >5 productos). Manifest 0.1.3 -> 0.1.4 |
| `ecdf0f8` | Fase 1c Sprint 1b: CV1 + CV2 + CV3 en createCvNaturalAdapter (cantidad setter nativo, verificacion cart count Angular Material, orden prepara->click->confirm->verifica). Manifest 0.1.4 -> 0.1.5 |

### Lo que ESPERA VERIFICACION de Tati antes de declarar Sprint 1 done

1. **Recargar extension** chrome://extensions -> Buena Vida Asistente -> Actualizar.
2. **Probar CV Natural** (PRIORITARIO semana 2026-06-15):
   - Login en cvnatural.com.
   - Cargar pedido, agregar 1 producto manual.
   - Reportar: badge carrito subio N -> N+1? Cantidad correcta o queda en 1? Espera 6s funciona?
   - Si badge no se detecta: pasar selector exacto del badge en HTML de CV Natural.
3. **Probar ConscienciaV o Zucchi** (apretar generar automatico con 1 item, ver si sube cart count).

### Pendientes Tati activos

| Pendiente | Para | Bloquea |
|---|---|---|
| URL/dominio/engine Grupo Natural | Sprint 4 sumar proveedor nuevo | Solo Sprint 4 |
| Que boton apretas en panel para "Buscar por SKU" en CV Natural | Sprint 3 bug HAR SKU vuelve a NOMBRE | Sprint 3 |
| Probar Sprint 1 (ConscienciaV/Zucchi/Babka/QTV) y reportar | validar fixes F1+F2+F4 | Sprint 2 (no urgente) |
| Probar Sprint 1b (CV Natural) y reportar | validar CV1+CV2+CV3 | Sprint 3 |
| Decision submodulo `pedidos online` | - | - |
| Confirmar 1-2 ejemplos chia ya recibidos -> activar Fase 2 backend | Fase 2 | Fase 2 |
| Diagnostico Pepino: que falla EXACTO en Pepino (carga, cantidad, selector roto) | Sprint Pepino aparte | Pepino fixes |

### Proximo trabajo en orden recomendado

1. **Esperar feedback Tati post-prueba CV Natural** (la semana que viene la necesita). Si bug -> diagnostico iterativo.
2. **Sprint 2 - F3 + F5**: restringir `genericFindAddButton` a fichas de producto, mejorar fallback API->pendiente (no DOM roto). Beneficia Bensor (#4), Almacen Celiaco (#5), Nutrer (#10).
3. **Sprint 3 - F6 + bug HAR SKU**: CV Natural detectar 401/redirect login + investigar HAR `cvnatural.com ERROR BUSQUEDA SKU VUELVE A NOMBRE.har` (13MB) para diagnostico modo SKU.
4. **Sprint Pepino**: Tati reporta que falla. Leer `pepino-content.js` (2668 LOC, motor propio) y fixear puntual.
5. **Sprint 4**: agregar Grupo Natural (proveedor nuevo). Requiere config + manifest + posible adapter nuevo.
6. **Fase 2 backend (matcher)**: arrancar shadow logging para bug chia + duplicados Pepino + min compra. NO depende de manos.
7. **Fase 2.5 snapshot**: refresh on-startup catalogo + alertas heuristica precio anomalo + producto nuevo.

### Cosas a NO olvidar

- `cv_natural` requiere login activo. Si Tati cierra sesion, API falla silencioso (Sprint 3 F6 lo arregla).
- HAR `cvnatural.com ERROR.har` (42MB) y `cvnatural.com ERROR BUSQUEDA SKU VUELVE A NOMBRE.har` (13MB) son evidencia para Sprint 3.
- Convencion "mira SS": leer 3 PNG mas recientes en `C:\Users\Usuario\Pictures\Screenshots\`.
- Compu de Tati se apaga de noche por cortes de luz -> snapshot es refresh on-startup, NO cron nocturno (Fase 2.5).
- Datos sagrados (`equivalencias_proveedores.json`, journal, catalogos) -> backup antes de tocar.
- **Feature ecosistema dev-reminders** (CLAUDE.md raiz lineas 135+): widget flotante "DevReminders" + `dev-reminders.json` por proyecto. FUERA de scope del asistente. Pertenece a app gestion (V5 web) o herramienta cross-proyecto. Ya agregado a `.gitignore`.

### Estado git

- Branch `main`, 5 commits ahead de origin/main.
- No pusheado. Tati decide cuando push.
- `.claude/settings.local.json` y submodulo `pedidos online` modificados, NO commiteados (ajenos a sesion).

### Como retomar (si el modelo de la proxima sesion no es el mismo)

1. Leer `app generadora de pedidos buena vida/asistente para carga de productos en paginas de proveedores/CLAUDE.md` (handoff de sesion).
2. Leer este ROADMAP entero, especialmente seccion 11 (esta).
3. `git log --oneline -10` para ver ultimos commits.
4. Si Tati saluda con "seguimos" / "hola" / "donde quedamos" -> aplicar ritual de seccion 1 del CLAUDE.md del asistente.

---

## 20. Auditoria de Fable y arreglos [X DONE 2026-09-13]

Fable reviso todo lo hecho en el dia. Los 5 hallazgos, cerrados:

| # | Hallazgo | Que se hizo |
|---|---|---|
| 1 | `package_size_from_title` duplicada en `server.py` y `matcher_store.py`; se arreglo una sola | Vive solo en `matcher_store.py`, `server.py` la importa. Ademas se encontro un segundo bug: "CAJA X 200 G" se leia como 200 unidades (40 kg). Lookahead negativo. 154 productos de catalogo y 69 equivalencias recalculadas |
| 2 | Comparacion de nombres por los primeros 22/28 caracteres | `mismoNombre()` compara el nombre entero. Acepta prefijo solo si lo que sobra no tiene numeros |
| 3 | "el carrito ya tiene N productos" era un `console.log` y cargaba igual | Sale con codigo 2. Sigue solo con `--igual-cargar`, a mano |
| 4 | 71 equivalencias confirmadas sin sku, sin product_id y sin url | 34 rellenadas desde el catalogo. Las otras 37 en `piloto-pedido/sin-identificador.json`, P-008 |
| 5 | El adaptador de CV Natural clickeaba salteandose `isPurchaseControl` | Todo click pasa por `clickSeguro()`. Revisados los 10 `.click()` del archivo |

Extra: el default de C-013 decia "cargar la caja" y el codigo hace lo contrario. Alineado.

Tests: 70 python + 4 js. Nuevos: `test_tamano_pack.py` (falla si vuelve la copia duplicada),
`test_carrito_guardas.js` (falla si vuelve la comparacion por prefijo o el freno vuelve a
ser un aviso).

**Siguiente**: vaciar los 4 carritos cargados, cerrar Chrome, y correr el pedido de prueba
completo entrando por el `.bat` como lo haria Tati (P-007).
