# Tarea 5: auditoria de la app web (SOLO LEER Y REPORTAR)

Rama nueva `gpt/auditoria` desde main. NO cambies ningun archivo de codigo. Lo unico que escribis es
`ASISTENTE V2/auditorias/gpt-app-web-2026-12.md` (commit + push a `gpt/auditoria` cuando lo tengas; nunca a main, nunca merge).

## Que es
`app web/`: FastAPI + Jinja + JS. Publicada en un servidor de 2 GB (Docker, contenedor con tope de 350 MB, DATA_DIR =
/opt/data/pedidos es un volumen). La usan 2-3 personas de dos dieteticas para generar los pedidos semanales a distribuidoras.
- La cuenta del pedido (`app/services/order_math.py`, `app/repositories/sheets_orders.py`) es copia fiel de una app de
  escritorio y se probo con un comparador (cientos de casos, 0 diferencias). Si ves algo raro ahi, reportalo pero no
  propongas "mejorar" la cuenta: tiene que dar igual que la otra.
- Lee y escribe una Google Sheet (la sincronizacion con el ERP Dux a las 5:00 escribe la planilla, con backup antes).
- `pedidos.sqlite` y `pendientes.sqlite` en DATA_DIR (pedidos guardados, faltantes, foto diaria del stock).
- Entrada: usuario y clave (cookie), un token para un programa piloto (header X-BV-Token, puede leer, no marcar pedidos) y
  un token para Alexa/bot (X-Alexa-Token, solo /api/pendientes). Mira `app/main.py` y `app/core/auth.py`.
- Lee compras del ERP Dux (solo lectura) en `app/services/dux_boletas.py`.

## Que buscar (en este orden)
1. Seguridad: quien puede entrar a que, si un token sirve para mas de lo que debe, fuerza bruta, inyeccion SQL, XSS en las
   pantallas (`app/static/js/*.js` arma HTML), datos sensibles en logs o respuestas.
2. Perdida o corrupcion de datos: SQLite (transacciones, concurrencia), escritura de la planilla, la copia diaria
   (`app/services/copia_bases.py`).
3. Que la app se caiga o se cuelgue: memoria, llamadas lentas a Dux o Google que bloqueen, errores no atrapados.
4. Errores de logica en lo nuevo: `pedidos_store.py`, `api/pedidos.py`, `dux_boletas.py`, `static/js/pedidos.js`, `static/js/orders.js`.
Ignora estilo, nombres, falta de tipos y "refactors". Solo cosas que pueden romper algo de verdad.

## Formato del informe
Para cada hallazgo: GRAVEDAD (alta / media / baja), archivo:linea, que pasa, un ejemplo concreto de como se dispara, y el
arreglo en 1-3 lineas. Primero los de gravedad alta. Si no estas seguro de algo, ponelo en una seccion aparte "dudas".
Corre los tests (`cd "app web" && python -m pytest -q`) y anota el resultado.
Al terminar decime cuantos hallazgos hay de cada gravedad y el nombre de la rama.
