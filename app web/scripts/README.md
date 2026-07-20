# Scripts

Direccion actual del proyecto: ver `../ROADMAP.md`. La fuente de verdad es la Google
Sheet (Opcion A). Supabase quedo descartado del camino critico.

## Vigente

- `import_from_v413.py`
  - lee la Google Sheet de la desktop (`Stock`, `proveedores datos`,
    `Stock real y codigos de product`). Util como referencia de parseo de esas hojas.
- `check_setup.py`
  - valida que partes del setup estan completas, sin imprimir secretos.

## Legacy (Supabase-era, NO es el camino actual)

Estos scripts se escribieron cuando el plan era migrar todo a Supabase. Se dejan por
referencia historica pero no son la direccion vigente:

- `apply_migrations.py` - aplica migraciones SQL a Supabase.
- `bootstrap_v5.py` - secuencia de bootstrap contra Supabase.
- `run_dux_sync.py` - sync Dux que graba snapshots en Supabase.

Si en el futuro se retoma Supabase como upgrade, revisar estos primero.
