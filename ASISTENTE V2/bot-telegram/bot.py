import asyncio
import json
import logging
import os
from datetime import datetime, time, timedelta, timezone
from pathlib import Path

import httpx
from dotenv import load_dotenv
from telegram import InlineKeyboardButton, InlineKeyboardMarkup
from telegram.error import BadRequest
from telegram.ext import (ApplicationBuilder, CallbackQueryHandler, CommandHandler, MessageHandler, PersistenceInput,
                          PicklePersistence, filters)

import equipo as eq
import ia
from logic import TIPO_LISTA, ApiError, PendientesAPI, _limpio, armar_texto, cantidad_real, elegir_producto, reglas
from vista import (BORRADO, CORREGIR, ERROR_API, ESPERANDO, FOTOS, NO_OI, PREGUNTA, PRIVADO, SOLO_JEFES, YA_AVISE,
                   anotado, bienvenida, cambiar_sucursal, lista_equipo, pedido_entrada, rol_texto,
                   confirmado, elegir_correccion, elegir_sucursal, en_cola, inicio, para_cargar, pedir_sucursal,
                   pendientes, que_es)

log = logging.getLogger(__name__)
ARGENTINA = timezone(timedelta(hours=-3))  # sin horario de verano; el servidor corre en UTC
MAX_LOTES = 30
PREFIJO = {"retiro": "me lleve ", "vencido": "se vencio ", "faltante": "falta "}
NO_ENCUENTRO = "No encuentro eso. Escribilo de nuevo y lo anoto."
TATI = 8389927915  # rol "carga" la primera vez que se arma el equipo (CARGA_DUX lo cambia)


def hoy():
    return datetime.now(ARGENTINA).date()


def teclado(filas):
    return InlineKeyboardMarkup([
        [InlineKeyboardButton(etiqueta, callback_data=valor) for etiqueta, valor in fila]
        for fila in filas
    ])


def yo(update, context):
    return eq.miembro(context.application.bot_data["equipo"], update.effective_user.id)


async def acceso(update, context):
    chat = update.effective_chat
    usuario = update.effective_user
    if not chat or not usuario or chat.type != "private":  # grupos: no contesta
        return False
    m = yo(update, context)
    if m:
        if not m["nombre"]:  # los de la configuracion inicial: para que /equipo muestre nombres
            m["nombre"] = usuario.full_name
            eq.guardar(context.application.bot_data["datos"], context.application.bot_data["equipo"])
        return True
    if update.callback_query:
        await update.callback_query.answer()
        return False
    await pedir_entrada(update, context)
    return False


async def pedir_entrada(update, context):
    """Alguien nuevo: le avisa una sola vez a Francisco y Tati con botones para dejarlo entrar."""
    datos = context.application.bot_data
    equipo, uid = datos["equipo"], str(update.effective_user.id)
    if uid in equipo["rechazados"]:
        await update.message.reply_text(PRIVADO)
        return
    if uid in equipo["pedidos"]:
        await update.message.reply_text(YA_AVISE)
        return
    nombre = update.effective_user.full_name
    equipo["pedidos"][uid] = {"nombre": nombre}
    eq.guardar(datos["datos"], equipo)
    log.info("Pide entrar: %s", uid)
    mensaje, filas = pedido_entrada(int(uid), nombre)
    for jefe in eq.ids_con_rol(equipo, *eq.MANDAN):
        await context.bot.send_message(jefe, mensaje, reply_markup=teclado(filas))
    await update.message.reply_text(ESPERANDO)


async def decidir_entrada(update, context, dato):
    datos = context.application.bot_data
    equipo = datos["equipo"]
    _, uid, rol, sucursal = dato.split(":")
    pedido = equipo["pedidos"].pop(uid, None)
    if not pedido:
        return "Eso ya estaba resuelto.", []
    if rol == "no":
        equipo["rechazados"].append(uid)
        eq.guardar(datos["datos"], equipo)
        return f'Listo, {pedido["nombre"]} no entra.', []
    m = {"nombre": pedido["nombre"], "rol": rol, "sucursal": sucursal}
    equipo["miembros"][uid] = m
    eq.guardar(datos["datos"], equipo)
    mensaje, filas = inicio()
    await context.bot.send_message(int(uid), bienvenida(m), reply_markup=teclado(filas))
    return f'Listo, {m["nombre"]} entr\u00f3 como {rol_texto(m)}.', []


