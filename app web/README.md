# Buena Vida V5 Web

Base inicial para la nueva app web de Buena Vida.

Objetivo: reemplazar de forma gradual la app desktop `v4.13` con una app web simple, clara y lista para crecer, sin tocar la versión estable actual.

## Decisión técnica principal

Para el MVP conviene una sola app web en FastAPI que sirva:

- backend HTTP/API
- páginas web renderizadas del lado servidor
- archivos estáticos simples

Y usar Supabase para:

- base de datos PostgreSQL
- autenticación
- storage de archivos exportados

Esto evita tener dos proyectos grandes desde el día 1 y mantiene una base prolija para escalar después.

Por ahora la app usa datos mock en `app/data/` para que podamos avanzar sin bloquear el proyecto por credenciales.
La idea es que el reemplazo por Supabase sea sobre la capa de repositorios, no rehaciendo pantallas ni servicios.

La app ahora detecta una fuente de datos:

- `mock`: si faltan datos de Supabase
- `supabase`: si encuentra configuracion suficiente en el `.env`

## Estructura propuesta

```text
buena-vida-v5-web/
├─ app/
│  ├─ api/
│  ├─ core/
│  ├─ models/
│  ├─ repositories/
│  ├─ schemas/
│  ├─ services/
│  ├─ templates/
│  ├─ static/
│  └─ main.py
├─ docs/
│  └─ BLUEPRINT_V5.md
├─ scripts/
│  └─ README.md
├─ supabase/
│  └─ migrations/
│     └─ 0001_initial.sql
└─ tests/
```

## Arranque local

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
uvicorn app.main:app --reload
```

Abrir:

- `http://127.0.0.1:8000/dashboard`
- `http://127.0.0.1:8000/setup`
- `http://127.0.0.1:8000/orders?mode=weekly`
- `http://127.0.0.1:8000/orders?mode=extraordinary`

## Chequeo rapido de setup

Tambien se puede validar la configuracion con:

```bash
& "C:\Users\Usuario\AppData\Local\Programs\Python\Python313\python.exe" scripts\check_setup.py
```

Ese chequeo no imprime secretos. Solo muestra que partes del setup estan completas.

## Qué entra en el MVP real

- login
- catálogo base de productos
- proveedores
- stock por sucursal
- sync con Dux
- generación de pedido semanal
- generación de pedido extraordinario
- revisión antes de exportar
- exportación de pedido
- pantalla para productos con datos incompletos

## Qué dejamos para después

- importación de ventas históricas
- Pareto
- clientes
- tareas / marketing / IA

## Importación desde V4.13

La fuente principal de importación ya no es el Excel local.
Para la base inicial de V5 vamos a usar el Google Sheet de Drive que hoy consume `v4.13`.

El script preparado para eso es:

- `scripts/import_from_v413.py`

Lee estas hojas:

- `Stock`
- `proveedores datos`
- `Stock real y codigos de product`

Y arma el modelo base de V5:

- `locations`
- `suppliers`
- `products`
- `product_suppliers`
- `product_location_settings`
- `stock_snapshots`

Todo eso ya queda contemplado en el diseño, pero no lo metemos en la primera salida.
