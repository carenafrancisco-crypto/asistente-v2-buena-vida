from datetime import datetime

from fastapi import APIRouter, Form, Query, Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse, Response
from fastapi.templating import Jinja2Templates
from starlette.concurrency import run_in_threadpool

from app.core.auth import COOKIE, MAX_AGE, anotar_falla, bloqueado, check_login, make_cookie, secret_ok, session_user
from app.core.config import get_settings
from app.services.order_math import sem_actual
from app.core.db import get_platform_status
from app.core.setup import build_setup_summary
from app.services.dashboard_service import build_dashboard_context
from app.services.order_service import (
    build_order_export,
    build_order_review,
    build_orders_zip_from_selection,
    list_order_modes,
    list_suppliers,
)
from app.services.product_service import (
    get_product_editor,
    list_incomplete_products,
    list_products,
    save_product_editor,
)
from app.services.stock_control_service import build_stock_control_context
from app.services.sync_service import build_sync_context
from app.services.sync_runtime import (
    cancel_dux_sync,
    get_sync_runtime_status,
    start_dux_sync_in_background,
    stock_freshness,
)


router = APIRouter()
templates = Jinja2Templates(directory="app/templates")


@router.get("/", include_in_schema=False)
def root() -> RedirectResponse:
    return RedirectResponse(url="/orders?mode=weekly", status_code=302)


@router.get("/dashboard", include_in_schema=False)
def dashboard_redirect() -> RedirectResponse:
    return RedirectResponse(url="/orders?mode=weekly", status_code=302)


def _safe_next(value: str) -> str:
    return value if value.startswith("/") and not value.startswith("//") else "/orders?mode=weekly"


@router.get("/login", response_class=HTMLResponse)
def login_page(request: Request, next: str = Query(default="/orders?mode=weekly")) -> HTMLResponse:
    context = {"request": request, "page_title": "Ingresar", "next": _safe_next(next), "error": ""}
    return templates.TemplateResponse("auth/login.html", context)


@router.post("/login", response_class=HTMLResponse)
def login_submit(
    request: Request,
    user: str = Form(default=""),
    password: str = Form(default=""),
    next: str = Form(default="/orders?mode=weekly"),
) -> Response:
    s = get_settings()
    ip = request.client.host if request.client else "?"
    destino = _safe_next(next)
    if not secret_ok(s):
        error = "El ingreso no esta configurado en el servidor. Avisale a Francisco."
    elif bloqueado(ip):
        error = "Demasiados intentos. Proba de nuevo en 15 minutos."
    elif (ok := check_login(s, user, password)):
        response = RedirectResponse(url=destino, status_code=303)
        response.set_cookie(COOKIE, make_cookie(s, ok), max_age=MAX_AGE, httponly=True,
                            secure=s.app_env == "production", samesite="lax")
        return response
    else:
        anotar_falla(ip)
        error = "Usuario o clave incorrectos."
    context = {"request": request, "page_title": "Ingresar", "next": destino, "error": error, "user": user}
    return templates.TemplateResponse("auth/login.html", context, status_code=401)


@router.get("/logout", include_in_schema=False)
def logout() -> RedirectResponse:
    response = RedirectResponse(url="/login", status_code=303)
    response.delete_cookie(COOKIE)
    return response


@router.get("/setup", response_class=HTMLResponse)
def setup_page(request: Request) -> HTMLResponse:
    context = {
        "request": request,
        "page_title": "Setup",
        "platform": get_platform_status(),
        "checks": build_setup_summary(),
    }
    return templates.TemplateResponse("setup.html", context)


@router.get("/products", response_class=HTMLResponse)
def products_page(request: Request) -> HTMLResponse:
    context = {
        "request": request,
        "page_title": "Productos",
        "platform": get_platform_status(),
        "products": list_products(),
    }
    return templates.TemplateResponse("products/list.html", context)


