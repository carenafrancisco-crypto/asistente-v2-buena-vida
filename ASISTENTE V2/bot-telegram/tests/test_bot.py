import asyncio
import json
import pickle
import tempfile
from collections import defaultdict
from types import SimpleNamespace
from unittest.mock import AsyncMock

import httpx
import pytest
from telegram.error import BadRequest

import bot
import equipo as eq
import ia
from logic import PendientesAPI
from vista import BORRADO, CORREGIR, ERROR_API, ESPERANDO, FOTOS, PREGUNTA, PRIVADO, SOLO_JEFES, YA_AVISE


def R(tipo, producto, cantidad=None, sucursal=None, fecha=""):
    return {"tipo": tipo, "producto": producto, "cantidad": cantidad, "sucursal": sucursal, "fecha": fecha}


def A(accion, renglones=(), cambio=None, tipo=None):
    return {"accion": accion, "renglones": [dict(r) for r in renglones], "cambio": cambio, "tipo": tipo}


CATALOGO = [{"sku": "1", "nombre": "POROTO ADUKI X100G", "puntos": 1.6}, {"sku": "2", "nombre": "WAKAS", "puntos": 0.6}]
DUDOSOS = [{"sku": "824", "nombre": "LADDUBAR BARRA BROWNIE", "puntos": 0.74},
           {"sku": "7", "nombre": "ALDMOND BROWNIE", "puntos": 0.79}]


class AppFalsa:
    """Imita /api/pendientes y /api/productos/buscar de la app web."""

    def __init__(self):
        self.items, self.pedidos, self.caida = {}, [], False

    def __call__(self, request):
        if self.caida:
            return httpx.Response(503)
        ruta, metodo = request.url.path, request.method
        cuerpo = json.loads(request.content) if request.content else {}
        self.pedidos.append((metodo, ruta, cuerpo))
        if ruta == "/api/productos/buscar":
            q = request.url.params["q"]
            return httpx.Response(200, json={"items": CATALOGO if "duki" in q else DUDOSOS if "brownie" in q else []})
        if ruta == "/api/pendientes" and metodo == "POST":
            item_id = len(self.items) + 1
            item = {"id": item_id, "texto": cuerpo["texto"], "lista": cuerpo.get("lista", "faltantes"),
                    "sucursal": cuerpo.get("sucursal", "san-jorge"), "fecha": cuerpo.get("fecha", ""),
                    "quien": cuerpo.get("quien", ""), "estado": "abierto", "creado": "2026-12-11 10:00:00"}
            self.items[item_id] = item
            return httpx.Response(201, json={"item": item, "nuevo": True})
        if ruta.endswith("/editar"):
            item = self.items[int(ruta.split("/")[-2])]
            item.update(cuerpo)
            return httpx.Response(200, json={"item": item})
        if ruta.endswith("/deshacer"):
            item = self.items[int(ruta.split("/")[-2])]
            item["estado"] = "anulado"
            return httpx.Response(200, json={"item": item})
        if ruta.endswith("/hecho"):
            item = self.items[int(ruta.split("/")[-2])]
            item["estado"] = "hecho"
            return httpx.Response(200, json={"item": item})
        if metodo == "GET":
            lista = request.url.params.get("lista")
            abiertos = [i for i in self.items.values() if i["estado"] == "abierto"
                        and (i["lista"] == lista if lista else i["lista"] not in ("retiros", "vencidos"))]
            return httpx.Response(200, json={"items": abiertos, "total": len(abiertos)})
        raise AssertionError(ruta)

    def anotados(self):
        return [(i["lista"], i["sucursal"], i["texto"]) for i in self.items.values() if i["estado"] == "abierto"]


