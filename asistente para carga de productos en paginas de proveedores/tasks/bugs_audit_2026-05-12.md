# Audit Bugs Asistente Buena Vida - 2026-05-12

Auditoria completa del flow de carga automatica + busqueda en extension_chrome_buena_vida.

## Bugs YA RESUELTOS en esta sesion (verificar que sigan funcionando)

### B1 - Loop infinito odoo (Consciencia V) por busqueda repetida
- **Sintoma**: 24x GET /shop?search=TERM en HAR. processAutoLoad re-busca el mismo item porque para odoo `canOpenConfirmedUrlDirectly()` retornaba false y nunca navegaba directo.
- **Fix aplicado**: permitir navegacion directa a match.url si `match.estado=="confirmado"` o `confianza>=1`. Mas guard de reintentos: 2 busquedas sin avance -> marca pendiente y avanza posicion.
- **Archivo**: web-unified-content.js linea 2508-2543

### B2 - Loop infinito CV Natural por mismatch www vs non-www
- **Sintoma**: HAR muestra 72x www.cvnatural.com/990 + 63x cvnatural.com/987. `sameCleanUrl` comparaba origin incluyendo www, daba false, re-navegaba.
- **Fix aplicado**: `sameCleanUrl` normaliza `hostname.replace(/^www\./, "")`.
- **Archivo**: web-unified-content.js linea 2819-2832

### B3 - match.url sin slug vs URL real con slug
- **Sintoma**: match.url stored como `/producto/990` (sin slug) por `inferCvnaturalProductLink`. URL real es `/producto/990/spaghetti-...`. `sameCleanUrl` daba false -> loop.
- **Fix aplicado**: `sameCleanUrl` admite prefix-match con separador "/".
- **Archivo**: web-unified-content.js linea 2819-2832

### B4 - Autoload se dispara solo al abrir pagina del proveedor
- **Sintoma**: `state.auto` persistia en localStorage. `scheduleAutoLoad` en `buildPanel` lo leia y disparaba sin que usuario lo iniciara.
- **Fix aplicado**: flag `sessionStorage[STORAGE_PREFIX:auto-navigating]` distinge navegacion-interna del autoload vs apertura-fresca. Si no esta el flag, limpia `state.auto`.
- **Archivo**: web-unified-content.js linea 2892-2906

### B5 - Pendientes inflados con catalogo DUX completo
- **Sintoma**: Consecuencia de B4. `state.pedido` quedaba con catalogo DUX completo y autoload corria sobre eso.
- **Fix aplicado**: resuelto por B4 (auto se limpia al abrir).

### B6 - sessionStorage cross-origin entre www y non-www
- **Sintoma**: Si match.url era non-www y pagina actual era www, location.href cambiaba origen, sessionStorage del flag se perdia, auto se limpiaba en la nueva pagina -> "se carga el primero y queda ahi".
- **Fix aplicado**: nueva funcion `sameOriginUrl(url)` fuerza navegacion a mismo origen (www o non-www) que la pagina actual.
- **Archivo**: web-unified-content.js linea 2834-2847 + linea 2515

---

## Bugs ACTIVOS (no resueltos)

### B7 - findButtonByText clickea elementos con protocol-handler href (CRITICO)
- **Sintoma actual**: Chrome muestra "cv natural quiere abrir esta app", abre pestañas extra, search bar muestra "tel:+5493416419522".
- **Causa**: `findButtonByText(["button", "a"], ["agregar"])` y similares buscan por texto sustring sobre `<a>` tambien. Sitios como CV Natural tienen anchors tipo:
  - `<a href="tel:+...">Llamanos / Contacto / Atencion al cliente</a>`
  - `<a href="whatsapp://send?phone=...">Comprar por WhatsApp / Agregar al pedido</a>`
  - `<a href="mailto:...">Escribinos</a>`
  Si Angular Material no termino de renderizar el `<button>` real del carrito, cae al `<a>` y clickea uno de estos -> Chrome dispara protocol handler.
- **Archivos afectados**:
  - linea 855 `findButtonByText` (funcion base sin filtros)
  - linea 2126 cv_natural `agregarAlCarrito` -> ["agregar"]
  - linea 2133 cv_natural confirmButton -> ["aceptar","agregar","confirmar","listo"]
  - linea 2105-2106 cv_natural prepararCantidad -> ["+","mas"], ["-"]
  - linea 1468 cvNaturalVisibleSearch buscar button -> ["buscar"]
  - linea 895 genericSearch fallback button -> ["buscar","search"]
  - linea 938 genericFindAddButton -> ["agregar","anadir","comprar","sumar"]
  - linea 2172 cv_natural isOnActionablePage hasAddButton -> ["agregar"]
