# Bot de pendientes

Usa solo chats privados de los usuarios en `CHATS_PERMITIDOS`. Anota textos, permite ver pendientes, corregir lista o sucursal y marcar como hecho.

1. Copia `.env.example` a `.env` y completa `TELEGRAM_TOKEN`, `ALEXA_TOKEN` y `CHATS_PERMITIDOS` (ids de usuario separados por coma). `BV_APPWEB` tiene por defecto `https://erp.buenavidaonline.com`.
2. Instala: `python -m pip install -r requirements.txt`.
3. Corre: `python bot.py`. Usa long polling; no hace falta webhook.
4. Pruebas sin internet: `python -m pytest -q`.

Para Docker: `docker build -t buena-vida-bot .` y `docker run --env-file .env buena-vida-bot`. Nunca subas `.env`.