def escenario(responder, respuestas=None, user_id=42, chat_type="private"):
    """respuestas: texto -> lo que devuelve la IA (o una excepcion)."""
    cliente = httpx.AsyncClient(base_url="https://ejemplo.test", headers={"X-Alexa-Token": "prueba"}, timeout=8,
                                transport=httpx.MockTransport(responder))
    vistos = []

    async def entender(texto, hoy, lote):
        vistos.append((texto, json.loads(json.dumps(lote))))
        r = (respuestas or {}).get(texto, ia.IAError("sin respuesta"))
        if isinstance(r, Exception):
            raise r
        return json.loads(json.dumps(r))

    async def transcribir(audio, nombre):
        return "se vencieron 2 budines"

    usuarios = defaultdict(dict)
    application = SimpleNamespace(bot_data={"api": PendientesAPI(cliente), "equipo": eq.nuevo({42}, 777), "cola": [],
                                            "entender": entender, "transcribir": transcribir,
                                            "datos": tempfile.mkdtemp()},
                                  user_data=usuarios, mark_data_for_update_persistence=lambda **k: None)
    context = SimpleNamespace(application=application, user_data=usuarios[user_id],
                              bot=SimpleNamespace(send_message=AsyncMock()),
                              job_queue=SimpleNamespace(run_once=lambda *a, **k: None))
    mensaje = SimpleNamespace(text="", reply_text=AsyncMock(), voice=None, audio=None)
    query = SimpleNamespace(data="", answer=AsyncMock(), edit_message_text=AsyncMock(),
                            message=SimpleNamespace(reply_text=AsyncMock()))
    update = SimpleNamespace(effective_chat=SimpleNamespace(type=chat_type, id=500),
                             effective_user=SimpleNamespace(id=user_id, full_name="Fran"),
                             message=mensaje, callback_query=None)
    return SimpleNamespace(cliente=cliente, context=context, update=update, query=query, vistos=vistos)


async def escribir(e, texto):
    e.update.callback_query = None
    e.update.message.text = texto
    await bot.texto_libre(e.update, e.context)
    llamada = e.update.message.reply_text.await_args
    return llamada.args[0], botones_de(llamada.kwargs.get("reply_markup"))


async def tocar(e, dato):
    e.update.callback_query = e.query
    e.query.data = dato
    await bot.botones(e.update, e.context)
    llamada = e.query.edit_message_text.await_args
    return llamada.args[0], botones_de(llamada.kwargs.get("reply_markup"))


def botones_de(teclado):
    return [b.callback_data for fila in teclado.inline_keyboard for b in fila] if teclado else []


def correr(e, pasos):
    async def todo():
        try:
            return await pasos()
        finally:
            await e.cliente.aclose()
    return asyncio.run(todo())


MEZCLA = "me lleve 2 yogures y una tarta, ah y en el trebol falta poroto a duki"
IA_MEZCLA = A("anotar", [R("retiro", "yogures", "2"), R("retiro", "tarta", "1"),
                         R("faltante", "poroto a duki", sucursal="el-trebol")])


def test_grupos_no_contesta():
    e = escenario(lambda request: None, chat_type="group")
    correr(e, lambda: bot.texto_libre(e.update, e.context))
    e.update.message.reply_text.assert_not_awaited()


