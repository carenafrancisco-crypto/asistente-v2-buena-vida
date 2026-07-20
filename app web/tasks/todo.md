# TODO - Etapa 1 (checklist activo)

Fuente de verdad y etapas completas: `../ROADMAP.md`.
Restriccion dura: la desktop se sigue usando, NO se toca ni se apaga. Web solo LEE la Sheet.

## Etapa 1 - Generar el pedido desde la web (solo lectura)

- [x] 1. Repositorio "desde Sheets" (`app/repositories/sheets_orders.py`): lee
      `Stock` + `Stock real y codigos de product` + `proveedores datos` via gspread.
      Resuelve proveedor P1/P2 por semana. Merge ideal vs real -> `Diferencia`.
      Backend `sheets` se activa solo si hay GOOGLE_CREDENTIALS_PATH; si no, mock.
- [x] 2. Matematica portada fiel (`app/services/order_math.py`): es_frac, limpiar,
      redondear_kg, fmt_cant, parse_semanas, normalizar_proveedor. Unit-check OK.
- [x] 3. Export Excel por proveedor (`app/services/order_export.py`):
      generar_excel_pedido verbatim -> BytesIO. Multi-proveedor -> zip. Smoke OK.
- [x] 4. Ruta `/orders/export` + boton en `orders/review`. Registrada, zip valido.
- [x] 5. HECHO. Diff web vs desktop contra la Sheet REAL, pedido semanal, San Jorge
      + El Trebol, semanas 1-4 (8 combos). Resultado: IDENTICO por proveedor
      (mismo set de productos, numeracion, "stock real" y cantidad a pedir).
      Bug encontrado y corregido: `round(stock_real, 2)` corria el borde del `.1f`
      en fraccionados; la desktop usa float crudo. Sacado.

## Verificado con datos reales (2026-07-20)
- App FastAPI carga, ruta /orders/export registrada, zip valido.
- Matematica identica a la desktop (unit-check + diff en vivo).
- Pedido semanal: 8/8 combos (2 localidades x 4 semanas) identicos por proveedor.
- PENDIENTE menor: diff del pedido EXTRAORDINARIO vs _generar_extra (comparte prep,
  filtro habilitado invertido). No probado en vivo todavia.

## Etapa 1 = COMPLETA para pedido semanal.

## Siguiente (para uso real desde el navegador)
1. Service account de la web con lectura a la Sheet -> GOOGLE_CREDENTIALS_PATH en .env.
   (En la prueba se uso el de la local, con permiso, solo lectura.)
2. `uvicorn app.main:app --reload` -> /orders/review -> Exportar Excel (zip).
3. Etapa 2: mover la actualizacion Dux->Sheet al server (escribe la Sheet = dato critico).
   La desktop no se apaga: seguis usandola igual, usar la web es decision tuya.
