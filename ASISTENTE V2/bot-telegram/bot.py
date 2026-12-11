import logging
import os

import httpx
from dotenv import load_dotenv
from telegram import InlineKeyboardButton, InlineKeyboardMarkup
from telegram.error import BadRequest
from telegram.ext import ApplicationBuilder, CallbackQueryHandler, CommandHandler, MessageHandler, filters

from logic import ApiError, PendientesAPI, es_saludo, leer_retiro, permitido
from vista import (ERROR_API, PRIVADO, confirmado, elegir_correccion, elegir_sucursal, inicio, pendientes,
                   retiro_anotado, retiro_pedir_texto, retiro_sucursal)


log = logging.getLogger(__name__)


def teclado(filas):
    return InlineKeyboardMarkup([
        [InlineKeyboardButton(etiqueta, callback_data=valor) for etiqueta, valor in fila]
        for fila in filas
    ])


async def acceso(update, context):
    chat = update.effective_chat
    usuario = update.effective_user
    if not chat or not usuario or chat.type != "private":
        return False
    if not permitido(usuario.id, chat.type, context.application.bot_data["permitidos"]):
        log.warning("Usuario no permitido: %s", usuario.id)
        if update.callback_query:
            await update.callback_query.answer()
            await update.callback_query.message.reply_text(PRIVADO)
        else:
            await update.message.reply_text(PRIVADO)
        return False
    return True


async def ayuda(update, context):
    if not await acceso(update, context):
        return
    mensaje, filas = inicio()
    await update.message.reply_text(mensaje, reply_markup=teclado(filas))


async def lista(update, context):
    if not await acceso(update, context):
        return
    mensaje, filas = elegir_sucursal()
    await update.message.reply_text(mensaje, reply_markup=teclado(filas))


async def texto_libre(update, context):
    if not await acceso(update, context):
        return
    api = context.application.bot_data["api"]
    sucursal = context.user_data.pop("retiro_sucursal", None)
    if sucursal:  # vino de "Me lleve algo": esto es lo que se llevo
        try:
            resultado = await api.anotar(update.message.text, "retiros", sucursal,
                                         f"telegram ({update.effective_user.full_name})")
        except ApiError:
            context.user_data["retiro_sucursal"] = sucursal
            await update.message.reply_text(ERROR_API)
            return
        mensaje, filas = retiro_anotado(resultado["item"])
        await update.message.reply_text(mensaje, reply_markup=teclado(filas))
        return
    if es_saludo(update.message.text):
        mensaje, filas = inicio()
        await update.message.reply_text(mensaje, reply_markup=teclado(filas))
        return
    retiro = leer_retiro(update.message.text)
    if retiro is not None:  # escribio "me lleve ..." sin tocar el boton
        context.user_data["retiro_texto"] = retiro
        mensaje, filas = retiro_sucursal()
        await update.message.reply_text(mensaje, reply_markup=teclado(filas))
        return
    try:
        resultado = await api.anotar(update.message.text)
    except ApiError:
        await update.message.reply_text(ERROR_API)
        return
    item = resultado["item"]
    context.user_data.setdefault("items", {})[item["id"]] = item
    mensaje, filas = confirmado(resultado)
    await update.message.reply_text(mensaje, reply_markup=teclado(filas))


async def mostrar_pagina(api, context, sucursal, pagina):
    datos = await api.listar("" if sucursal == "ambas" else sucursal, limite=min(200, (pagina + 1) * 40))
    context.user_data.setdefault("items", {}).update({item["id"]: item for item in datos["items"]})
    return pendientes(datos, sucursal, pagina)


