# Alexa "Buena Vida" - lista de pendientes - Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [x]`) syntax for tracking.

**Goal:** Los chicos dicen por voz "Alexa, pedile a Buena Vida que anote que falta avena" y queda en una lista del servidor (4 listas, 2 sucursales) que despues leen el bot de Telegram y el piloto.

**Architecture:** La app web (FastAPI, contenedor buenavida-pedidos) suma una tabla SQLite en DATA_DIR, un clasificador por palabras y 3 endpoints protegidos por un token propio (header `X-Alexa-Token`). La habilidad Alexa-hosted solo arma la frase, llama al servidor con 4 s de tope y habla la respuesta.

**Tech Stack:** Python 3.13 + FastAPI + sqlite3 (stdlib) + pytest; Node.js (ask-sdk-core, modulo `https` nativo) en Alexa-hosted; ASK CLI 2.30.7.

**Spec:** `docs/superpowers/specs/2026-12-07-alexa-buena-vida-design.md`

## Global Constraints

- Primera regla: commit + push despues de cada paso que funciona (no al final).
- ASCII en codigo, docs y textos de la app. El texto que HABLA Alexa si lleva tildes.
- Sucursales con los valores que ya usa la app: `san-jorge` (por defecto) y `el-trebol`.
- Listas: `faltantes`, `compras`, `pagos`, `tareas`.
- Prioridad si hay varias palabras: Pagos > Compras > Faltantes > Tareas.
- Una frase = un item. Sin lista reconocida -> `tareas`. Nunca "no entendi" si hubo texto.
- Repetido: mismo texto + lista + sucursal con item abierto creado hace < 120 s -> se devuelve ese, no se crea otro.
- Falla o > 4 s: Alexa dice "No pude guardarlo, mandaselo al asistente de Telegram." Nunca "Anote" sin guardado.
- ALEXA_TOKEN solo abre `/api/pendientes*`. Nunca en git, tablero ni pantalla. No reusar `auth_pilot_token`.
- No tocar la planilla de Google.
- Deploy al VPS: solo con OK explicito de Francisco en el momento. Comando de deploy del ROADMAP; nunca `up -d` pelado.

## Review Focus

- Frase con tildes y mayusculas como las manda Alexa ("Faltan Almendras", "se acabó") -> misma lista que sin tildes. Test en Task 1.
- Frase que es solo la palabra clave ("falta", "anota") -> se guarda el texto original en `tareas`, no un item vacio. Test en Task 1.
- Token de Alexa usado en otra ruta (`/orders`, `/api/...`) -> 401. Test en Task 3.
- Doble envio por reintento -> un solo item. Test en Task 2.
- Servidor sin `data_dir` (en la compu) -> la base se crea en la carpeta de la app web sin romper. Test en Task 2 (tmp_path).

---

### Task 1: Clasificador de frases

**Files:**
- Create: `app web/app/services/pendientes_reglas.py`
- Test: `app web/tests/test_pendientes_reglas.py`

**Interfaces:**
- Produces: `clasificar(frase: str) -> dict` con claves `texto` (str, limpio, minusculas, sin tildes), `lista` (str), `sucursal` (str). Constantes `LISTAS = ("faltantes", "compras", "pagos", "tareas")`, `SUCURSALES = ("san-jorge", "el-trebol")`.

- [x] **Step 1: Write the failing test** (parametrizado, una fila por frase)

```python
CASOS = [
    ("falta avena", "faltantes", "san-jorge", "avena"),
    ("faltan almendras", "faltantes", "san-jorge", "almendras"),
    ("Faltan Almendras", "faltantes", "san-jorge", "almendras"),
    ("se acabó la yerba", "faltantes", "san-jorge", "yerba"),
    ("se termino el aceite de coco", "faltantes", "san-jorge", "aceite de coco"),
    ("no queda miel", "faltantes", "san-jorge", "miel"),
    ("no hay pasas de uva", "faltantes", "san-jorge", "pasas de uva"),
    ("quedan pocas almendras", "faltantes", "san-jorge", "almendras"),
    ("necesitamos stevia", "faltantes", "san-jorge", "stevia"),
    ("que falta avena", "faltantes", "san-jorge", "avena"),
    ("hay que comprar bolsas", "compras", "san-jorge", "bolsas"),
    ("anota para comprar detergente", "compras", "san-jorge", "detergente"),
    ("comprar papel de cocina", "compras", "san-jorge", "papel de cocina"),
    ("falta comprar leche", "compras", "san-jorge", "leche"),
    ("hay que pagar la luz", "pagos", "san-jorge", "la luz"),
    ("pagarle al de las semillas", "pagos", "san-jorge", "al de las semillas"),
    ("vence el alquiler el 10", "pagos", "san-jorge", "vence el alquiler el 10"),
    ("falta pagar la luz", "pagos", "san-jorge", "la luz"),
    ("acordate de llamar al contador", "tareas", "san-jorge", "llamar al contador"),
    ("limpiar la heladera", "tareas", "san-jorge", "limpiar la heladera"),
    ("hay que ordenar el deposito", "tareas", "san-jorge", "ordenar el deposito"),
    ("para el trebol que falta avena", "faltantes", "el-trebol", "avena"),
    ("en el Trébol no queda miel", "faltantes", "el-trebol", "miel"),
    ("falta avena para el trebol", "faltantes", "el-trebol", "avena"),
    ("trebol hay que pagar el gas", "pagos", "el-trebol", "el gas"),
    ("falta", "tareas", "san-jorge", "falta"),
    ("anota", "tareas", "san-jorge", "anota"),
]

@pytest.mark.parametrize("frase,lista,sucursal,texto", CASOS)
def test_clasificar(frase, lista, sucursal, texto):
    assert clasificar(frase) == {"texto": texto, "lista": lista, "sucursal": sucursal}
```

