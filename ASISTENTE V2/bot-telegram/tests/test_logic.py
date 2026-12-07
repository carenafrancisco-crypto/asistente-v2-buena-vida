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
    assert llamadas[0][2] == {"estado": "abierto", "limite": "50", "sucursal": "el-trebol"}
    assert llamadas[1][1] == "/api/pendientes/8/hecho"
    assert json.loads(llamadas[1][3]) == {"quien": "Francisco"}


def test_corregir_cierra_y_reanota_explicitamente():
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
        ("/api/pendientes/8/hecho", {"quien": "Francisco"}),
        ("/api/pendientes", {"texto": "avena", "origen": "telegram", "lista": "compras", "sucursal": "el-trebol"}),
    ]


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
