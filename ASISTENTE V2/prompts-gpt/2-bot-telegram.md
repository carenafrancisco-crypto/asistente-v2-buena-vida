# Tarea: bot de Telegram para la lista de pendientes de Buena Vida

Repo: github.com/carenafrancisco-crypto/asistente-v2-buena-vida. Rama base: `main`. Trabaja en la rama nueva `gpt/bot-telegram`.

## Reglas (leelas primero)
1. Commit + push a `gpt/bot-telegram` despues de cada paso que funciona (no todo al final). Nunca a `main`.
2. Todo va en la carpeta `ASISTENTE V2/bot-telegram/` (creala si no esta; el `.env` con claves nunca se sube: ya lo ignora el `.gitignore`
   de la raiz). No toques nada fuera de esa carpeta.
3. Solo ASCII en codigo y comentarios. Lo que el bot le escribe a la gente: castellano rioplatense simple, con voseo, sin palabras tecnicas.
4. Terminado = `cd "ASISTENTE V2/bot-telegram" && python -m pytest -q` pasa, sin internet.

## Que existe
Una app web (FastAPI) ya publicada tiene la lista de pendientes de dos dieteticas (sucursales `san-jorge` y `el-trebol`).
Hoy se anota con Alexa; el bot es el respaldo cuando Alexa falla. API (base `BV_APPWEB`, header `X-Alexa-Token: <ALEXA_TOKEN>`):
- `POST /api/pendientes` body `{"texto": str, "origen": "telegram"}` -> 201 `{"item": {...}, "nuevo": bool}`. El servidor decide
  lista y sucursal solo. Tambien acepta `"lista"` y `"sucursal"` explicitas (las dos juntas).
  `nuevo=false` = ya estaba anotado hace un momento (no duplica).
- `GET /api/pendientes?lista=&sucursal=&estado=abierto&limite=50` -> `{"items": [...], "total": int}`.
- `POST /api/pendientes/{id}/hecho` body `{"quien": str}` -> `{"item": {...}}`; 404 si no existe.
- Item: `{"id", "texto", "frase", "lista", "sucursal", "origen", "estado", "creado", ...}`.
  Listas: `faltantes` (falta en el local), `compras`, `pagos`, `tareas`.
- Sin token correcto: 401.

## Que hay que hacer
Bot en Python con `python-telegram-bot` (v21+), long polling (sin webhook), `httpx` para la API.
Variables (`.env.example` con nombres, sin valores): `TELEGRAM_TOKEN`, `BV_APPWEB` (por defecto `https://erp.buenavidaonline.com`),
`ALEXA_TOKEN`, `CHATS_PERMITIDOS` (ids de usuario de Telegram separados por coma).
1. Solo responde a usuarios en `CHATS_PERMITIDOS`. A otro le dice "Este bot es privado." y escribe su id en el log
   (asi Francisco lo puede sumar). Solo chats privados.
2. Texto libre = anotar: manda `texto` + `origen: "telegram"` y contesta corto: "Anotado en Faltantes - San Jorge: <texto>".
   Si `nuevo` es false: "Eso ya estaba anotado." Abajo, botones para corregir lista o sucursal: corregir = marcar hecho
   el item y volver a anotarlo con lista y sucursal explicitas.
3. `/lista` (y boton "Ver pendientes"): primero elegir sucursal (San Jorge / El Trebol / Las dos), despues muestra los abiertos
   agrupados por lista, cada uno con un boton "Hecho" (callback con el id). Hecho -> `POST .../hecho` con `quien` = nombre de
   Telegram de la persona; el mensaje se actualiza sacando ese renglon.
4. `/start` y `/ayuda`: tres lineas de como se usa.
5. Si la API falla o tarda (timeout 8 s): "No pude conectarme con la app. Proba de nuevo en un rato." Nunca mostrar el error tecnico.
6. `Dockerfile` chico (python:3.12-slim) y `requirements.txt` con versiones fijas. `README.md` corto: variables y como correrlo.

## Tests
Con `httpx.MockTransport` (o respx) para la API y sin conectarse a Telegram: probar la logica separada de los handlers
(armar textos y botones, permitido/no permitido, anotar nuevo/repetido, corregir, hecho, error de API). Separar la logica de
la libreria de Telegram para poder testearla.

## Al terminar
Escribi que hiciste, que tests corriste con su resultado y dudas. No hagas merge. No publiques ni corras el bot con el token real.