def test_alguien_nuevo_pide_entrar_y_francisco_lo_deja_como_empleado():
    app = AppFalsa()
    e = escenario(app, {"me lleve 2 alfajores": A("anotar", [R("retiro", "alfajores", "2")])}, user_id=99)
    e.update.effective_user.full_name = "Juan"

    async def pasos():
        await escribir(e, "hola")
        e.update.message.reply_text.assert_awaited_with(ESPERANDO)
        avisos = e.context.bot.send_message.await_args_list
        assert sorted(a.args[0] for a in avisos) == [42, 777]  # a Francisco y a Tati
        assert all("Juan quiere usar el bot" in a.args[1] for a in avisos)
        assert "eq:99:empleado:el-trebol" in botones_de(avisos[0].kwargs["reply_markup"])
        await escribir(e, "hola?")  # no lo vuelve a avisar
        e.update.message.reply_text.assert_awaited_with(YA_AVISE)
        assert e.context.bot.send_message.await_count == 2
        # Francisco (42) toca "Empleado El Trebol"
        e.update.effective_user.id = 42
        texto, _ = await tocar(e, "eq:99:empleado:el-trebol")
        assert texto == "Listo, Juan entr\u00f3 como Empleado El Tr\u00e9bol."
        bienvenida = e.context.bot.send_message.await_args
        assert bienvenida.args[0] == 99 and "El Tr\u00e9bol" in bienvenida.args[1]
        # Juan anota sin que le pregunten la sucursal
        e.update.effective_user.id = 99
        e.context.user_data = e.context.application.user_data[99]
        texto, _ = await escribir(e, "me lleve 2 alfajores")
        assert "Llevado por due\u00f1os (El Tr\u00e9bol): 2 Alfajores" in texto
        texto, botones = await tocar(e, "eq:99:socia:")  # solo Francisco y Tati deciden
        assert texto == SOLO_JEFES
        texto, _ = await tocar(e, "cg:1")  # los empleados no cargan en Dux
        assert texto == SOLO_JEFES

    correr(e, pasos)
    assert app.items[1]["estado"] == "abierto"
    guardado = eq.leer(e.context.application.bot_data["datos"], set(), None)
    assert guardado["miembros"]["99"] == {"nombre": "Juan", "rol": "empleado", "sucursal": "el-trebol"}


def test_rechazado_no_vuelve_a_molestar():
    e = escenario(AppFalsa(), user_id=99)

    async def pasos():
        await escribir(e, "hola")
        e.update.effective_user.id = 42
        texto, _ = await tocar(e, "eq:99:no:")  # "No"
        assert "no entra" in texto
        texto, _ = await tocar(e, "eq:99:no:")
        assert texto == "Eso ya estaba resuelto."
        e.update.effective_user.id = 99
        await escribir(e, "hola de nuevo")
        e.update.message.reply_text.assert_awaited_with(PRIVADO)

    e.context.application.bot_data["equipo"]["pedidos"]["99"] = {"nombre": "X"}
    correr(e, pasos)


def test_equipo_lista_y_sacar():
    e = escenario(AppFalsa())
    miembros = e.context.application.bot_data["equipo"]["miembros"]
    miembros["99"] = {"nombre": "Juan", "rol": "empleado", "sucursal": "san-jorge"}
    miembros["98"] = {"nombre": "Socia", "rol": "socia", "sucursal": ""}

    async def pasos():
        await bot.ver_equipo(e.update, e.context)
        llamada = e.update.message.reply_text.await_args
        assert "Juan: Empleado San Jorge" in llamada.args[0] and "Socia: Socia" in llamada.args[0]
        assert botones_de(llamada.kwargs["reply_markup"]) == ["eqx:99", "eqx:98"]  # a Tati y a Francisco no se los saca
        texto, botones = await tocar(e, "eqx:99")
        assert "Juan" not in texto and botones == ["eqx:98"]
        texto, _ = await tocar(e, "eqx:777")
        assert "777" in miembros

    correr(e, pasos)


def test_tati_tiene_acceso_total():
    e = escenario(AppFalsa(), user_id=777)
    e.context.application.bot_data["equipo"]["pedidos"]["99"] = {"nombre": "Juan"}

    async def pasos():
        texto, _ = await tocar(e, "eq:99:socia:")
        assert texto == "Listo, Juan entr\u00f3 como Socia."
        await bot.ver_equipo(e.update, e.context)
        assert "Juan: Socia" in e.update.message.reply_text.await_args.args[0]
        texto, _ = await tocar(e, "eqx:99")
        assert "Juan" not in texto

    correr(e, pasos)