- **Riesgo**: alto. Cualquier click puede gatillar tel:/whatsapp:/mailto: en sitios con esos links visibles.

### B8 - agregarAlCarrito CV Natural no espera a Angular
- **Sintoma**: cart button es Material `<button mat-raised-button>` con `<span class="mat-button-wrapper">Agregar al carrito</span>`. Angular renderiza despues de cargar. Si processAutoLoad ejecuta antes de render, `findButtonByText` no encuentra `<button>` -> cae al primer `<a>` con "agregar" (B7).
- **Causa**: No hay poll/espera explicita por el cart button. Solo `await sleep(220)` despues de click inicial.
- **Archivo**: linea 2125-2138

### B9 - prepararCantidad CV Natural usa selectores genericos
- **Causa**: `document.querySelector('input[type="number"]')` matchea CUALQUIER input numero en la pagina (incluso campos de telefono, codigo postal, etc). En `<input type="number">` con maxlength bajo, set value largo falla silencioso.
- **Riesgo**: setea cantidad en input incorrecto. Cantidad real queda en 1 o el default.
- **Archivo**: linea 2095-2104

### B10 - prepararCantidad CV Natural fallback + / - clickea cualquier "+"
- **Sintoma**: `findButtonByText(["button","a"], ["+","mas"])` matchea cualquier "+". Sitios tienen botones "+" de redes sociales (Google+ legacy), filtros, expander accordions. Clickea 6 veces minus + N veces plus en elementos random.
- **Archivo**: linea 2105-2123

### B11 - confirmButton "aceptar/agregar/confirmar/listo" extremadamente generico
- **Sintoma**: en CV Natural cualquier modal/dialog/cookie-banner/popup-newsletter con boton "Aceptar" o "Listo" matchea. Click puede aceptar cookies, suscribir a newsletter, cerrar modal de promo, etc.
- **Archivo**: linea 2133

### B12 - agregarAlCarrito CV Natural devuelve true aunque haya fallado
- **Causa**: si `button` existe (aunque sea el equivocado), siempre retorna true al final. processAutoLoad marca item como "cargado" sin verificar que se haya agregado al carrito de verdad.
- **Consecuencia**: items quedan marcados cargados cuando no estan. Stats falsos. Carrito real vacio al final.
- **Archivo**: linea 2125-2138

### B13 - searchCurrentItem usa match.url incluso para search manual
- **Sintoma**: `if (isConfirmed(match) && canOpenConfirmedUrlDirectly())` navega directo al producto del match, ignorando lo que el usuario tipeo. Sumado a B3, si el match esta mal apuntado, manual search falla siempre.
- **Archivo**: linea 2220, 2243
- **Severidad**: media (manual search es escape hatch para usuario)

### B14 - cvNaturalFindVisibleSearchInput puede agarrar input equivocado
- **Sintoma**: usa selectores muy genericos (input[type=text], textarea, input.mat-input-element). En /buscar puede haber un input de filtro de precio (number), un newsletter signup, un campo de codigo postal. Filtra por rect>80x20 o text incluye "buscar". Primero que cumpla gana.
- **Riesgo**: setea search term en input incorrecto (ej: newsletter), submitea form de newsletter.
- **Archivo**: linea 1427-1444

### B15 - cvNaturalVisibleSearch falla en autoload por SPA reload race
- **Causa**: navega a /buscar con `location.href`, guarda term en localStorage. Pero processAutoLoad ya seteo sessionStorage[navKey]. En /buscar, scheduleAutoLoad lee navKey, dispara processAutoLoad. Pero `runPendingCvNaturalVisibleSearch` esta en `setTimeout(_, 650)`. processAutoLoad puede ejecutar antes que el search termine, y como sigue sin estar en producto, repite el flow.
- **Archivo**: interaccion entre 1494 + 2892 + 2490

### B16 - state.pedido se contamina al alternar entre "cargar pedido" y "cargar catalogo Dux"
- **Causa**: `loadDuxCatalogForProvider` reemplaza `state.pedido` con todos los productos del proveedor. Si user despues hace `loadCurrentOrder` re-reemplaza con el pedido. Pero si user cargo el pedido y DESPUES toco "catalogo Dux" por error (botones cercanos), pierde el pedido y queda con catalogo.
- **Mitigacion existente**: ninguna confirmacion.
- **Archivo**: linea 2345-2388

### B17 - autoCandidates filtra mal cuando match.estado tiene espacios
- **Causa**: `estado.includes("confirmad")` matchea "confirmado", "equivalencia_confirmada", "sugerido_confirmacion", etc. Puede incluir items que no deberian ir en autoload (ej: confirmacion pendiente).
- **Archivo**: linea 2447-2451

