# Inventario de proveedores - Fase 1

Fecha: 2026-05-07. Pendiente confirmacion de Tati sobre cual ruta usa en produccion.

## Dos mecanismos activos en paralelo

| Mecanismo | Archivo | Proveedores cubiertos | Como se activa |
|---|---|---|---|
| Extension Chrome (recomendado) | pepino-content.js | Pepino solamente | Instalada en Chrome, auto-inyecta |
| Extension Chrome (recomendado) | web-unified-content.js | Babka, QTV, ConscienciaV, Zucchi, Almacen del Celiaco, NutrerFoods, Bensor, CV Natural | Instalada en Chrome, auto-inyecta |
| Userscript Tampermonkey unificado | asistente_web_unificado.user.js v0.2.0 | Los 9 anteriores | Instalado en Tampermonkey |
| Userscripts standalone (uno por proveedor) | asistente_<x>.user.js | Pepino, Babka, QTV, ConscienciaV, Zucchi | Tampermonkey o consola |

## Inventario por proveedor

| Proveedor | Motor | Standalone existe | Cubierto por unificado | Cubierto por extension | Estado standalone | Pendiente Tati |
|---|---|---|---|---|---|---|
| Pepino | Odoo | si (386 LOC) | si | si (pepino-content.js dedicado) | LEGACY - RESPALDO | Usar si pepino-content.js falla |
| Babka | Odoo | si (387 LOC) | si | si (web-unified) | LEGACY - RESPALDO | Usar si web-unified falla en Babka |
| QTV | Odoo | si (221 LOC) | si | si (web-unified) | LEGACY - RESPALDO | Usar si web-unified falla en QTV |
| ConscienciaV | Odoo | si (166 LOC) | si | si (web-unified) | LEGACY - RESPALDO | Usar si web-unified falla en ConscienciaV |
| Zucchi | WooCommerce | si (168 LOC) | si | si (web-unified) | LEGACY - RESPALDO | Usar si web-unified falla en Zucchi |
| Almacen del Celiaco | PHP custom | no | si | si (web-unified) | N/A | - |
| NutrerFoods | PHP API custom | no | si | si (web-unified) | N/A | - |
| Bensor | WooCommerce Flatsome | no | si | si (web-unified) | N/A | - |
| CV Natural | PHP API custom Angular | no | si | si (web-unified) | N/A | - |

## Regla de convivencia (definida 2026-05-07)

Flujo principal: extension Chrome (pepino-content.js para Pepino, web-unified-content.js para el resto).
Standalone: LEGACY - RESPALDO. No se activan en produccion salvo que la extension falle en un proveedor especifico y el standalone sea el unico que funciona bien ahi.
No borrar los standalone hasta validar la extension en cada proveedor.

## Deuda tecnica detectada

Los 5 standalone comparten logica identica con el unificado y la extension (normalizeText, parsePedido, loadJson, saveState, addToCart, buildPanel, renderStatus, nextItem/previousItem). Cada funcion existe en 7 lugares. Resolver en Fase 2 sin apagar nada.

## Proxima accion

Tati responde para cada proveedor que usa en produccion:
- Extension Chrome (auto-inyecta al abrir la pagina)
- Userscript unificado (Tampermonkey, asistente_web_unificado.user.js)
- Standalone (Tampermonkey, asistente_<proveedor>.user.js)
- Consola (pega el .user.js a mano)

Con esa respuesta se actualiza estado de cada README a ACTIVO o LEGACY POR CONFIRMAR.