def test_socia_ve_todo_pero_no_carga():
    e = escenario(AppFalsa(), user_id=98)
    e.context.application.bot_data["equipo"]["miembros"]["98"] = {"nombre": "Socia", "rol": "socia", "sucursal": ""}

    async def pasos():
        texto, botones = await tocar(e, "lista")
        assert botones[:2] == ["ver:san-jorge", "ver:el-trebol"]
        texto, _ = await tocar(e, "cg:1")
        assert texto == SOLO_JEFES

    correr(e, pasos)


def test_producto_dudoso_va_marcado_para_revisar():
    app = AppFalsa()
    e = escenario(app, {MEZCLA: IA_MEZCLA})
    e.context.user_data["sucursal"] = "san-jorge"
    correr(e, lambda: escribir(e, MEZCLA))
    revisar = [p[2].get("revisar", False) for p in app.pedidos if p[1] == "/api/pendientes"]
    assert revisar == [True, True, False]  # yogures y tarta sin producto exacto; el faltante no hace falta


def test_varias_cosas_primera_vez_pregunta_sucursal_y_despues_la_recuerda():
    app = AppFalsa()
    e = escenario(app, {MEZCLA: IA_MEZCLA, "se vencio 1 budin": A("anotar", [R("vencido", "budin", "1", fecha="2026-12-10")])})

    async def pasos():
        texto, botones = await escribir(e, MEZCLA)
        assert "sucursal" in texto and botones == ["su:san-jorge", "su:el-trebol"]
        assert app.items == {}
        texto, botones = await tocar(e, "su:san-jorge")
        assert botones == ["d:1", "k:1", "z:1"]
        assert "Llevado por due\u00f1os (San Jorge): 2 Yogures" in texto and "Falta (El Trébol): POROTO ADUKI X100G" in texto
        texto, _ = await escribir(e, "se vencio 1 budin")  # ya sabe la sucursal: no pregunta
        assert "Venci\u00f3 (San Jorge): 1 Budin (del 10/12)" in texto
        return texto

    correr(e, pasos)
    assert app.anotados() == [("retiros", "san-jorge", "2 Yogures"), ("retiros", "san-jorge", "1 Tarta"),
                              ("faltantes", "el-trebol", "POROTO ADUKI X100G"), ("vencidos", "san-jorge", "1 Budin")]
    assert app.items[4]["fecha"] == "2026-12-10" and app.items[1]["quien"] == "Fran"


def test_corregir_borrar_y_cambiar_sucursal_en_el_lugar():
    app = AppFalsa()
    e = escenario(app, {MEZCLA: IA_MEZCLA,
                        "no, eran 3": A("corregir", cambio={"renglon": 1, "cantidad": "3", "producto": None,
                                                           "sucursal": None, "tipo": None}),
                        "borra la tarta": A("borrar", cambio={"renglon": 2})})
    e.context.user_data["sucursal"] = "san-jorge"

    async def pasos():
        await escribir(e, MEZCLA)
        texto, _ = await escribir(e, "no, eran 3")
        assert "3 Yogures" in texto and e.vistos[-1][1][0]["texto"] == "2 Yogures"  # la IA vio lo ultimo
        texto, _ = await escribir(e, "borra la tarta")
        assert "Tarta" not in texto
        texto, _ = await tocar(e, "z:1")
        texto, _ = await tocar(e, "zs:1:el-trebol")
        assert "Llevado por due\u00f1os (El Trébol): 3 Yogures" in texto
        texto, _ = await tocar(e, "k:1")
        assert texto == CORREGIR
        texto, _ = await tocar(e, "d:1")
        assert texto == BORRADO

    correr(e, pasos)
    assert [i["estado"] for i in app.items.values()] == ["anulado"] * 3
    assert len(app.items) == 3  # corregir no crea renglones nuevos
    assert e.context.user_data["sucursal"] == "el-trebol"


