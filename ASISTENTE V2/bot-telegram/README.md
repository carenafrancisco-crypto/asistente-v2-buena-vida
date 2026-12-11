# Bot de pendientes

Solo chats privados, y solo gente del equipo (`equipo.json` en `BOT_DATOS`). Si escribe alguien nuevo, a Francisco le llega un aviso con botones: Empleado San Jorge / Empleado El Trebol / Socia / No. Con `/equipo` ve quien esta y saca gente. Roles: empleado (sucursal fija), socia (anota y ve todo), carga en Dux (Tati: aviso del lunes y boton Cargado), admin (Francisco). Se le escribe o se le manda un audio como se habla:
la IA (DeepSeek; los audios los pasa a texto Groq) separa lo que se llevaron, lo vencido, lo que falta, compras,
pagos y tareas, lo guarda y muestra lo que anoto con Deshacer, Corregir y Cambiar sucursal. Si la IA falla usa
reglas simples y, si no alcanza, pregunta "Que es esto?". Los lunes 9:00 le manda a Tati lo que hay para cargar en
Dux con un boton Cargado.

1. Copia `.env.example` a `.env` y completa `TELEGRAM_TOKEN`, `ALEXA_TOKEN`, `ADMINS` (ids separados por coma; solo
   se usa la primera vez para armar `equipo.json`; si falta usa `CHATS_PERMITIDOS`), `DEEP_SEEK_KEY` y `GROQ_API_KEY`. `BV_APPWEB` tiene por defecto `https://erp.buenavidaonline.com`.
   `BOT_DATOS` es la carpeta donde guarda la memoria y la cola (por defecto `datos`). `CARGA_DUX` es quien carga en Dux
   (por defecto Tati).
2. Instala: `python -m pip install -r requirements.txt`.
3. Corre: `python bot.py`. Usa long polling; no hace falta webhook.
4. Pruebas sin internet: `python -m pytest -q`. Contra la IA real (menos de un centavo por frase): `python probar_ia.py`.

Docker: `docker build -t buena-vida-bot .` y
`docker run -d --restart unless-stopped --env-file bot.env -e BOT_DATOS=/datos -v /opt/data/bot-telegram:/datos buena-vida-bot`.
Sin el `-v`, un reinicio borra la memoria y la cola. Nunca subas `.env`.
