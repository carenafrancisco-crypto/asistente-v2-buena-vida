# App Layer

Para el MVP, la interfaz web va dentro de FastAPI usando:

- `templates/` para páginas HTML
- `static/` para CSS y JavaScript
- `api/` para endpoints
- `services/` para reglas del negocio

Eso da una app chica y muy mantenible.

Si en el futuro hace falta un frontend separado, se podrá extraer sin rehacer la lógica principal.