### B18 - state.auto persiste entre paginas distintas del MISMO proveedor pero distinta pagina
- **Causa relacionada B4**: Aunque B4 limpia auto si no hay navKey, hay un edge case: usuario inicia auto en cvnatural.com/producto/990, autoload navega item por item. Si en el medio el usuario abre una nueva pestaña en cvnatural.com (sin /producto), la pestaña nueva lee state.auto.active=true de localStorage. Pero sessionStorage de la nueva pestaña no tiene navKey -> auto se limpia. Esto SI funciona bien con el fix actual. Pero si usuario tiene dos pestañas simultaneas, ambas escriben sobre state.pedido / state.auto sin coordinacion.
- **Archivo**: arquitectura general

### B19 - position no se persiste antes de location.href
- **Causa**: en processAutoLoad, despues de marcar item cargado: `auto.position += 1; saveState(); ... window.setTimeout(processAutoLoad, 700)`. Si el browser interrumpe el setTimeout (por crash, cierre, redirect), position queda guardada pero el siguiente item nunca se procesa. Al reabrir, B4 fix limpia auto -> queda colgado.
- **Severidad**: baja, pero genera "se carga el primero y queda ahi" cuando crashea el browser durante autoload.

### B20 - log y notify llenan localStorage sin limite
- **Causa**: `state.log` se agrega y guarda en cada accion. `notify` muestra mensajes pero no purga `state.log`. En sesiones largas, localStorage explota.
- **Archivo**: saveState linea 160-172
- **Severidad**: baja-media.

### B21 - sameOriginUrl no normaliza la URL guardada en match.url
- **Causa**: el fix navega siempre al origen actual, pero si despues el usuario abre cvnatural.com (non-www) directamente y arranca autoload, navega a cvnatural.com/... el origen es non-www. sessionStorage queda en non-www. Si servidor redirige a www despues, sessionStorage se pierde igual.
- **Mitigacion ideal**: detectar redirect del server y persistir flag en ambos origins, o normalizar match.url al guardarlo.
- **Archivo**: linea 2834-2847

### B22 - searchSkuForItem fallback puede devolver string sin trim
- (revisar) `searchTermForItem` retorna trim(), pero por defecto. Si match.busqueda_usable trae espacios + tel link saved por usuario, podria pasar.
- **Severidad**: baja.

---

## Riesgo de regresion - otros proveedores

### Almacen del Celiaco (php_custom)
- `agregarAlCarrito` usa fetch directo POST a /add_carrito.php. NO usa findButtonByText. Mas seguro.
- `buscarProducto` navega a `/index.php?bus=TERM`. Seguro.

### Babka / QTV / Consciencia V (odoo)
- Usan `genericFindAddButton` (linea 938) que hace `findButtonByText(["#add_to_cart", ".a-submit", ...], ["agregar","anadir","comprar","sumar"])`.
- Selectores de odoo son especificos (#add_to_cart, .js_add_cart_json), bajo riesgo de matchear tel:/whatsapp:.
- Riesgo mas bajo que CV Natural, pero igual posible si selector no encuentra y cae al fallback `button[type='submit']`, `button`, `a.btn`.

### Bensor (woocommerce_flatsome)
- `agregarAlCarrito` usa fetch POST directo. Seguro.
- `buscarProducto` usa flatsome_ajax_search_products + parsea hrefs. Filtra "javascript:" pero NO filtra tel:/whatsapp:/mailto:.
- **Riesgo**: si link de tel: o whatsapp esta en hrefs, location.href = telLink puede gatillar dialer.
- **Archivo**: linea 1774-1799

### Zucchi (woocommerce)
- Mismo `genericFindAddButton`. Mismo riesgo medio que odoo.

### Nutrer Foods (php_api_custom)
- Necesito revisar. (no leido en este audit)

---

## Recomendacion de orden de fix

1. **B7** + B8 + B12 (cv_natural carrito): el mas critico, gatilla dialogs y marca falsos positivos.
2. **B11** (confirmButton generico): tiene scope amplio, riesgo de aceptar cookies / suscribir newsletter.
3. **B14** + B9 + B10 (selectores genericos cv_natural): inputs/botones incorrectos.
4. **B15** (race condition busqueda visible): solo afecta si user usa autoload con busqueda.
5. **B22** + B17 (filtros autocandidates): bajo impacto.
6. **B16** (state.pedido contaminacion): UI, no necesita fix urgente.
7. **B20** (log sin limite): tecnica, no urgente.

## Pendiente NO BUG (futuras tareas)

Del prompt anterior (prompt para mañana.txt):
- Validacion masiva equivalencias con OpenAI GPT-4o-mini para 139 productos celiaco (alta prioridad).
- Verificar que "buscar producto" funciona en Consciencia Vegana (media prioridad).