# --- lo anotado por cada persona: lotes en user_data (solo dicts y textos, para guardarlos en disco) ---

def guardar_lote(ud, items):
    ud["n"] = ud.get("n", 0) + 1
    clave = str(ud["n"])
    lotes = ud.setdefault("lotes", {})
    lotes[clave] = items
    for vieja in list(lotes)[:-MAX_LOTES]:
        lotes.pop(vieja)
    ud["ultimo"] = clave
    return clave


def item_de_lote(item, renglon):
    """Lo que el bot recuerda de cada renglon anotado (para corregirlo despues)."""
    return {"id": item["id"], "texto": item["texto"], "lista": item["lista"], "sucursal": item["sucursal"],
            "fecha": item.get("fecha", ""), "tipo": renglon["tipo"], "nombre": renglon["nombre"],
            "cantidad": renglon["cantidad"]}


async def resolver_nombre(datos, renglon):
    """(nombre, sku, producto de Dux, revisar). Producto de la planilla si no hay dudas. Si la busqueda duda, la IA
    elige entre los parecidos: el texto queda con lo que dijo la persona (si Tati lo cambia, la app aprende esas
    palabras). Si nadie esta seguro, lo que dijo y revisar=True (Tati elige el producto en la app)."""
    tipo = renglon["tipo"]
    if tipo not in ("retiro", "vencido", "faltante"):
        return renglon["producto"], "", "", False
    candidatos = await datos["api"].buscar(renglon["producto"])
    producto = elegir_producto(candidatos)
    if producto:
        sku = str(producto.get("sku") or "") if tipo != "faltante" else ""
        return producto["nombre"], sku, producto["nombre"], False
    if tipo != "faltante" and candidatos and datos.get("elegir"):
        dicho = " ".join(filter(None, [renglon.get("cantidad"), renglon["producto"]]))
        try:
            producto = await datos["elegir"](dicho, candidatos[:8])
        except ia.IAError as exc:
            log.warning("IA al elegir producto: %s", exc)
            producto = None
        if producto:
            return renglon["producto"], str(producto["sku"]), producto["nombre"], False
    return renglon["producto"], "", "", tipo != "faltante"


async def anotar_renglones(update, context, renglones, escuche=""):
    """Completa sucursal (la del mensaje, si no la ultima de la persona, si no pregunta) y guarda."""
    ud = context.user_data
    api = context.application.bot_data["api"]
    for r in renglones:  # donde esta la persona: lo que dijo de lo que se llevo o se vencio
        if r["sucursal"] and r["tipo"] in ("retiro", "vencido"):
            ud["sucursal"] = r["sucursal"]
    fija = (yo(update, context) or {}).get("sucursal")
    if fija:  # empleados: su sucursal, nunca pregunta
        ud["sucursal"] = fija
    if any(not r["sucursal"] for r in renglones) and not ud.get("sucursal"):
        ud["espera"] = {"tipo": "sucursal", "renglones": renglones, "escuche": escuche}
        return pedir_sucursal(escuche)
    dueno = (yo(update, context) or {}).get("rol") in eq.DUENOS
    datos = context.application.bot_data
    faltan = [r for r in renglones if "nombre" not in r]
    for r, (nombre, sku, dux, revisar) in zip(faltan, await asyncio.gather(*(resolver_nombre(datos, r) for r in faltan))):
        r["nombre"], r["sku"], r["dux"], r["revisar"] = nombre, sku, dux, revisar
        r["cantidad"] = cantidad_real(r["cantidad"], dux)
    for r in renglones:
        r["sucursal"] = r["sucursal"] or ud["sucursal"]
        r["llevo"] = None if dueno else ""  # dueno: la app pone cual por el nombre; empleado: nadie
        r["texto"] = armar_texto(r["tipo"], r["nombre"], r["cantidad"])
        r["lista"] = TIPO_LISTA[r["tipo"]]
    quien = update.effective_user.full_name
    items = []
    try:
        for r in renglones:
            if r.get("id"):  # ya subido en un intento anterior
                items.append(r["item"])
                continue
            resultado = await api.anotar(r["texto"], r["lista"], r["sucursal"], f"telegram ({quien})", quien, r["fecha"],
                                         r.get("revisar", False), r.get("sku", ""), r.get("dux", r["nombre"]), r.get("llevo"))
            r["id"], r["item"] = resultado["item"]["id"], item_de_lote(resultado["item"], r)
            items.append(r["item"])
    except ApiError:
        faltan = [r for r in renglones if not r.get("id")]
        context.application.bot_data["cola"].append({"chat": update.effective_chat.id, "usuario": update.effective_user.id,
                                                     "quien": quien, "renglones": faltan})
        guardar_cola(context.application)
        if items:
            guardar_lote(ud, items)
        return en_cola(faltan, escuche)
    return anotado(guardar_lote(ud, items), items, escuche)