def test_si_la_ia_falla_usa_reglas_y_si_no_pregunta_que_es():
    app = AppFalsa()
    e = escenario(app)
    e.context.user_data["sucursal"] = "el-trebol"

    async def pasos():
        texto, _ = await escribir(e, "me lleve 2 budines")
        assert "Llevado por due\u00f1os (El Trébol): 2 Budines" in texto
        texto, botones = await escribir(e, "asdf qwer")
        assert "Qué es esto" in texto and botones == ["q:retiro", "q:vencido", "q:faltante", "q:otro"]
        texto, _ = await tocar(e, "q:vencido")
        assert "Venci\u00f3 (El Trébol): 1 Asdf qwer" in texto

    correr(e, pasos)


def test_incompleto_pregunta_que_y_junta_la_respuesta():
    app = AppFalsa()
    e = escenario(app, {"me lleve algo": A("incompleto", tipo="retiro"),
                        "me lleve 2 alfajores": A("anotar", [R("retiro", "alfajores", "2")])})
    e.context.user_data["sucursal"] = "san-jorge"

    async def pasos():
        texto, _ = await escribir(e, "me lleve algo")
        assert texto == PREGUNTA["retiro"] and app.items == {}
        texto, _ = await escribir(e, "2 alfajores")
        assert "2 Alfajores" in texto
        texto, _ = await tocar(e, "m:vencido")
        assert texto == PREGUNTA["vencido"]

    correr(e, pasos)


def test_app_caida_guarda_en_la_cola():
    app = AppFalsa()
    app.caida = True
    e = escenario(app, {MEZCLA: IA_MEZCLA})
    e.context.user_data["sucursal"] = "san-jorge"

    async def pasos():
        return await escribir(e, MEZCLA)

    texto, _ = correr(e, pasos)
    assert "Lo guardé" in texto
    cola = e.context.application.bot_data["cola"]
    assert len(cola) == 1 and len(cola[0]["renglones"]) == 3 and cola[0]["chat"] == 500


def test_cola_queda_en_disco_y_sube_cuando_vuelve_la_app():
    app = AppFalsa()
    app.caida = True
    e = escenario(app, {MEZCLA: IA_MEZCLA})
    e.context.user_data["sucursal"] = "san-jorge"

    async def pasos():
        await escribir(e, MEZCLA)
        await bot.subir_cola(e.context)  # sigue caida: no pasa nada
        assert e.context.bot.send_message.await_count == 0
        app.caida = False
        await bot.subir_cola(e.context)

    correr(e, pasos)
    datos = e.context.application.bot_data
    assert bot.leer_cola(datos["datos"]) == [] and datos["cola"] == []
    assert len(app.anotados()) == 3
    llamada = e.context.bot.send_message.await_args
    assert llamada.args[0] == 500 and "Ya volvió la app" in llamada.args[1] and "2 Yogures" in llamada.args[1]
    assert botones_de(llamada.kwargs["reply_markup"]) == ["d:1", "k:1", "z:1"]  # Deshacer anda igual


def test_cola_sobrevive_reinicio():
    app = AppFalsa()
    app.caida = True
    e = escenario(app, {MEZCLA: IA_MEZCLA})
    e.context.user_data["sucursal"] = "san-jorge"
    correr(e, lambda: escribir(e, MEZCLA))
    assert len(bot.leer_cola(e.context.application.bot_data["datos"])[0]["renglones"]) == 3


def test_memoria_de_cada_persona_se_puede_guardar_en_disco():
    app = AppFalsa()
    e = escenario(app, {MEZCLA: IA_MEZCLA, "asdf": ia.IAError("x")})

    async def pasos():
        await escribir(e, MEZCLA)  # queda esperando la sucursal
        copia = pickle.loads(pickle.dumps(e.context.user_data))
        assert copia["espera"]["tipo"] == "sucursal"
        await tocar(e, "su:el-trebol")
        await escribir(e, "asdf")
        pickle.dumps(e.context.user_data)

    correr(e, pasos)


