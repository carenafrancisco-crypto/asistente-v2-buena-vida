# Pantalla de pedidos V2 (2026-11-09)

Tati: "algo como la gente, que pueda usar alguien que no sabe usar Claude Code". OK dado, sin apuro.
Mientras se construye, Tati usa el piloto viejo: NO tocar 8765, Chrome 9222/9223, `armar.js` real,
ni las carpetas PEDIDOS del escritorio real. Probar con escritorio falso y copia del asistente.

- [ ] Servidor `ASISTENTE V2/pantalla/servidor.py`, 127.0.0.1:8770, solo local
- [ ] Tablero: sucursal -> 4 semanas -> proveedores (hoja `proveedores datos`, semana cruda)
- [ ] Cantidad de productos por proveedor y semana desde app web `/api/orders/review` (diff 0 vs desktop)
- [ ] Detalle del proveedor: tildes, +/-, pasar al proveedor 2
- [ ] Generar: Excel por app web `/orders/export` + NOTA DE CONTROL, misma carpeta y nombre que la desktop
- [ ] Estado: generado (carpeta), carrito armado (`listas/<clave>.hecho`), comprado (`pedidos_comprados.jsonl`)
- [ ] Armar carrito: `armar.js <clave>` como trabajo en fila (uno por vez: el 8765 tiene una sola sesion)
- [ ] Errores en criollo: asistente apagado, navegador cerrado, sesion vencida, carrito con cosas
- [ ] Chat con Claude (claude -p stream-json, cwd piloto-pedido, frenos activos)
- [ ] Lanzador `ABRIR PEDIDOS.bat` + acceso directo en el escritorio
- [ ] Verificar: Excel de la pantalla = Excel de app web/desktop (2 sucursales x 4 semanas);
      armar.js encuentra el Excel en escritorio falso; capturas de cada pantalla; git diff vacio en
      desktop, HACER PEDIDO.bat y app web

## Autoguardado aprobado por Francisco (2026-12-08)

- [x] Conservar revision en el navegador por contexto del pedido y periodo.
- [x] Recuperar cantidades, tildes y proveedor; avisar cambios de datos y errores de guardado.
- [x] Verificar recarga, sucursales, fallos de almacenamiento y respuestas fuera de orden.
- [x] Commit/push en gpt/autoguardado-pedidos y entrega escrita para Claude.