# --- si la app no responde: cola en disco, se reintenta cada minuto ---

def guardar_cola(application):
    ruta = Path(application.bot_data["datos"]) / "cola.json"
    temporal = ruta.with_suffix(".tmp")
    temporal.write_text(json.dumps(application.bot_data["cola"], ensure_ascii=False), encoding="utf-8")
    temporal.replace(ruta)


def leer_cola(datos):
    ruta = Path(datos) / "cola.json"
    return json.loads(ruta.read_text(encoding="utf-8")) if ruta.exists() else []


async def subir_cola(context):
    application = context.application
    api, cola = application.bot_data["api"], application.bot_data["cola"]
    for entrada in list(cola):
        try:
            for r in entrada["renglones"]:
                if not r.get("id"):
                    resultado = await api.anotar(r["texto"], r["lista"], r["sucursal"], f'telegram ({entrada["quien"]})',
                                                 entrada["quien"], r["fecha"], r.get("revisar", False),
                                                 r.get("sku", ""), r.get("dux", r.get("nombre", "")), r.get("llevo"))
                    r["id"], r["item"] = resultado["item"]["id"], item_de_lote(resultado["item"], r)
        except ApiError:
            guardar_cola(application)  # lo que si subio no se repite
            return
        items = [r["item"] for r in entrada["renglones"]]
        clave = guardar_lote(application.user_data[entrada["usuario"]], items)
        application.mark_data_for_update_persistence(user_ids=entrada["usuario"])  # sin esto no llega al disco
        cola.remove(entrada)
        guardar_cola(application)
        mensaje, filas = anotado(clave, items, titulo="Ya volvi\u00f3 la app. Sub\u00ed lo que hab\u00eda guardado:")
        await context.bot.send_message(entrada["chat"], mensaje, reply_markup=teclado(filas))


async def armar_para_cargar(api):
    retiros = (await api.listar(limite=200, lista="retiros"))["items"]
    vencidos = (await api.listar(limite=200, lista="vencidos"))["items"]
    return para_cargar(retiros, vencidos)


async def aviso_lunes(context):
    datos = context.application.bot_data
    try:
        mensaje, filas = await armar_para_cargar(datos["api"])
    except ApiError:
        log.warning("Aviso del lunes: la app no responde, reintento en 30 minutos")
        context.job_queue.run_once(aviso_lunes, 1800)
        return
    if filas:  # si no hay nada para cargar, no molesta
        for jefe in eq.ids_con_rol(datos["equipo"], *eq.MANDAN):  # a Tati y a Francisco
            await context.bot.send_message(jefe, mensaje, reply_markup=teclado(filas))


