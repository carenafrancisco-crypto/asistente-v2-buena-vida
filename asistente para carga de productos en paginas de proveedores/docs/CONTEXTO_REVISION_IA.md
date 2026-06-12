# Contexto para segunda opinion IA

Proyecto: Asistente Buena Vida para cargar pedidos en paginas de proveedores.

Objetivo de producto:
- tomar un pedido generado por Buena Vida;
- abrir la web del proveedor ya logueado en Chrome;
- sugerir o reutilizar equivalencias producto-proveedor;
- preparar cantidades;
- dejar el carrito listo para revision humana;
- no finalizar nunca la compra.

Regla principal:
- Tati revisa y confirma la compra final.
- El sistema no debe comprar solo.
- El sistema no debe aprender equivalencias solo por cargar al carrito.
- La equivalencia se aprende cuando Tati confirma manualmente.

Arquitectura actual real:
- servidor local Python en `app_local/server.py` con dashboard y APIs locales;
- extension Chrome en `extension_chrome_buena_vida`;
- base de datos local en `datos/` con catalogos, equivalencias y matcheador;
- `pepino-content.js` tiene la version mas madura de la UX y la logica operativa;
- `web-unified-content.js` intenta ser el panel comun para otros proveedores, pero hoy esta incompleto respecto de Pepino.

Lo que el usuario quiere de verdad:
- que todos los proveedores se vean y se usen igual que Pepino;
- que la diferencia quede solo en el motor/adaptador por proveedor;
- que el panel comun replique la experiencia visible de Pepino, no solo algunos botones.

Estado funcional actual:
- Pepino sigue siendo la referencia de UX y flujo operativo.
- Bensor, Nutrer, CV Natural, Almacen del Celiaco y otros proveedores nuevos usan el panel comun.
- El matcheador ya existe y muestra sugerencias masivas, pero la extension todavia no replica completa la experiencia de Pepino en todos los proveedores.
- Se intentaron unificaciones parciales que introdujeron regresiones.

Reglas de negocio importantes:
- si hay equivalencia confirmada manualmente, gana esa equivalencia aunque el texto parezca raro;
- las cantidades no exactas o conversiones dudosas deben quedar pendientes;
- si hay varios resultados ambiguos, no cargar automaticamente;
- si hay falta de stock, sin permisos, o pantalla no operable, dejar pendiente y seguir;
- si una equivalencia confirmada queda mal guardada, no debe trabar la autocarga.

Pepino como referencia funcional:
1. Traer pedido desde el asistente.
2. Buscar producto usando texto reutilizable.
3. Abrir sugerido o ficha exacta.
4. Preparar cantidad con preguntas si hay conversion dudosa.
5. Confirmar equivalencia manual.
6. Pedido automatico solo para matches seguros.
7. Lista de pendientes con motivo y acciones.
8. Dialogos visibles para confirmar decisiones.
9. IA revisar pendientes y IA auditar carrito como soporte, no como autoridad final.

Que se espera de la IA revisora:
- detectar por que la migracion hacia el panel comun rompio parte de la experiencia;
- proponer una estrategia concreta para que todos los proveedores usen la UX de Pepino;
- detectar bugs reales de autocarga, 403, reutilizacion de equivalencias y URLs invalidas;
- revisar matching, conversiones de cantidades y uso de packs;
- revisar CV, Nutrer y Bensor en catalogo y carga;
- sugerir cambios concretos y localizados, evitando refactors vagos.
