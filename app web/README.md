# Buena Vida - App Web de Pedidos

Version web de la app generadora de pedidos a proveedores. Hace el mismo pedido que
la desktop `../app local/app_buena_vida_v4_17.py` pero se puede usar desde cualquier
lado (no atada a una sola PC). Corre en un VPS.

La desktop NO se apaga: se sigue usando siempre. Usar la web en su lugar es decision
del usuario, cuando quiera. No hay apagados programados.

La fuente de verdad del proyecto es `ROADMAP.md`. Leer eso primero.

## Direccion (resumen)

- Los datos se manejan IGUAL que en la desktop: la Google Sheet es la fuente de verdad.
- Supabase esta descartado del camino critico (posible mejora futura, no ahora).
- La web hace lo mismo que la desktop: lee la Sheet, calcula faltantes, exporta el
  Excel por proveedor.
- Mientras se desarrolla, la desktop se sigue usando y NO se toca.

## Stack

- FastAPI (backend + paginas HTML server-side)
- Jinja2 templates + CSS simple
- gspread / google-auth para leer la Google Sheet
- openpyxl para exportar el Excel del pedido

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
- `http://127.0.0.1:8000/orders?mode=weekly`
- `http://127.0.0.1:8000/orders?mode=extraordinary`

Mientras no haya credenciales de Google configuradas, la app usa datos mock para no
bloquear el desarrollo.