async def corregir(context, cambio):
    ud = context.user_data
    api = context.application.bot_data["api"]
    clave = ud["ultimo"]
    lote = ud["lotes"][clave]
    item = lote[cambio["renglon"] - 1]
    tipo = cambio["tipo"] or item["tipo"]
    nombre = item["nombre"]
    cambios = {}
    if cambio["producto"]:  # otro producto: el codigo viejo no sirve mas ("" si no se encontro)
        nombre, sku, dux, cambios["revisar"] = await resolver_nombre(
            context.application.bot_data, {"tipo": tipo, "producto": cambio["producto"], "cantidad": cambio["cantidad"]})
        cambios.update(sku=sku, producto=dux if sku else "")
    cantidad = cambio["cantidad"] or item["cantidad"]
    if cambio["producto"]:
        cantidad = cantidad_real(cantidad, dux)
    texto = armar_texto(tipo, nombre, cantidad)
    sucursal = cambio["sucursal"] or item["sucursal"]
    resultado = await api.editar(item["id"], texto=texto, lista=TIPO_LISTA[tipo], sucursal=sucursal, **cambios)
    lote[cambio["renglon"] - 1] = item_de_lote(resultado["item"], {"tipo": tipo, "nombre": nombre, "cantidad": cantidad})
    if cambio["sucursal"] and tipo in ("retiro", "vencido"):
        ud["sucursal"] = cambio["sucursal"]
    return anotado(clave, lote, titulo="Listo, quedó así:")


async def borrar(context, clave, renglon=None):
    ud = context.user_data
    api = context.application.bot_data["api"]
    lote = ud.get("lotes", {}).get(clave)
    if not lote:
        return NO_ENCUENTRO, []
    elegidos = [lote[renglon - 1]] if renglon else list(lote)
    for item in elegidos:
        await api.deshacer(item["id"])
        lote.remove(item)
    if not lote:
        ud["lotes"].pop(clave)
        return BORRADO, []
    return anotado(clave, lote, titulo="Listo, lo borré. Quedó:")


def sucursal_escrita(texto):
    limpio = _limpio(texto)
    if len(limpio.split()) > 4:
        return None
    if "jorge" in limpio:
        return "san-jorge"
    if "trebol" in limpio:
        return "el-trebol"
    return None


def respuesta_que_es(texto):
    """Si contesto "Que es esto?" escribiendo en vez de tocar: retiro, vencido, faltante u otro."""
    limpio = _limpio(texto).strip(" .!")
    if len(limpio.split()) > 4:
        return None
    for clave, palabras in (("vencido", ("venc",)), ("retiro", ("lleve", "llevo")), ("faltante", ("falta",)),
                            ("otro", ("otra cosa", "otro"))):
        if any(p in limpio for p in palabras):
            return clave
    return None


async def con_sucursal(update, context, espera, sucursal):
    context.user_data["sucursal"] = sucursal
    return await anotar_renglones(update, context, espera["renglones"], espera["escuche"])


async def es_esto(update, context, espera, tipo):
    if tipo == "otro":  # que la app lo ordene como hace con Alexa
        quien = update.effective_user.full_name
        resultado = await context.application.bot_data["api"].anotar(espera["texto"], origen=f"telegram ({quien})",
                                                                      quien=quien)
        context.user_data.setdefault("items", {})[resultado["item"]["id"]] = resultado["item"]
        return confirmado(resultado)
    renglon = {"tipo": tipo, "producto": espera["texto"], "cantidad": None, "sucursal": None, "fecha": ""}
    return await anotar_renglones(update, context, [renglon], espera["escuche"])


