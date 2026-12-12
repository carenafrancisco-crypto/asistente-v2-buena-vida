import re
from pathlib import Path

from urllib.parse import quote

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles

from app.api.frescos import router as frescos_router
from app.api.pedidos import router as pedidos_router
from app.api.planillas import router as planillas_router
from app.api.pendientes import productos_router
from app.api.pendientes import router as pendientes_router
from app.api.web import router as web_router
from app.core.auth import COOKIE, PUBLIC_PREFIXES, alexa_ok, pilot_ok, session_user
from app.core.config import get_settings


BASE_DIR = Path(__file__).resolve().parent
settings = get_settings()

# El token del piloto lee todo, pero solo escribe en esto: la actualizacion de las 5 (cron),
# armar el Excel (pantalla del asistente), proponer uniones de planillas (nunca confirmarlas)
# y dejar pedidos preparados (borradores: Tati decide y genera).
PILOTO_ESCRIBE = re.compile(r"^(/api/sync/run|/orders/export|/api/planillas/[A-Za-z]+/propuestas|/api/pedidos/borradores)$")


def piloto_puede(request: Request) -> bool:
    return request.method in ("GET", "HEAD") or bool(PILOTO_ESCRIBE.match(request.url.path))

def alexa_puede(request: Request) -> bool:
    """Alexa y el bot anotan y corrigen; duenos y productos aprendidos se cambian solo con sesion (pantalla)."""
    path = request.url.path
    return request.method in ("GET", "HEAD") or not (path.startswith("/api/pendientes/duenos") or path.endswith("/producto"))

app = FastAPI(
    title=settings.app_name,
    debug=settings.app_debug,
)



@app.middleware("http")
async def require_login(request: Request, call_next):
    s = get_settings()
    path = request.url.path
    if (not s.auth_enabled or path.startswith(PUBLIC_PREFIXES)
            or session_user(s, request.cookies.get(COOKIE))
            or (pilot_ok(s, request.headers.get("x-bv-token")) and piloto_puede(request))
            or ((path in ("/api/pendientes", "/api/productos/buscar") or path.startswith("/api/pendientes/"))
                and alexa_puede(request) and alexa_ok(s, request.headers.get("x-alexa-token")))):
        return await call_next(request)
    if request.method == "GET" and not path.startswith("/api/"):
        destino = path + (f"?{request.url.query}" if request.url.query else "")
        return RedirectResponse(url=f"/login?next={quote(destino)}", status_code=303)
    return JSONResponse({"detail": "Hay que ingresar"}, status_code=401)


app.mount("/static", StaticFiles(directory=BASE_DIR / "static"), name="static")
app.include_router(web_router)
app.include_router(pendientes_router)
app.include_router(productos_router)
app.include_router(pedidos_router)
app.include_router(planillas_router)
app.include_router(frescos_router)


@app.get("/health")
def health() -> dict:
    return {
        "status": "ok",
        "app": settings.app_name,
        "environment": settings.app_env,
        "data_backend": settings.data_backend,
    }