def test_aviso_del_lunes_y_boton_cargado():
    app = AppFalsa()
    e = escenario(app)
    e.context.user_data["sucursal"] = "san-jorge"

    async def pasos():
        await bot.aviso_lunes(e.context)  # nada para cargar: no manda nada
        assert e.context.bot.send_message.await_count == 0
        await escribir(e, "me lleve 2 budines")
        await escribir(e, "se vencieron 3 yogures")
        await escribir(e, "falta avena")
        await bot.aviso_lunes(e.context)
        avisos = e.context.bot.send_message.await_args_list
        assert sorted(a.args[0] for a in avisos) == [42, 777]  # a Tati y a Francisco
        llamada = avisos[-1]
        assert "1 cosa que se llevaron y 1 vencida" in llamada.args[1]
        assert botones_de(llamada.kwargs["reply_markup"]) == ["cg:1", "cg:2"]
        texto, botones = await tocar(e, "cg:1")
        assert botones == ["cg:2"] and "0 cosas que se llevaron y 1 vencida" in texto
        texto, botones = await tocar(e, "cg:2")
        assert botones == [] and "No queda nada" in texto

    correr(e, pasos)
    assert [i["estado"] for i in app.items.values()][:2] == ["hecho", "hecho"]


def test_audio_muestra_lo_que_escucho():
    app = AppFalsa()
    e = escenario(app, {"se vencieron 2 budines": A("anotar", [R("vencido", "budines", "2")])})
    e.context.user_data["sucursal"] = "san-jorge"
    e.update.message.voice = SimpleNamespace(get_file=AsyncMock(return_value=SimpleNamespace(
        download_as_bytearray=AsyncMock(return_value=bytearray(b"ogg")))))

    async def pasos():
        await bot.audio(e.update, e.context)
        return e.update.message.reply_text.await_args.args[0]

    texto = correr(e, pasos)
    assert texto.startswith('Escuché: "se vencieron 2 budines"') and "Venci\u00f3 (San Jorge): 2 Budines" in texto


def test_foto_dice_que_por_ahora_texto_y_audios():
    e = escenario(AppFalsa())
    correr(e, lambda: bot.otra_cosa(e.update, e.context))
    e.update.message.reply_text.assert_awaited_once_with(FOTOS)


def test_saludo_muestra_menu():
    e = escenario(AppFalsa(), {"hola": A("saludo")})

    async def pasos():
        return await escribir(e, "hola")

    _, botones = correr(e, pasos)
    assert botones == ["m:retiro", "m:vencido", "m:faltante", "lista"]


def test_error_de_api_no_expone_detalle():
    e = escenario(lambda request: httpx.Response(503, text="servidor interno caido"))

    async def pasos():
        e.update.message.text = "hay que pagar la luz"  # sin IA: va a la app como Alexa, y la app no responde
        await bot.texto_libre(e.update, e.context)

    correr(e, pasos)
    e.update.message.reply_text.assert_awaited_once_with(ERROR_API, reply_markup=None)


def test_boton_ver_mas_pide_los_siguientes_sin_superar_40_por_pagina():
    limites = []
    items = [{"id": n, "texto": f"producto {n}", "lista": "faltantes",
              "sucursal": "san-jorge", "estado": "abierto"} for n in range(90)]

    def responder(request):
        limite = int(request.url.params["limite"])
        limites.append(limite)
        return httpx.Response(200, json={"items": items[:limite], "total": 90})

    e = escenario(responder)

    async def pasos():
        return [await tocar(e, dato) for dato in ("ver:ambas", "ver:ambas:1", "ver:ambas:2")]

    vistas = correr(e, pasos)
    assert limites == [40, 80, 120]
    assert "producto 0" in vistas[0][0] and "producto 40" not in vistas[0][0]
    assert "producto 40" in vistas[1][0] and "producto 80" not in vistas[1][0]
    assert "producto 80" in vistas[2][0]
    assert all(len(botones) <= 82 for _, botones in vistas)