@router.get("/products/incomplete", response_class=HTMLResponse)
def incomplete_products_page(
    request: Request,
    notice: str = Query(default=""),
    location: str = Query(default="san-jorge"),
) -> HTMLResponse:
    location = location if location in ("san-jorge", "el-trebol") else "san-jorge"
    context = {
        "request": request,
        "page_title": "Productos incompletos",
        "platform": get_platform_status(),
        "products": list_incomplete_products(location),
        "notice": notice,
        "location": location,
    }
    return templates.TemplateResponse("products/incomplete.html", context)


@router.get("/products/{sku}/edit", response_class=HTMLResponse)
def product_edit_page(
    request: Request,
    sku: str,
    notice: str = Query(default=""),
) -> HTMLResponse:
    product = get_product_editor(sku)
    if product is None:
        return RedirectResponse(url="/products/incomplete?notice=Producto no encontrado", status_code=303)
    context = {
        "request": request,
        "page_title": f"Editar {product['sku']}",
        "platform": get_platform_status(),
        "product": product,
        "notice": notice,
    }
    return templates.TemplateResponse("products/edit.html", context)


@router.post("/products/{sku}/edit", include_in_schema=False)
def product_edit_save(
    sku: str,
    supplier_main: str = Form(default=""),
    supplier_secondary: str = Form(default=""),
    ideal_san_jorge: float = Form(default=0),
    ideal_el_trebol: float = Form(default=0),
) -> RedirectResponse:
    save_product_editor(
        sku=sku,
        supplier_main=supplier_main,
        supplier_secondary=supplier_secondary,
        ideal_san_jorge=ideal_san_jorge,
        ideal_el_trebol=ideal_el_trebol,
    )
    return RedirectResponse(url=f"/products/{sku}/edit?notice=Guardado", status_code=303)


@router.get("/sync", response_class=HTMLResponse)
def sync_page(
    request: Request,
    notice: str = Query(default=""),
) -> HTMLResponse:
    context = build_sync_context(notice=notice)
    context["request"] = request
    return templates.TemplateResponse("sync/index.html", context)


@router.post("/sync/run", include_in_schema=False)
def sync_run() -> RedirectResponse:
    if not get_settings().sync_enabled:
        return RedirectResponse(url="/sync?notice=En esta instalacion la actualizacion esta apagada.", status_code=303)
    started = start_dux_sync_in_background()
    notice = "Empezo la actualizacion. Tarda unos minutos." if started else "Ya se esta actualizando."
    return RedirectResponse(url=f"/sync?notice={notice}", status_code=303)


@router.post("/api/sync/run")
def api_sync_run() -> JSONResponse:
    """La usan el cartel del pedido y la corrida automatica de la noche."""
    if not get_settings().sync_enabled:
        return JSONResponse({"started": False, "detail": "apagado"}, status_code=409)
    return JSONResponse({"started": start_dux_sync_in_background()})


@router.get("/api/sync/freshness")
def api_sync_freshness() -> dict:
    return stock_freshness()


@router.post("/sync/cancel", include_in_schema=False)
def sync_cancel() -> RedirectResponse:
    cancelled = cancel_dux_sync()
    notice = "Cancelando sync..." if cancelled else "No hay sync en curso."
    return RedirectResponse(url=f"/sync?notice={notice}", status_code=303)


@router.get("/api/sync/status")
def sync_status() -> dict:
    return get_sync_runtime_status()


@router.get("/control", response_class=HTMLResponse)
def control_page(
    request: Request,
    location: str = Query(default="san-jorge"),
    cantidad: int = Query(default=8),
) -> HTMLResponse:
    context = build_stock_control_context(location=location, cantidad=cantidad)
    context["request"] = request
    return templates.TemplateResponse("control/index.html", context)


@router.get("/pendientes", response_class=HTMLResponse)
def pendientes_page(request: Request) -> HTMLResponse:
    context = {"request": request, "page_title": "Pendientes", "platform": get_platform_status()}
    return templates.TemplateResponse("pendientes/index.html", context)


