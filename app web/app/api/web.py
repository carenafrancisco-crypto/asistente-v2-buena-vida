from fastapi import APIRouter, Form, Query, Request
from fastapi.responses import HTMLResponse, RedirectResponse, Response
from fastapi.templating import Jinja2Templates

from app.core.db import get_platform_status
from app.core.setup import build_setup_summary
from app.services.dashboard_service import build_dashboard_context
from app.services.order_service import build_order_export, build_order_review, list_order_modes
from app.services.product_service import (
    get_product_editor,
    list_incomplete_products,
    list_products,
    save_product_editor,
)
from app.services.stock_control_service import build_stock_control_context
from app.services.sync_service import build_sync_context
from app.services.sync_runtime import start_dux_sync_in_background


router = APIRouter()
templates = Jinja2Templates(directory="app/templates")


@router.get("/", include_in_schema=False)
def root() -> RedirectResponse:
    return RedirectResponse(url="/dashboard", status_code=302)


@router.get("/login", response_class=HTMLResponse)
def login_page(request: Request) -> HTMLResponse:
    context = {
        "request": request,
        "page_title": "Ingresar",
        "platform": get_platform_status(),
    }
    return templates.TemplateResponse("auth/login.html", context)


@router.get("/dashboard", response_class=HTMLResponse)
def dashboard_page(request: Request) -> HTMLResponse:
    context = build_dashboard_context()
    context["request"] = request
    return templates.TemplateResponse("dashboard.html", context)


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
) -> HTMLResponse:
    context = {
        "request": request,
        "page_title": "Productos incompletos",
        "platform": get_platform_status(),
        "products": list_incomplete_products(),
        "notice": notice,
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
    started = start_dux_sync_in_background()
    notice = "Sync Dux iniciada." if started else "Ya hay una sync en curso."
    return RedirectResponse(url=f"/sync?notice={notice}", status_code=303)


@router.get("/control", response_class=HTMLResponse)
def control_page(
    request: Request,
    location: str = Query(default="san-jorge"),
    cantidad: int = Query(default=8),
) -> HTMLResponse:
    context = build_stock_control_context(location=location, cantidad=cantidad)
    context["request"] = request
    return templates.TemplateResponse("control/index.html", context)


@router.get("/orders", response_class=HTMLResponse)
def orders_page(
    request: Request,
    mode: str = Query(default="weekly"),
) -> HTMLResponse:
    modes = list_order_modes()
    selected_mode = mode if mode in {item["code"] for item in modes} else "weekly"
    context = {
        "request": request,
        "page_title": "Pedidos",
        "platform": get_platform_status(),
        "modes": modes,
        "selected_mode": selected_mode,
    }
    return templates.TemplateResponse("orders/index.html", context)


@router.get("/orders/review", response_class=HTMLResponse)
def order_review_page(
    request: Request,
    mode: str = Query(default="weekly"),
    location: str = Query(default="san-jorge"),
    week: int = Query(default=1),
    threshold: float = Query(default=0.3),
) -> HTMLResponse:
    context = build_order_review(
        mode=mode,
        location=location,
        week=week,
        threshold=threshold,
    )
    context["request"] = request
    return templates.TemplateResponse("orders/review.html", context)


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
