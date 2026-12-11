import asyncio
import json
from types import SimpleNamespace
from unittest.mock import AsyncMock

import httpx
import pytest
from telegram.error import BadRequest

import bot
from logic import PendientesAPI
from vista import ERROR_API, PRIVADO


def escenario(responder, user_id=42, chat_type="private"):
    cliente = httpx.AsyncClient(
        base_url="https://ejemplo.test",
        headers={"X-Alexa-Token": "prueba"},
        timeout=8,
        transport=httpx.MockTransport(responder),
    )
    context = SimpleNamespace(
        application=SimpleNamespace(bot_data={"api": PendientesAPI(cliente), "permitidos": {42}}),
        user_data={},
    )
    mensaje = SimpleNamespace(text="falta avena", reply_text=AsyncMock())
    query = SimpleNamespace(data="", answer=AsyncMock(), edit_message_text=AsyncMock(),
                            message=SimpleNamespace(reply_text=AsyncMock()))
    update = SimpleNamespace(effective_chat=SimpleNamespace(type=chat_type),
                             effective_user=SimpleNamespace(id=user_id, full_name="Francisco"),
                             message=mensaje, callback_query=None)
    return cliente, context, update, query


def test_solo_privado_y_usuario_permitido(caplog):
    cliente, context, update, query = escenario(lambda request: None, user_id=99)

    async def correr():
        await bot.texto_libre(update, context)
        update.effective_chat.type = "group"
        await bot.texto_libre(update, context)
        await cliente.aclose()

    asyncio.run(correr())
    update.message.reply_text.assert_awaited_once_with(PRIVADO)
    assert "99" in caplog.text


def test_handlers_anotar_corregir_ver_y_hecho():
    llamadas = []
    items = {}

    def responder(request):
        ruta = request.url.path
        if ruta == "/api/pendientes" and request.method == "POST":
            cuerpo = json.loads(request.content)
            llamadas.append(cuerpo)
            if not cuerpo.get("lista") and items:
                return httpx.Response(201, json={"item": items[7], "nuevo": False})
            item_id = 7 if not items else 8
            item = {"id": item_id, "texto": "avena", "lista": cuerpo.get("lista", "faltantes"),
                    "sucursal": cuerpo.get("sucursal", "san-jorge"), "estado": "abierto"}
            items[item_id] = item
            return httpx.Response(201, json={"item": item, "nuevo": True})
        if ruta.endswith("/hecho"):
            item_id = int(ruta.split("/")[-2])
            assert json.loads(request.content) == {"quien": "Francisco"}
            items[item_id]["estado"] = "hecho"
            return httpx.Response(200, json={"item": items[item_id]})
        if request.method == "GET":
            sucursal = request.url.params.get("sucursal")
            abiertos = [i for i in items.values() if i["estado"] == "abierto" and (not sucursal or i["sucursal"] == sucursal)]
            return httpx.Response(200, json={"items": abiertos, "total": len(abiertos)})
        raise AssertionError(ruta)

    cliente, context, update, query = escenario(responder)

    async def pulsar(dato):
        update.callback_query = query
        query.data = dato
        await bot.botones(update, context)

    async def correr():
        await bot.texto_libre(update, context)
        await bot.texto_libre(update, context)
        await pulsar("cs:7")
        await pulsar("s:7:el-trebol")
        await pulsar("ver:ambas")
        await pulsar("h:8:ambas")
        await cliente.aclose()

    asyncio.run(correr())
    assert update.message.reply_text.await_args_list[0].args[0] == "Anotado en Faltantes - San Jorge: avena"
    assert update.message.reply_text.await_args_list[1].args[0] == "Eso ya estaba anotado."
    assert llamadas[0] == {"texto": "falta avena", "origen": "telegram"}
    assert llamadas[2] == {"texto": "avena", "origen": "telegram", "lista": "faltantes", "sucursal": "el-trebol"}
    assert "El Tr\u00e9bol" in query.edit_message_text.await_args_list[-2].args[0]
    assert "No hay pendientes" in query.edit_message_text.await_args_list[-1].args[0]
    assert query.answer.await_count == 4


def test_handler_error_de_api_no_expone_detalle():
    def responder(request):
        return httpx.Response(503, text="servidor interno caido")

    cliente, context, update, _ = escenario(responder)

    async def correr():
        await bot.texto_libre(update, context)
        await cliente.aclose()

    asyncio.run(correr())
    update.message.reply_text.assert_awaited_once_with(ERROR_API)