- [x] **Step 2: Run** `cd "app web" && python -m pytest tests/test_pendientes_reglas.py -q` -> FAIL (modulo no existe).

- [x] **Step 3: Implement `clasificar` in `pendientes_reglas.py`**

Orden: normalizar (minusculas, sin tildes con `unicodedata`, espacios simples) -> sacar sucursal (`(para|en)? el trebol` o `trebol` -> `el-trebol`) -> sacar arranques repetidos al inicio (`anota`, `anote`, `anotar`, `apunta`, `agrega`, `que`, `para`, `hay que`, `acordate de`, `pendiente`; "hay que" solo si no le sigue comprar/pagar) -> elegir lista por prioridad buscando frases clave como palabras enteras -> sacar del texto la frase clave y lo que la precede de ese tipo (`hay que`, `falta`), y articulos sueltos al inicio solo en faltantes/compras (`el`, `la`, `los`, `las`) -> si queda vacio, texto = frase normalizada original y lista `tareas`.
Frases clave: pagos `hay que pagar`, `pagarle`, `pagar`, `pago`, `vence` (con `vence` el texto NO se recorta); compras `hay que comprar`, `comprar`, `compra`; faltantes `se acabo`, `se termino`, `no hay`, `no queda`, `quedan pocas`, `quedan pocos`, `necesitamos`, `faltan`, `falta`.

- [x] **Step 4: Run** -> PASS (27 casos).
- [x] **Step 5: Commit** `feat(pendientes): classify voice phrases into list and branch`

---

### Task 2: Guardado en SQLite

**Files:**
- Create: `app web/app/services/pendientes_store.py`
- Test: `app web/tests/test_pendientes_store.py`

**Interfaces:**
- Consumes: `get_settings().data_dir`.
- Produces:
  - `db_path() -> Path`: `Path(data_dir or <carpeta app web>) / "pendientes.sqlite"`.
  - `crear(texto: str, lista: str, sucursal: str, origen: str) -> tuple[dict, bool]` (item, nuevo).
  - `listar(lista: str | None = None, sucursal: str | None = None, estado: str = "abierto", limite: int = 50) -> tuple[list[dict], int]` (items mas nuevos primero, total sin limite).
  - `cerrar(item_id: int, quien: str) -> dict | None`.
  - Item: `{"id", "texto", "lista", "sucursal", "origen", "creado", "estado", "cerrado_por", "cerrado"}`; fechas `"AAAA-MM-DD HH:MM:SS"` hora local; estado `abierto`/`hecho`.

- [x] **Step 1: Write failing tests** (fixture: `monkeypatch.setattr(get_settings(), "data_dir", str(tmp_path))`)
  - `test_crear_y_listar`: crear 2 -> `listar()` devuelve 2, el ultimo primero, total 2.
  - `test_repetido_no_duplica`: `crear` 2 veces igual -> segunda `nuevo is False`, mismo id, total 1.
  - `test_repetido_viejo_si_crea`: tras forzar `creado` a hace 200 s (UPDATE directo) -> nuevo item.
  - `test_filtros`: `listar(lista="pagos")`, `listar(sucursal="el-trebol")` filtran; `limite=1` -> 1 item y total real.
  - `test_cerrar`: `cerrar(id, "telegram:Tati")` -> estado `hecho`, `cerrado_por` igual; ya no sale en `listar()`; `cerrar(999, "x") is None`.
  - `test_sin_data_dir`: con `data_dir=""` `db_path().parent` es la carpeta `app web`.