def test_telegram_ignora_solo_mensaje_sin_cambios():
    e = escenario(lambda request: None)
    e.update.callback_query = e.query
    e.query.data = "lista"

    async def pasos():
        e.query.edit_message_text.side_effect = BadRequest("Message is not modified")
        await bot.botones(e.update, e.context)
        e.query.edit_message_text.side_effect = BadRequest("Message to edit not found")
        with pytest.raises(BadRequest, match="not found"):
            await bot.botones(e.update, e.context)

    correr(e, pasos)
    assert e.query.answer.await_count == 2
    e.query.message.reply_text.assert_not_awaited()


def test_callback_data_entra_en_64_bytes():
    app = AppFalsa()
    e = escenario(app, {MEZCLA: IA_MEZCLA})
    e.context.user_data.update(sucursal="san-jorge", n=10 ** 9)

    async def pasos():
        _, botones = await escribir(e, MEZCLA)
        _, mas = await tocar(e, botones[2])
        return botones + mas

    assert all(len(b.encode()) <= 64 for b in correr(e, pasos))


def test_escribir_la_sucursal_en_vez_de_tocar_el_boton():
    app = AppFalsa()
    e = escenario(app, {MEZCLA: IA_MEZCLA})

    async def pasos():
        await escribir(e, MEZCLA)
        texto, botones = await escribir(e, "no se")  # no es una sucursal: vuelve a preguntar, no pierde nada
        assert "sucursal" in texto and botones == ["su:san-jorge", "su:el-trebol"] and app.items == {}
        texto, _ = await escribir(e, "San Jorge")
        assert "Llevado por due\u00f1os (San Jorge): 2 Yogures" in texto

    correr(e, pasos)
    assert len(app.anotados()) == 3 and e.context.user_data["sucursal"] == "san-jorge"


def test_contestar_que_es_escribiendo():
    app = AppFalsa()
    e = escenario(app)
    e.context.user_data["sucursal"] = "el-trebol"

    async def pasos():
        await escribir(e, "asdf qwer")
        texto, _ = await escribir(e, "se vencio")
        assert "Venci\u00f3 (El Tr\u00e9bol): 1 Asdf qwer" in texto

    correr(e, pasos)


def test_aviso_del_lunes_con_mucho_atrasado_entra_en_telegram():
    from vista import para_cargar
    largo = "x" * 200
    items = [{"id": n, "texto": f"{n} {largo}", "sucursal": "san-jorge", "fecha": "", "creado": "2026-12-01 10:00:00",
              "quien": "Francisco Carena"} for n in range(60)]
    texto, botones = para_cargar(items, items)
    assert len(texto) <= 4096 and len(botones) <= 25
    assert "y 35 m\u00e1s en la app" in texto and "y 60 m\u00e1s en la app" in texto


def C(renglon=1, producto=None, cantidad=None):
    return {"renglon": renglon, "tipo": None, "producto": producto, "cantidad": cantidad, "sucursal": None}


def cuerpos(app, ruta="/api/pendientes"):
    return [p[2] for p in app.pedidos if p[1] == ruta and p[0] == "POST"]


def test_manda_el_producto_que_encontro_y_si_es_dueno():
    app = AppFalsa()
    frases = {"me lleve poroto aduki": A("anotar", [R("retiro", "poroto aduki", "1", "san-jorge")])}
    jefe = escenario(app, frases)  # Francisco (admin)
    correr(jefe, lambda: escribir(jefe, "me lleve poroto aduki"))
    empleado = escenario(app, frases, user_id=99)
    empleado.context.application.bot_data["equipo"]["miembros"]["99"] = {"nombre": "Franco", "rol": "empleado",
                                                                         "sucursal": "san-jorge"}
    correr(empleado, lambda: escribir(empleado, "me lleve poroto aduki"))
    a, b = cuerpos(app)
    assert (a["sku"], a["producto"], a.get("revisar", False)) == ("1", "POROTO ADUKI X100G", False)
    assert "llevo" not in a and b["llevo"] == ""  # dueno: la app pone cual; empleado: nadie