def test_boton_ver_mas_pide_los_siguientes_sin_superar_40_por_pagina():
    limites = []
    items = [{"id": n, "texto": f"producto {n}", "lista": "faltantes",
              "sucursal": "san-jorge", "estado": "abierto"} for n in range(90)]

    def responder(request):
        limite = int(request.url.params["limite"])
        limites.append(limite)
        return httpx.Response(200, json={"items": items[:limite], "total": 90})

    cliente, context, update, query = escenario(responder)

    async def correr():
        update.callback_query = query
        for dato in ("ver:ambas", "ver:ambas:1", "ver:ambas:2"):
            query.data = dato
            await bot.botones(update, context)
        await cliente.aclose()

    asyncio.run(correr())
    assert limites == [40, 80, 120]
    vistas = [llamada.args[0] for llamada in query.edit_message_text.await_args_list]
    assert "producto 0" in vistas[0] and "producto 40" not in vistas[0]
    assert "producto 40" in vistas[1] and "producto 80" not in vistas[1]
    assert "producto 80" in vistas[2]
    for llamada in query.edit_message_text.await_args_list:
        botones = llamada.kwargs["reply_markup"].inline_keyboard
        assert sum(map(len, botones)) <= 82


def test_telegram_ignora_solo_mensaje_sin_cambios():
    cliente, context, update, query = escenario(lambda request: None)
    update.callback_query = query
    query.data = "lista"

    async def correr():
        query.edit_message_text.side_effect = BadRequest("Message is not modified")
        await bot.botones(update, context)
        query.edit_message_text.side_effect = BadRequest("Message to edit not found")
        with pytest.raises(BadRequest, match="not found"):
            await bot.botones(update, context)
        await cliente.aclose()

    asyncio.run(correr())
    assert query.answer.await_count == 2
    query.message.reply_text.assert_not_awaited()


def test_me_lleve_algo_anota_en_retiros_con_sucursal():
    llamadas = []

    def responder(request):
        cuerpo = json.loads(request.content)
        llamadas.append(cuerpo)
        item = {"id": 9, "texto": cuerpo["texto"], "lista": cuerpo.get("lista", "tareas"),
                "sucursal": cuerpo.get("sucursal", "san-jorge"), "estado": "abierto"}
        return httpx.Response(201, json={"item": item, "nuevo": True})

    cliente, context, update, query = escenario(responder)
    update.message.text = "2 yogures griegos"

    async def correr():
        update.callback_query = query
        query.data = "rt"
        await bot.botones(update, context)
        query.data = "rs:el-trebol"
        await bot.botones(update, context)
        update.callback_query = None
        await bot.texto_libre(update, context)
        await bot.texto_libre(update, context)  # el segundo mensaje ya es un pendiente comun
        await cliente.aclose()

    asyncio.run(correr())
    assert "sucursal" in query.edit_message_text.await_args_list[0].args[0]
    assert "Escrib" in query.edit_message_text.await_args_list[1].args[0]
    assert llamadas[0] == {"texto": "2 yogures griegos", "origen": "telegram (Francisco)",
                           "lista": "retiros", "sucursal": "el-trebol"}
    assert "El Tr\u00e9bol" in update.message.reply_text.await_args_list[0].args[0]
    assert "lista" not in llamadas[1]


def test_escribir_me_lleve_sin_boton_pide_sucursal_y_guarda():
    llamadas = []

    def responder(request):
        cuerpo = json.loads(request.content)
        llamadas.append(cuerpo)
        item = {"id": 9, "texto": cuerpo["texto"], "lista": cuerpo.get("lista", "tareas"),
                "sucursal": cuerpo.get("sucursal", "san-jorge"), "estado": "abierto"}
        return httpx.Response(201, json={"item": item, "nuevo": True})

    cliente, context, update, query = escenario(responder)

    async def correr():
        update.message.text = "Hola"
        await bot.texto_libre(update, context)
        update.message.text = "me lleve 2 yogures"
        await bot.texto_libre(update, context)
        update.callback_query = query
        query.data = "rs:san-jorge"
        await bot.botones(update, context)
        update.callback_query = None
        update.message.text = "Me lleve mercaderia"
        await bot.texto_libre(update, context)
        update.callback_query = query
        query.data = "rs:el-trebol"
        await bot.botones(update, context)
        update.callback_query = None
        update.message.text = "1 pan integral"
        await bot.texto_libre(update, context)
        await cliente.aclose()

    asyncio.run(correr())
    respuestas = [c.args[0] for c in update.message.reply_text.await_args_list]
    assert "Me llev" in str(update.message.reply_text.await_args_list[0].kwargs["reply_markup"])  # hola -> botones
    assert "sucursal" in respuestas[1] and "sucursal" in respuestas[2]
    assert llamadas[0] == {"texto": "2 yogures", "origen": "telegram (Francisco)", "lista": "retiros", "sucursal": "san-jorge"}
    assert "Anotado lo que te llevaste de San Jorge" in query.edit_message_text.await_args_list[0].args[0]
    assert "Escrib" in query.edit_message_text.await_args_list[1].args[0]
    assert llamadas[1]["texto"] == "1 pan integral" and llamadas[1]["sucursal"] == "el-trebol"
    assert len(llamadas) == 2  # ni "Hola" ni "Me lleve mercaderia" quedaron como tarea