- [x] **Step 2: Run** `python -m pytest tests/test_pendientes_store.py -q` -> FAIL.
- [x] **Step 3: Implement** con `sqlite3`, conexion por llamada, `CREATE TABLE IF NOT EXISTS` al conectar.
- [x] **Step 4: Run** -> PASS. Agregar `pendientes.sqlite` a `app web/.gitignore` si la base cae en la carpeta.
- [x] **Step 5: Commit** `feat(pendientes): sqlite store with dedupe`

---

### Task 3: Endpoints y llave

**Files:**
- Create: `app web/app/api/pendientes.py`
- Modify: `app web/app/core/config.py` (`alexa_token: str = ""`), `app web/app/core/auth.py` (`alexa_ok`), `app web/app/main.py` (middleware + `include_router`)
- Test: `app web/tests/test_pendientes_api.py`

**Interfaces:**
- Consumes: `clasificar` (Task 1), `crear/listar/cerrar` (Task 2).
- Produces (contrato para la habilidad y el bot):
  - `POST /api/pendientes` body `{"texto": str, "lista"?: str, "sucursal"?: str, "origen"?: str="alexa"}` -> 201 `{"item": {...}, "nuevo": bool}`. Si vienen `lista` y `sucursal` validas no se clasifica (texto tal cual, sin espacios de mas). Texto vacio o solo espacios -> 422. Lista/sucursal invalida -> 422.
  - `GET /api/pendientes?lista=&sucursal=&estado=abierto&limite=5` -> 200 `{"items": [...], "total": int}`.
  - `POST /api/pendientes/{id}/hecho` body `{"quien": str}` -> 200 `{"item": {...}}` o 404.
  - `alexa_ok(s: Settings, token: str | None) -> bool` (igual que `pilot_ok` con `s.alexa_token`).
  - Middleware: deja pasar si `path.startswith("/api/pendientes") and alexa_ok(s, request.headers.get("x-alexa-token"))`; sesion y piloto siguen entrando como hoy.

- [x] **Step 1: Write failing tests** (auth prendida: `auth_enabled=True`, `auth_session_secret="x"*32`, `alexa_token="t"*32`, `data_dir=tmp_path`)
  - `test_anotar_clasifica`: POST `{"texto": "para el trebol que falta avena"}` con token -> 201, item lista `faltantes`, sucursal `el-trebol`, texto `avena`, origen `alexa`.
  - `test_anotar_con_lista_explicita`: POST `{"texto": "Avena fina", "lista": "compras", "sucursal": "san-jorge", "origen": "telegram"}` -> item tal cual.
  - `test_texto_vacio_422` y `test_lista_invalida_422`.
  - `test_leer_y_cerrar`: crear 3, GET `limite=2` -> 2 items y total 3; POST hecho -> 200; GET -> total 2; hecho id 999 -> 404.
  - `test_sin_token_401`: POST sin header -> 401; token equivocado -> 401.
  - `test_token_alexa_no_abre_otras_rutas`: GET `/orders?mode=weekly` y GET `/sync` con `X-Alexa-Token` -> no 200 (303 o 401).
  - `test_token_vacio_no_abre`: con `alexa_token=""` y header `""` -> 401.
- [x] **Step 2: Run** `python -m pytest tests/test_pendientes_api.py -q` -> FAIL.
- [x] **Step 3: Implement** router con modelos pydantic; `alexa_ok`; rama del middleware; `app.include_router(pendientes_router)`.
- [x] **Step 4: Run** toda la suite `python -m pytest -q` -> pasan las nuevas y las viejas (los 2 errores de PermissionError en temp son previos y no relacionados; dejarlo dicho si aparecen).
- [x] **Step 5: Commit** `feat(pendientes): api with its own alexa token`

---

### Task 4: Habilidad de Alexa

**Files (fuera del repo nuestro; viven en el repo de Amazon, la carpeta esta en .gitignore):**
- Modify: `ASISTENTE V2/alexa-prueba/skill/lambda/index.js`
- Create: `ASISTENTE V2/alexa-prueba/skill/lambda/secreto.js` (`module.exports = { URL: "https://erp.buenavidaonline.com", TOKEN: "" }`; el token se pone en Task 5)
- Modify: `ASISTENTE V2/alexa-prueba/skill/skill-package/interactionModels/custom/{es-ES,es-MX,es-US}.json` (los 3 iguales)

**Interfaces:**
- Consumes: contrato HTTP de Task 3.