def test_corregir_el_producto_cambia_o_borra_el_codigo():
    app = AppFalsa()
    e = escenario(app, {"me lleve poroto aduki": A("anotar", [R("retiro", "poroto aduki", "1", "san-jorge")]),
                        "no, era mate cocido": A("corregir", cambio=C(producto="mate cocido")),
                        "no, era aduki": A("corregir", cambio=C(producto="aduki"))})

    async def pasos():
        await escribir(e, "me lleve poroto aduki")
        await escribir(e, "no, era mate cocido")
        await escribir(e, "no, era aduki")

    correr(e, pasos)
    otro, vuelve = cuerpos(app, "/api/pendientes/1/editar")
    assert (otro["sku"], otro["producto"], otro["revisar"]) == ("", "", True)
    assert (vuelve["sku"], vuelve["producto"], vuelve["revisar"]) == ("1", "POROTO ADUKI X100G", False)


def test_cola_vieja_sin_codigo_sube_igual():
    app = AppFalsa()
    e = escenario(app)
    e.context.application.bot_data["cola"] = [{"chat": 500, "usuario": 42, "quien": "Fran", "renglones": [
        {"tipo": "retiro", "producto": "yogur", "cantidad": "2", "sucursal": "san-jorge", "fecha": "", "nombre": "yogur",
         "revisar": True, "texto": "2 Yogur", "lista": "retiros"}]}]
    correr(e, lambda: bot.subir_cola(e.context))
    (cuerpo,) = cuerpos(app)
    assert cuerpo["texto"] == "2 Yogur" and "sku" not in cuerpo and "llevo" not in cuerpo


def test_si_la_busqueda_duda_elige_la_ia_y_el_texto_queda_como_lo_dijo():
    app = AppFalsa()
    e = escenario(app, {"me lleve laddu brownie": A("anotar", [R("retiro", "laddu brownie", "2", "san-jorge")]),
                        "se vencio un brownie": A("anotar", [R("vencido", "brownie", None, "san-jorge")]),
                        "falta brownie": A("anotar", [R("faltante", "brownie", None, "san-jorge")])})
    pedidos = []

    async def elegir(dicho, candidatos):
        pedidos.append(dicho)
        if "laddu" in dicho:
            return candidatos[0]
        if dicho == "brownie":
            raise ia.IAError("caida")
        return None

    e.context.application.bot_data["elegir"] = elegir

    async def pasos():
        await escribir(e, "me lleve laddu brownie")
        await escribir(e, "se vencio un brownie")
        await escribir(e, "falta brownie")

    correr(e, pasos)
    laddu, vencido, falta = cuerpos(app)
    assert laddu["texto"] == "2 Laddu brownie"  # lo que dijo: si Tati lo cambia, la app aprende esas palabras
    assert (laddu["sku"], laddu["producto"], laddu.get("revisar", False)) == ("824", "LADDUBAR BARRA BROWNIE", False)
    assert ("sku" not in vencido, vencido["revisar"]) == (True, True)  # la IA fallo: queda para que Tati elija
    assert "sku" not in falta and pedidos == ["2 laddu brownie", "brownie"]  # a un faltante no se le pregunta


def test_el_tamano_del_envase_no_es_la_cantidad():
    app = AppFalsa()
    e = escenario(app, {"me lleve 100 duki": A("anotar", [R("retiro", "duki", "100", "san-jorge")]),
                        "me lleve 3 duki": A("anotar", [R("retiro", "duki", "3", "san-jorge")])})

    async def pasos():
        await escribir(e, "me lleve 100 duki")
        await escribir(e, "me lleve 3 duki")

    correr(e, pasos)
    assert [c["texto"] for c in cuerpos(app)] == ["1 POROTO ADUKI X100G", "3 POROTO ADUKI X100G"]