async def botones(update, context):
    if not await acceso(update, context):
        return
    query = update.callback_query
    await query.answer()
    dato = query.data
    api = context.application.bot_data["api"]
    quien = update.effective_user.full_name

    try:
        if dato == "lista":
            mensaje, filas = elegir_sucursal()
        elif dato == "rt":
            context.user_data.pop("retiro_texto", None)
            mensaje, filas = retiro_sucursal()
        elif dato.startswith("rs:"):
            texto = context.user_data.pop("retiro_texto", "")
            if texto:
                resultado = await api.anotar(texto, "retiros", dato[3:], f"telegram ({quien})")
                mensaje, filas = retiro_anotado(resultado["item"])
            else:
                context.user_data["retiro_sucursal"] = dato[3:]
                mensaje, filas = retiro_pedir_texto(dato[3:])
        elif dato.startswith("ver:"):
            partes = dato.split(":")
            sucursal = partes[1]
            pagina = int(partes[2]) if len(partes) > 2 else 0
            mensaje, filas = await mostrar_pagina(api, context, sucursal, pagina)
        elif dato.startswith("h:"):
            partes = dato.split(":")
            item_id, sucursal = partes[1:3]
            pagina = int(partes[3]) if len(partes) > 3 else 0
            await api.hecho(int(item_id), quien)
            context.user_data.setdefault("items", {}).pop(int(item_id), None)
            mensaje, filas = await mostrar_pagina(api, context, sucursal, pagina)
        elif dato.startswith(("c:", "cl:", "cs:")):
            tipo, item_id = dato.split(":", 1)
            if int(item_id) not in context.user_data.get("items", {}):
                mensaje, filas = "No encuentro ese pendiente. Abr\u00ed Ver pendientes y prob\u00e1 de nuevo.", [[("Ver pendientes", "lista")]]
            elif tipo == "c":
                mensaje, filas = "Qu\u00e9 quer\u00e9s corregir?", [[
                    ("La lista", f"cl:{item_id}"), ("La sucursal", f"cs:{item_id}")
                ]]
            else:
                mensaje, filas = elegir_correccion(int(item_id), "lista" if tipo == "cl" else "sucursal")
        elif dato.startswith(("l:", "s:")):
            tipo, item_id, valor = dato.split(":", 2)
            item = context.user_data.get("items", {}).get(int(item_id))
            if not item:
                mensaje, filas = "No encuentro ese pendiente. Abr\u00ed Ver pendientes y prob\u00e1 de nuevo.", [[("Ver pendientes", "lista")]]
            else:
                lista_nueva = valor if tipo == "l" else item["lista"]
                sucursal_nueva = valor if tipo == "s" else item["sucursal"]
                resultado = await api.corregir(item, lista_nueva, sucursal_nueva, quien)
                context.user_data["items"].pop(int(item_id), None)
                nuevo = resultado["item"]
                context.user_data["items"][nuevo["id"]] = nuevo
                mensaje, filas = confirmado(resultado)
        else:
            return
    except ApiError:
        await query.message.reply_text(ERROR_API)
        return

    try:
        await query.edit_message_text(mensaje, reply_markup=teclado(filas))
    except BadRequest as exc:
        if "message is not modified" not in str(exc).lower():
            raise


async def iniciar_api(application):
    cliente = httpx.AsyncClient(
        base_url=application.bot_data["url"],
        headers={"X-Alexa-Token": application.bot_data["alexa_token"]},
        timeout=8,
    )
    application.bot_data["api"] = PendientesAPI(cliente)


async def cerrar_api(application):
    await application.bot_data["api"].cliente.aclose()


def main():
    load_dotenv()
    token = os.getenv("TELEGRAM_TOKEN", "")
    alexa_token = os.getenv("ALEXA_TOKEN", "")
    ids = os.getenv("CHATS_PERMITIDOS", "")
    if not token or not alexa_token or not ids.strip():
        raise RuntimeError("Faltan TELEGRAM_TOKEN, ALEXA_TOKEN o CHATS_PERMITIDOS")

    logging.basicConfig(level=logging.INFO)
    logging.getLogger("httpx").setLevel(logging.WARNING)  # sus lineas INFO llevan el token del bot en la URL
    application = ApplicationBuilder().token(token).post_init(iniciar_api).post_shutdown(cerrar_api).build()
    application.bot_data.update({
        "permitidos": {int(valor.strip()) for valor in ids.split(",") if valor.strip()},
        "url": (os.getenv("BV_APPWEB") or "https://erp.buenavidaonline.com").rstrip("/"),
        "alexa_token": alexa_token,
    })
    application.add_handler(CommandHandler(["start", "ayuda"], ayuda))
    application.add_handler(CommandHandler("lista", lista))
    application.add_handler(CallbackQueryHandler(botones))
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, texto_libre))
    application.run_polling()


if __name__ == "__main__":
    main()