async def procesar(update, context, texto, escuche=""):
    ud = context.user_data
    api = context.application.bot_data["api"]
    datos = context.application.bot_data
    espera = ud.pop("espera", None)
    if espera and espera["tipo"] == "incompleto":
        texto = PREFIJO[espera["que"]] + texto
    if espera and espera["tipo"] == "sucursal":  # escribio la sucursal en vez de tocar el boton
        sucursal = sucursal_escrita(texto)
        if not sucursal:
            ud["espera"] = espera  # no se pierde lo que estaba esperando
            return pedir_sucursal()
        return await con_sucursal(update, context, espera, sucursal)
    if espera and espera["tipo"] == "que_es" and respuesta_que_es(texto):
        return await es_esto(update, context, espera, respuesta_que_es(texto))
    lote = ud.get("lotes", {}).get(ud.get("ultimo"))
    try:
        r = await datos["entender"](texto, hoy(), lote)
    except ia.IAError as exc:
        log.warning("IA: %s. Uso las reglas.", exc)
        r = reglas(texto)
    if r is None or r["accion"] == "no_entiendo":
        ud["espera"] = {"tipo": "que_es", "texto": texto, "escuche": escuche}
        return que_es(escuche)
    accion = r["accion"]
    if accion == "saludo":
        return inicio()
    if accion == "incompleto":
        ud["espera"] = {"tipo": "incompleto", "que": r["tipo"]}
        return PREGUNTA[r["tipo"]], []
    if accion == "corregir":
        return await corregir(context, r["cambio"])
    if accion == "borrar":
        return await borrar(context, ud["ultimo"], r["cambio"]["renglon"] if r["cambio"] else None)
    if accion == "alexa":  # sin IA: que la app lo ordene como hace con Alexa
        resultado = await api.anotar(texto, origen=f"telegram ({update.effective_user.full_name})",
                                     quien=update.effective_user.full_name)
        context.user_data.setdefault("items", {})[resultado["item"]["id"]] = resultado["item"]
        return confirmado(resultado)
    return await anotar_renglones(update, context, r["renglones"], escuche)


async def responder(update, context, armar):
    try:
        mensaje, filas = await armar
    except ApiError:
        mensaje, filas = ERROR_API, []
    await update.message.reply_text(mensaje, reply_markup=teclado(filas) if filas else None)


async def texto_libre(update, context):
    if not await acceso(update, context):
        return
    await responder(update, context, procesar(update, context, update.message.text))


async def audio(update, context):
    if not await acceso(update, context):
        return
    datos = context.application.bot_data
    nota = update.message.voice or update.message.audio
    try:
        archivo = await nota.get_file()
        contenido = bytes(await archivo.download_as_bytearray())
        texto = await datos["transcribir"](contenido, "audio.ogg")
    except ia.IAError as exc:
        log.warning("Audio: %s", exc)
        await update.message.reply_text(NO_OI)
        return
    await responder(update, context, procesar(update, context, texto, escuche=texto))


async def otra_cosa(update, context):
    if not await acceso(update, context):
        return
    await update.message.reply_text(FOTOS)


async def ayuda(update, context):
    if not await acceso(update, context):
        return
    context.user_data.pop("espera", None)
    mensaje, filas = inicio()
    await update.message.reply_text(mensaje, reply_markup=teclado(filas))


async def ver_equipo(update, context):
    if not await acceso(update, context):
        return
    if yo(update, context)["rol"] not in eq.MANDAN:
        await update.message.reply_text(SOLO_JEFES)
        return
    mensaje, filas = lista_equipo(context.application.bot_data["equipo"]["miembros"])
    await update.message.reply_text(mensaje, reply_markup=teclado(filas) if filas else None)


async def lista(update, context):
    if not await acceso(update, context):
        return
    mensaje, filas = elegir_sucursal()
    await update.message.reply_text(mensaje, reply_markup=teclado(filas))


async def mostrar_pagina(api, context, sucursal, pagina):
    datos = await api.listar("" if sucursal == "ambas" else sucursal, limite=min(200, (pagina + 1) * 40))
    context.user_data.setdefault("items", {}).update({item["id"]: item for item in datos["items"]})
    return pendientes(datos, sucursal, pagina)


