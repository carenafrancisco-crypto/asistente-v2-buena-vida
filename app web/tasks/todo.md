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