- [x] **Step 1: Modelo de interaccion.** `AnotarIntent` (slot `texto`, AMAZON.SearchQuery) con muestras `<arranque> {texto}` para cada arranque: anota, anota que, anota para, anote, que anote, que anote que, anotar, apunta, que apunte, agrega, que agregue, hay que, necesitamos, falta, faltan, que falta, que faltan, se termino, se acabo, no hay, no queda, quedan pocas, quedan pocos, comprar, hay que comprar, pagar, hay que pagar, vence, acordate de, llamar a, pendiente, para el trebol, en el trebol (con y sin tilde donde aplique: anotá, apuntá, agregá, se terminó, se acabó, trébol). `ConsultarIntent` con slot `lista` tipo propio `LISTA` (faltantes: falta/faltan/faltantes; compras: comprar/compras; pagos: pagar/pagos; tareas: tareas/hacer) y muestras: "que falta", "que hay pendiente", "que hay que {lista}", "que {lista} hay", "lee la lista", "lee los {lista}", "que tengo pendiente". Mantener Help/Cancel/Stop/NavigateHome/Fallback.
- [x] **Step 2: Verificar el modelo** `cd "ASISTENTE V2/alexa-prueba/skill" && ask deploy` (solo modo desarrollo de la cuenta; no publica) -> "Skill package deployed and all models built".
- [x] **Step 3: `index.js`.** Funcion `llamar(metodo, ruta, body) -> Promise<object>` con modulo `https`, header `X-Alexa-Token`, `timeout` 4000 ms que rechaza. Handlers:
  - Anotar: POST `{texto, origen:"alexa"}`. Habla: `Anoté{sucursal==="el-trebol" ? " para El Trébol" : ""}, en {lista}: {texto}.` Sin texto -> "¿Qué querés que anote?" con reprompt. Error/timeout -> "No pude guardarlo, mandaselo al asistente de Telegram."
  - Consultar: GET `?estado=abierto&limite=5` (+`lista` si vino). Habla hasta 5 textos separados por coma (agrega " en El Trébol" a los de esa sucursal) y "y quedan N más" si `total > 5`; vacio -> "No hay nada pendiente." Error -> "No pude leer la lista, probá en un rato."
  - Inicio: "Hola, soy Buena Vida. ¿Qué anoto?" con reprompt "Decime, por ejemplo: falta avena."
  - Fallback: "No entendí. Decí, por ejemplo: falta avena, o qué falta."
  - `withCustomUserAgent('buena-vida/1')`.
- [x] **Step 4: Runtime.** `ask smapi get-alexa-hosted-skill-metadata -s amzn1.ask.skill.f5ed98a7-137e-4d24-9840-4ea7cf8fefd2` y ver si se puede subir de `NODE_16_X`; si se puede, subir; si no, seguir en 16 (el codigo usa solo `https` nativo, anda igual). Dejar dicho cual quedo.
- [x] **Step 5: Guardar en el repo de Amazon** `git add -A && git commit -m "Buena Vida: anotar y consultar" && git push` dentro de `skill/` (es el repo CodeCommit de la habilidad). En el repo nuestro: commit del plan tildado.

---

### Task 5: Puesta en marcha (requiere OK de Francisco)

- [x] **Step 1: Pedir OK a Francisco** en una linea: "Esta listo para subir al servidor la lista de pendientes. ¿Lo subo?" Esperar el si.
- [x] **Step 2: Token.** Generar 32+ caracteres al azar en la compu (`python -c "import secrets;print(secrets.token_urlsafe(32))" > archivo temporal en scratchpad`), sin mostrarlo. Agregar `ALEXA_TOKEN=...` al env del contenedor pedidos en el VPS (buscar el archivo con `grep -l AUTH_PILOT_TOKEN /opt/stack/*.env`), backup del env antes. Ponerlo en `secreto.js`. Borrar el temporal.
- [x] **Step 3: Deploy** con el comando del ROADMAP (git archive + scp + `docker compose build pedidos && docker compose up -d --no-deps pedidos`).
- [x] **Step 4: Verificar en vivo** (token leido del archivo, nunca impreso): POST "falta prueba de alexa" -> 201 con lista `faltantes`; GET -> aparece; POST hecho -> 200; sin token -> 401; `/orders` con token de Alexa -> no 200; tienda https://buenavidaonline.com/es -> 200.
- [x] **Step 5: Habilidad con token** -> push al repo de Amazon; `ask dialog --locale es-US` (y es-MX) con: "abri buena vida" / "falta avena" / "pedile a buena vida que anote que hay que pagar la luz" / "preguntale a buena vida que falta". Cerrar con hecho los items de prueba.
- [ ] **Step 6: Prueba en el Echo de San Jorge** con Francisco (las 2 formas del cartel + la rutina "Alexa, pendiente"). Ajustar muestras segun lo que falle y reimprimir el cartel (`ASISTENTE V2/alexa-prueba/cartel-comandos.html` -> PDF) sin "Version de prueba".
- [x] **Step 7: Cierre.** Actualizar `ASISTENTE V2/PLAN.md` (SEGUIR ACA) y commit + push.