async def boton(update, context, dato):
    ud = context.user_data
    api = context.application.bot_data["api"]
    if dato == "lista":
        fija = (yo(update, context) or {}).get("sucursal")
        return await mostrar_pagina(api, context, fija, 0) if fija else elegir_sucursal()
    if dato.startswith(("eq:", "eqx:")) or dato.startswith("cg:"):
        rol = yo(update, context)["rol"]
        if rol not in eq.MANDAN:
            return SOLO_JEFES, []
    if dato.startswith("eq:"):
        return await decidir_entrada(update, context, dato)
    if dato.startswith("eqx:"):
        datos = context.application.bot_data
        m = datos["equipo"]["miembros"]
        if m.get(dato[4:], {}).get("rol") not in (None, *eq.MANDAN):
            m.pop(dato[4:])
            eq.guardar(datos["datos"], datos["equipo"])
        return lista_equipo(m)
    if dato.startswith("m:") or dato == "rt":  # menu (rt: boton viejo "Me lleve algo")
        que = "retiro" if dato == "rt" else dato[2:]
        ud["espera"] = {"tipo": "incompleto", "que": que}
        return PREGUNTA[que], []
    if dato.startswith("su:"):
        espera = ud.pop("espera", None)
        if not espera or espera["tipo"] != "sucursal":
            return NO_ENCUENTRO, []
        return await con_sucursal(update, context, espera, dato[3:])
    if dato.startswith("q:"):
        espera = ud.pop("espera", None)
        if not espera or espera["tipo"] != "que_es":
            return NO_ENCUENTRO, []
        return await es_esto(update, context, espera, dato[2:])
    if dato.startswith("d:"):
        return await borrar(context, dato[2:])
    if dato.startswith("k:"):
        if dato[2:] not in ud.get("lotes", {}):
            return NO_ENCUENTRO, []
        ud["ultimo"] = dato[2:]
        return CORREGIR, []
    if dato.startswith("z:"):
        return cambiar_sucursal(dato[2:])
    if dato.startswith("zs:"):
        _, clave, sucursal = dato.split(":")
        lote = ud.get("lotes", {}).get(clave)
        if not lote:
            return NO_ENCUENTRO, []
        for n, item in enumerate(lote):
            resultado = await api.editar(item["id"], sucursal=sucursal)
            lote[n] = item_de_lote(resultado["item"], item)
        if any(i["tipo"] in ("retiro", "vencido") for i in lote):
            ud["sucursal"] = sucursal
        return anotado(clave, lote, titulo="Listo, quedó así:")
    if dato.startswith("cg:"):  # Cargado, desde el aviso del lunes
        await api.hecho(int(dato[3:]), update.effective_user.full_name)
        return await armar_para_cargar(api)
    if dato.startswith("ver:"):
        partes = dato.split(":")
        return await mostrar_pagina(api, context, partes[1], int(partes[2]) if len(partes) > 2 else 0)
    if dato.startswith("h:"):
        partes = dato.split(":")
        item_id, sucursal = partes[1:3]
        await api.hecho(int(item_id), update.effective_user.full_name)
        ud.setdefault("items", {}).pop(int(item_id), None)
        return await mostrar_pagina(api, context, sucursal, int(partes[3]) if len(partes) > 3 else 0)
    if dato.startswith(("c:", "cl:", "cs:")):
        tipo, item_id = dato.split(":", 1)
        if int(item_id) not in ud.get("items", {}):
            return "No encuentro ese pendiente. Abrí Ver pendientes y probá de nuevo.", [[("Ver pendientes", "lista")]]
        if tipo == "c":
            return "Qué querés corregir?", [[("La lista", f"cl:{item_id}"), ("La sucursal", f"cs:{item_id}")]]
        return elegir_correccion(int(item_id), "lista" if tipo == "cl" else "sucursal")
    if dato.startswith(("l:", "s:")):
        tipo, item_id, valor = dato.split(":", 2)
        item = ud.get("items", {}).get(int(item_id))
        if not item:
            return "No encuentro ese pendiente. Abrí Ver pendientes y probá de nuevo.", [[("Ver pendientes", "lista")]]
        resultado = await api.corregir(item, valor if tipo == "l" else item["lista"],
                                       valor if tipo == "s" else item["sucursal"])
        ud["items"][int(item_id)] = resultado["item"]
        return confirmado(resultado)
    return inicio()  # botones viejos que ya no existen


