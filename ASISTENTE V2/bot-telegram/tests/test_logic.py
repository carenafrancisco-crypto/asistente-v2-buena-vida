import asyncio
import json

import httpx
import pytest

from logic import ApiError, PendientesAPI, armar_texto, cantidad_real, elegir_producto, permitido, reglas


def api_con(responder):
    return httpx.AsyncClient(
        base_url="https://ejemplo.test",
        headers={"X-Alexa-Token": "clave-prueba"},
        timeout=8,
        transport=httpx.MockTransport(responder),
    )


def test_permitido_solo_en_chat_privado():
    assert permitido(42, "private", {42})
    assert not permitido(43, "private", {42})
    assert not permitido(42, "group", {42})


def test_anotar_nuevo_y_repetido():
    llamadas = []

    def responder(request):
        llamadas.append((request.headers["X-Alexa-Token"], json.loads(request.content)))
        return httpx.Response(201, json={"item": {"id": 7, "texto": "avena"}, "nuevo": len(llamadas) == 1})

    async def correr():
        async with api_con(responder) as cliente:
            api = PendientesAPI(cliente)
            return await api.anotar("falta avena"), await api.anotar("falta avena")

    primero, segundo = asyncio.run(correr())
    assert primero["nuevo"] is True and segundo["nuevo"] is False
    assert llamadas == [("clave-prueba", {"texto": "falta avena", "origen": "telegram", "quien": ""})] * 2


def test_listar_y_hecho():
    llamadas = []

    def responder(request):
        llamadas.append((request.method, request.url.path, dict(request.url.params), request.content))
        if request.method == "GET":
            return httpx.Response(200, json={"items": [], "total": 0})
        return httpx.Response(200, json={"item": {"id": 8, "estado": "hecho"}})

    async def correr():
        async with api_con(responder) as cliente:
            api = PendientesAPI(cliente)
            return await api.listar("el-trebol"), await api.hecho(8, "Francisco")

    listado, cerrado = asyncio.run(correr())
    assert listado == {"items": [], "total": 0}
    assert cerrado["item"]["estado"] == "hecho"
    assert llamadas[0][2] == {"estado": "abierto", "limite": "40", "sucursal": "el-trebol"}
    assert llamadas[1][1] == "/api/pendientes/8/hecho"
    assert json.loads(llamadas[1][3]) == {"quien": "Francisco"}


def test_corregir_edita_en_el_lugar():
    pedidos = []

    def responder(request):
        pedidos.append((request.url.path, json.loads(request.content)))
        return httpx.Response(200, json={"item": {"id": 7, "texto": "avena", "lista": "compras", "sucursal": "el-trebol"}})

    async def correr():
        async with api_con(responder) as cliente:
            return await PendientesAPI(cliente).corregir({"id": 7}, "compras", "el-trebol")

    r = asyncio.run(correr())
    assert pedidos == [("/api/pendientes/7/editar", {"lista": "compras", "sucursal": "el-trebol"})]
    assert r["item"]["lista"] == "compras" and r["nuevo"] is True


def test_buscar_si_falla_devuelve_vacio():
    async def correr():
        async with api_con(lambda request: httpx.Response(500)) as cliente:
            return await PendientesAPI(cliente).buscar("avena")

    assert asyncio.run(correr()) == []


def test_reglas_de_respaldo():
    assert reglas("hola")["accion"] == "saludo"
    assert reglas("me lleve algo") == {"accion": "incompleto", "renglones": [], "cambio": None, "tipo": "retiro"}
    r = reglas("Se vencieron 3 yogures")["renglones"][0]
    assert (r["tipo"], r["producto"], r["cantidad"]) == ("vencido", "yogures", "3")
    r = reglas("me llevé 500 g de nueces")["renglones"][0]
    assert (r["tipo"], r["producto"], r["cantidad"]) == ("retiro", "nueces", "500 g")
    assert reglas("hay que pagar la luz")["accion"] == "alexa"
    assert reglas("asdf qwer") is None


def test_elegir_producto_solo_sin_dudas():
    assert elegir_producto([{"nombre": "POROTO ADUKI X100G", "puntos": 1.7}, {"nombre": "WAKAS", "puntos": 0.6}])["nombre"] == "POROTO ADUKI X100G"
    assert elegir_producto([{"nombre": "HELENA TARTA", "puntos": 1.7}, {"nombre": "FAYETTE TARTA", "puntos": 1.6}]) is None
    assert elegir_producto([{"nombre": "A", "puntos": 0.95}, {"nombre": "B", "puntos": 0.7}])["nombre"] == "A"
    assert elegir_producto([{"nombre": "A", "puntos": 0.89}, {"nombre": "B", "puntos": 0.89}]) is None
    assert elegir_producto([]) is None


def test_armar_texto():
    assert armar_texto("retiro", "yogur griego", None) == "1 Yogur griego"
    assert armar_texto("vencido", "BUDIN", "2") == "2 BUDIN"
    assert armar_texto("faltante", "avena", "2 kg") == "Avena (2 kg)"
    assert armar_texto("pago", "la luz", None) == "La luz"


def test_error_de_api_y_timeout():
    def falla(request):
        raise httpx.ReadTimeout("falla", request=request)

    async def correr():
        async with api_con(falla) as cliente:
            try:
                await PendientesAPI(cliente).anotar("avena")
            except ApiError:
                return True
        return False

    assert asyncio.run(correr())


def test_leer_frase_retiro_y_saludo():
    from logic import es_saludo, leer_retiro
    assert leer_retiro("Hola me llevé algo") == ""
    assert leer_retiro("Me lleve mercaderia") == ""
    assert leer_retiro("me llevo 2 yogures griegos") == "2 yogures griegos"
    assert leer_retiro("Nos llevamos: 1 pan integral") == "1 pan integral"
    assert leer_retiro("falta avena") is None
    assert leer_retiro("se llevaron la heladera") is None
    assert es_saludo("Hola!") and es_saludo("buen día") and not es_saludo("hola falta avena")


def test_cantidad_real():
    assert cantidad_real("250", "EL NOGAL MIEL 250G") == "1"
    assert cantidad_real("500", "TOMATE CHERRY COSMOPONIA X500") == "1"
    assert cantidad_real("2", "EL NOGAL MIEL 250G") == "2"
    assert cantidad_real("25", "EL NOGAL MIEL 250G") == "25"
    assert cantidad_real("500 g", "ALMENDRAS X KG") == "500 g"
    assert cantidad_real("100", "AVENA X1000G") == "100"
    assert cantidad_real(None, "X") is None


def test_ia_elegir_solo_acepta_un_codigo_de_las_opciones():
    import ia
    opciones = [{"sku": "824", "nombre": "LADDUBAR BARRA BROWNIE"}, {"sku": "7", "nombre": "ALDMOND BROWNIE"}]

    def con(respuesta):
        contenido = json.dumps(respuesta)
        return httpx.AsyncClient(transport=httpx.MockTransport(
            lambda r: httpx.Response(200, json={"choices": [{"message": {"content": contenido}}]})))

    async def correr():
        assert (await ia.elegir("laddu brownie", opciones, con({"codigo": "824"}), "k"))["nombre"] == "LADDUBAR BARRA BROWNIE"
        assert await ia.elegir("brownie", opciones, con({"codigo": None}), "k") is None
        with pytest.raises(ia.IAError):
            await ia.elegir("brownie", opciones, con({"codigo": "999"}), "k")
        assert await ia.elegir("x", [], con({"codigo": "1"}), "k") is None

    asyncio.run(correr())
