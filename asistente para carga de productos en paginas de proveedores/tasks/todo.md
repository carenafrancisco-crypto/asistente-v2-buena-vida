# DevReminders - replica TENDREL

- [ ] Crear `app_local/static/dev-reminders.js` con el mismo modelo de notas, localStorage, File System Access API, IndexedDB, descarga, estados de sync y borrado de TENDREL.
- [ ] Crear `app_local/static/dev-reminders.css` adaptando solo la presentacion al dashboard y a mobile.
- [ ] Integrar ambos archivos en `app_local/static/index.html` sin modificar la logica existente.
- [ ] Crear `dev-reminders.json` vacio en la raiz y verificar que ya este ignorado por Git.
- [ ] Agregar a `AGENTS.md` la regla de lectura inmediata de notas para futuros agentes.
- [ ] Ejecutar validacion sintactica, pruebas Python/JavaScript disponibles y comprobacion del servidor.
- [ ] Verificar en navegador escritorio y mobile: widget, crear, recargar, borrar, sync, estados y consola.
- [ ] Actualizar `ROADMAP.md` con evidencia y cerrar este checklist solo si todo pasa.

## Fix carrito Almacen del Celiaco

- [x] Identificar el falso positivo de carga.
- [x] Navegar por el codigo correcto de cada producto.
- [x] Usar el codigo confirmado en el POST.
- [x] Verificar el carrito real antes de marcar "Cargado".
- [x] Ejecutar validaciones y prueba controlada.

## Indicador de cobertura del pedido

- [x] Definir una clasificacion compartida que distinga equivalencia confirmada, sugerencia y sin match usando el estado real del match.
- [x] Agregar al panel una barra horizontal verde, amarilla y roja con el porcentaje de cada grupo.
- [x] Actualizar el indicador al importar desde el asistente, importar Excel y confirmar o cambiar equivalencias.
- [x] Verificar sintaxis JavaScript y probar los casos pedido vacio, un solo grupo y mezcla de los tres grupos.

## Deshacer equivalencia confirmada

- [x] Crear una operacion backend atomica que revierta solo la ultima confirmacion y restaure el registro anterior si existia.
- [x] Guardar con cada confirmacion el estado y match previos del producto para poder restaurarlos exactamente.
- [x] Transformar "Confirmar equiv." en "Deshacer equivalencia" solo cuando exista una reversion valida.
- [x] Pedir confirmacion antes de deshacer y actualizar pedido, barra de cobertura y matcher.
- [x] Crear backup fechado de equivalencias antes de probar cualquier reversion sobre datos reales.
- [x] Verificar confirmar, deshacer una equivalencia nueva, deshacer un reemplazo y rechazar una reversion obsoleta.

## Confirmacion segura y metodo de busqueda

- [x] Bloquear "Confirmar equiv." fuera de una ficha valida del producto, especialmente en resultados `?bus=` de Almacen del Celiaco.
- [x] Exigir al backend un identificador estable del proveedor para impedir equivalencias con el titulo o URL general de la tienda.
- [x] Antes de guardar, mostrar el producto Buena Vida, producto proveedor, codigo, URL y metodo de busqueda elegido.
- [x] Permitir elegir busqueda futura por codigo, nombre o URL, usando codigo como opcion recomendada cuando exista.
- [x] Verificar que Almacen guarde `?cod=...`, codigo y nombre reales, nunca "El Almacen del Celiaco".

## Orden y categoria Sin match en tabla de revision

- [x] Separar propuestas sin candidato en un filtro propio "Sin match" y quitarlas de "Menos de 80%".
- [x] Ordenar cada filtro por confianza de mayor a menor, con desempate alfabetico estable.
- [x] Mostrar el motivo original de la IA y un motivo explicativo cuando no hubo candidatos o fallo la IA.
- [x] Deshabilitar aprobacion masiva dentro de "Sin match" para impedir confirmar registros vacios.
- [x] Actualizar contadores y verificar filtros, orden, atajos y decisiones existentes sin tocar datos reales.

## Correccion navegacion Almacen por codigo

- [ ] Confirmar mediante la web o evidencia de red como se localiza visualmente un codigo de Almacen.
- [ ] Dejar de tratar `?cod=...` como ficha de producto.
- [ ] Separar identificador para carrito de URL de busqueda o revision visual.
- [ ] Ajustar confirmacion individual y por tabla para guardar una ruta realmente reutilizable.
- [ ] Verificar busqueda futura y POST de carrito con pruebas sin agregar productos reales.

## Ciclo de vida producto en catalogo (probable fuera de catalogo)

Problema: catalogo aprendido acumula productos viejos. Si el proveedor saca producto, queda como valido en equivalencias pero el carrito lo rechaza (codigo 11571 caso real 2026-06-21).

Diseño antifragil:
- Cada producto en catalogo lleva `ultima_vez_visto` (ISO) y `probable_fuera_de_catalogo` (bool).
- Al refrescar catalogo: productos en el batch = visto hoy, no fuera. Productos viejos no en batch = marcar fuera.
- Productos que reaparecen (estaban fuera y vuelven): clear flag + flag `reaparecido_pendiente_revision = true` para que IA re-evalue equivalencia.
- En el pedido: items cuya equivalencia apunta a producto "fuera" se ven con tag amarillo "OJO: puede no estar en catalogo".

- [x] catalog_store: `merge_catalog_with_freshness(current, incoming, now_iso)` que marca `ultima_vez_visto` + `probable_fuera_de_catalogo` + `reaparecido_pendiente_revision`.
- [x] server.py save_catalog: usa helper, devuelve contadores `probable_fuera_de_catalogo` y `reaparecidos_pendiente_revision`.
- [x] matcher_store: `build_catalog_status_index` + `enrich_match_with_catalog_status` enriquecen el match con flags.
- [x] server.py load_equivalence_lookup: enriquece matches con flags antes de devolver al extension.
- [x] web-unified-content.js: match incluye flags; renderStatus muestra warning total + tag por item.
- [x] Tests test_catalog_lifecycle.py: incoming nuevo, producto desaparece, producto reaparece. 3 tests pasan.
- [x] Verificacion: 8 tests pasan (5 matcher + 3 catalog), import server OK.
- [ ] Pendiente real: probar end-to-end refrescando catalogo Almacen del Celiaco, verificar que producto 11571 (si no esta en el catalogo de almacen) se marque fuera.
