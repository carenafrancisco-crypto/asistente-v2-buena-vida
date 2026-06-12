# Scripts

Scripts pensados para la transición desde `v4.13` a `V5`.

## Scripts recomendados

- `apply_migrations.py`
  - aplica las migraciones SQL iniciales usando `SUPABASE_DB_URL`

- `bootstrap_v5.py`
  - resume el estado actual y deja a mano la secuencia recomendada

- `run_dux_sync.py`
  - corre una sync real contra Dux
  - crea una corrida en `sync_runs`
  - agrega productos/proveedores faltantes
  - inserta snapshots de stock y costo en Supabase

- `import_from_v413.py`
  - carga inicial de productos, proveedores, stock ideal y stock real
  - fuente principal: Google Sheet de Drive usado por `v4.13`
  - modo por defecto: preview
  - con `--commit`: graba en Supabase

- `bridge_sheet_to_supabase.py`
  - importación temporal de una sola dirección mientras `v4.13` siga siendo la fuente operativa

- `compare_weekly_orders.py`
  - compara un pedido generado en `v4.13` contra el cálculo de `V5`

## Regla de migración

Durante la transición:

- `v4.13` sigue funcionando
- V5 importa
- V5 no escribe de vuelta sobre el sistema actual

Así bajamos muchísimo el riesgo.

## Ejemplo de uso

```bash
& "C:\Users\Usuario\AppData\Local\Programs\Python\Python313\python.exe" scripts\apply_migrations.py
```

Y después:

```bash
& "C:\Users\Usuario\AppData\Local\Programs\Python\Python313\python.exe" scripts\import_from_v413.py
```

O para ver la secuencia resumida:

```bash
& "C:\Users\Usuario\AppData\Local\Programs\Python\Python313\python.exe" scripts\bootstrap_v5.py --commit-import
```

Para correr la sync real con Dux:

```bash
& "C:\Users\Usuario\AppData\Local\Programs\Python\Python313\python.exe" scripts\run_dux_sync.py
```

Eso genera un preview local.

Para grabar en Supabase:

```bash
& "C:\Users\Usuario\AppData\Local\Programs\Python\Python313\python.exe" scripts\import_from_v413.py --commit
```