async def botones(update, context):
    if not await acceso(update, context):
        return
    query = update.callback_query
    await query.answer()
    try:
        mensaje, filas = await boton(update, context, query.data)
    except ApiError:
        await query.message.reply_text(ERROR_API)
        return
    try:
        await query.edit_message_text(mensaje, reply_markup=teclado(filas) if filas else None)
    except BadRequest as exc:
        if "message is not modified" not in str(exc).lower():
            raise


async def iniciar_api(application):
    datos = application.bot_data
    cliente = httpx.AsyncClient(base_url=datos["url"], headers={"X-Alexa-Token": datos["alexa_token"]}, timeout=8)
    datos["api"] = PendientesAPI(cliente)
    ia_cliente = httpx.AsyncClient()
    datos["ia_cliente"] = ia_cliente
    datos["entender"] = lambda texto, dia, lote: ia.entender(texto, dia, lote, ia_cliente, datos["deepseek"])
    datos["transcribir"] = lambda audio, nombre: ia.transcribir(audio, nombre, ia_cliente, datos["groq"])
    datos["elegir"] = lambda dicho, candidatos: ia.elegir(dicho, candidatos, ia_cliente, datos["deepseek"])
    datos["cola"] = leer_cola(datos["datos"])


async def cerrar_api(application):
    await application.bot_data["api"].cliente.aclose()
    await application.bot_data["ia_cliente"].aclose()


def main():
    load_dotenv()
    token = os.getenv("TELEGRAM_TOKEN", "")
    alexa_token = os.getenv("ALEXA_TOKEN", "")
    ids = os.getenv("ADMINS") or os.getenv("CHATS_PERMITIDOS", "")  # solo la primera vez: despues manda equipo.json
    if not token or not alexa_token or not ids.strip():
        raise RuntimeError("Faltan TELEGRAM_TOKEN, ALEXA_TOKEN o ADMINS")

    logging.basicConfig(level=logging.INFO)
    logging.getLogger("httpx").setLevel(logging.WARNING)  # sus lineas INFO llevan el token del bot en la URL
    datos = Path(os.getenv("BOT_DATOS") or "datos")
    datos.mkdir(parents=True, exist_ok=True)
    # lo que cada persona estaba haciendo (preguntas a medias, ultima sucursal, lo ultimo anotado) sobrevive reinicios
    memoria = PicklePersistence(datos / "bot.pickle", update_interval=10,
                                store_data=PersistenceInput(bot_data=False, chat_data=False, callback_data=False))
    application = (ApplicationBuilder().token(token).persistence(memoria)
                   .post_init(iniciar_api).post_shutdown(cerrar_api).build())
    application.bot_data.update({
        "url": (os.getenv("BV_APPWEB") or "https://erp.buenavidaonline.com").rstrip("/"),
        "alexa_token": alexa_token,
        "deepseek": os.getenv("DEEP_SEEK_KEY", ""),
        "groq": os.getenv("GROQ_API_KEY", ""),
        "datos": str(datos),
    })
    carga = int(os.getenv("CARGA_DUX") or TATI)
    admins = {int(v.strip()) for v in ids.split(",") if v.strip()} - {carga}
    application.bot_data["equipo"] = eq.leer(str(datos), admins, carga)
    application.job_queue.run_repeating(subir_cola, interval=60, first=60)
    application.job_queue.run_daily(aviso_lunes, time(9, 0, tzinfo=ARGENTINA), days=(1,))  # 1 = lunes (0 es domingo)
    application.add_handler(CommandHandler(["start", "ayuda"], ayuda))
    application.add_handler(CommandHandler("lista", lista))
    application.add_handler(CommandHandler("equipo", ver_equipo))
    application.add_handler(CallbackQueryHandler(botones))
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, texto_libre))
    application.add_handler(MessageHandler(filters.VOICE | filters.AUDIO, audio))
    application.add_handler(MessageHandler(filters.PHOTO | filters.Sticker.ALL | filters.Document.ALL | filters.VIDEO,
                                           otra_cosa))
    application.run_polling()


if __name__ == "__main__":
    main()
