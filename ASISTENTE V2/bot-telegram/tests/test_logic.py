import asyncio
import json

import httpx

from logic import ApiError, PendientesAPI, permitido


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
    assert llamadas == [("clave-prueba", {"texto": "falta avena", "origen": "telegram"})] * 2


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


def test_corregir_reanota_y_despues_cierra():
    llamadas = []

    def responder(request):
        llamadas.append((request.url.path, json.loads(request.content)))
        if request.url.path.endswith("/hecho"):
            return httpx.Response(200, json={"item": {"id": 8, "estado": "hecho"}})
        return httpx.Response(201, json={"item": {"id": 9, "texto": "avena"}, "nuevo": True})

    async def correr():
        async with api_con(responder) as cliente:
            return await PendientesAPI(cliente).corregir(
                {"id": 8, "texto": "avena"}, "compras", "el-trebol", "Francisco"
            )

    assert asyncio.run(correr())["item"]["id"] == 9
    assert llamadas == [
        ("/api/pendientes", {"texto": "avena", "origen": "telegram", "lista": "compras", "sucursal": "el-trebol"}),
        ("/api/pendientes/8/hecho", {"quien": "Francisco"}),
    ]


def test_corregir_no_cierra_si_falla_el_alta():
    llamadas = []

    def responder(request):
        llamadas.append(request.url.path)
        return httpx.Response(503, text="fallo")

    async def correr():
        async with api_con(responder) as cliente:
            try:
                await PendientesAPI(cliente).corregir(
                    {"id": 8, "texto": "avena"}, "compras", "el-trebol", "Francisco"
                )
            except ApiError:
                return
        assert False, "Esperaba un error de API"

    asyncio.run(correr())
    assert llamadas == ["/api/pendientes"]


def test_corregir_misma_lista_no_cierra_el_unico_pendiente():
    llamadas = []

    def responder(request):
        llamadas.append(request.url.path)
        return httpx.Response(201, json={"item": {"id": 8, "texto": "avena"}, "nuevo": False})

    async def correr():
        async with api_con(responder) as cliente:
            return await PendientesAPI(cliente).corregir(
                {"id": 8, "texto": "avena"}, "faltantes", "san-jorge", "Francisco"
            )

    assert asyncio.run(correr())["item"]["id"] == 8
    assert llamadas == ["/api/pendientes"]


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