@router.get("/pedidos", response_class=HTMLResponse)
def pedidos_page(request: Request) -> HTMLResponse:
    context = {"request": request, "page_title": "Pedidos en camino", "platform": get_platform_status()}
    return templates.TemplateResponse("pedidos/index.html", context)


@router.get("/asistente", response_class=HTMLResponse)
def asistente_page(request: Request) -> HTMLResponse:
    context = {"request": request, "page_title": "Lo que preparo el asistente", "platform": get_platform_status()}
    return templates.TemplateResponse("asistente/index.html", context)


@router.get("/calibrar", response_class=HTMLResponse)
def calibrar_page(request: Request) -> HTMLResponse:
    context = {"request": request, "page_title": "Calibrar frescos", "platform": get_platform_status()}
    return templates.TemplateResponse("calibrar/index.html", context)


@router.get("/planillas", response_class=HTMLResponse)
def planillas_page(request: Request) -> HTMLResponse:
    context = {"request": request, "page_title": "Planillas de distribuidores", "platform": get_platform_status()}
    return templates.TemplateResponse("planillas/index.html", context)


@router.get("/orders", response_class=HTMLResponse)
def orders_page(
    request: Request,
    mode: str = Query(default="weekly"),
) -> HTMLResponse:
    modes = list_order_modes()
    selected_mode = mode if mode in {item["code"] for item in modes} else "weekly"
    mode_label = next((m["label"] for m in modes if m["code"] == selected_mode), "Pedido semanal")
    context = {
        "request": request,
        "page_title": mode_label,
        "mode_label": mode_label,
        "platform": get_platform_status(),
        "modes": modes,
        "selected_mode": selected_mode,
        "stock": stock_freshness(),
        "current_week": sem_actual(datetime.now().day),
        "draft_user": session_user(get_settings(), request.cookies.get(COOKIE)) or "local",
        "draft_period": datetime.now().strftime("%Y-%m"),
    }
    return templates.TemplateResponse("orders/index.html", context)


@router.get("/api/orders/review")
def api_order_review(
    mode: str = Query(default="weekly"),
    location: str = Query(default="san-jorge"),
    week: int = Query(default=1),
    threshold: float = Query(default=0.3),
    supplier: str = Query(default=""),
) -> JSONResponse:
    review = build_order_review(mode=mode, location=location, week=week, threshold=threshold, supplier=supplier)
    return JSONResponse({
        "mode": review["mode"],
        "location": review["location"],
        "week": review["week"],
        "items": review["items"],
        "alertas": review.get("alertas", {"sin_proveedor": [], "prov_no_reg": [], "sin_stock_ideal": [], "total": 0}),
        "totals": review["totals"],
    })


@router.get("/api/orders/suppliers")
def api_order_suppliers() -> JSONResponse:
    return JSONResponse({"suppliers": list_suppliers()})


@router.get("/orders/export")
def order_export(
    mode: str = Query(default="weekly"),
    location: str = Query(default="san-jorge"),
    week: int = Query(default=1),
    threshold: float = Query(default=0.3),
) -> Response:
    zip_bytes, filename = build_order_export(
        mode=mode,
        location=location,
        week=week,
        threshold=threshold,
    )
    return Response(
        content=zip_bytes,
        media_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.post("/orders/export")
async def order_export_selection(request: Request) -> Response:
    payload = await request.json()
    # Excel + bajar planillas de Google tarda: fuera del hilo principal, asi la otra sucursal no queda esperando
    zip_bytes, filename = await run_in_threadpool(build_orders_zip_from_selection, payload)
    try:  # planilla del distribuidor como archivo extra; si falla, va el zip de siempre
        from app.services.planillas.pedido import sumar
        zip_bytes, aviso = await run_in_threadpool(sumar, zip_bytes, payload)
    except Exception:  # noqa: BLE001
        aviso = "No se pudo armar la planilla del distribuidor: usa el Excel de siempre."
    return Response(
        content=zip_bytes,
        media_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="{filename}"', "X-Planillas": aviso},
    )
