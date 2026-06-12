from __future__ import annotations

import json
import os
import re
import unicodedata
from pathlib import Path


def _normalize_text(value: str) -> str:
    value = unicodedata.normalize("NFD", str(value or ""))
    value = "".join(char for char in value if unicodedata.category(char) != "Mn").lower()
    value = re.sub(r"[^a-z0-9\s]", " ", value)
    return re.sub(r"\s+", " ", value).strip()


def provider_slug(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", _normalize_text(value)).strip("-")


def provider_channel(provider: dict) -> str:
    channel = str(provider.get("channel") or "").strip().lower()
    if channel:
        return channel
    modalidad = str(provider.get("modalidad") or "").strip().lower()
    if modalidad == "web":
        return "web"
    if modalidad in {"whatsapp", "email"}:
        return modalidad
    if modalidad in {"csv", "excel"}:
        return "file"
    return "manual"


def provider_action_label(provider: dict) -> str:
    action = str(provider.get("accion_principal") or "").strip()
    if action:
        return action
    channel = provider_channel(provider)
    if channel == "web":
        return "Abrir proveedor"
    if channel == "file":
        return "Preparar archivo"
    if channel == "whatsapp":
        return "Preparar WhatsApp"
    if channel == "email":
        return "Preparar email"
    return "Revisar manualmente"


def default_providers_config() -> dict:
    return {
        "schema_version": "proveedores_buena_vida.v2",
        "proveedores": [
            {
                "id": "pepino",
                "nombre": "PEPINO",
                "aliases": ["PEPINO", "DISTRIBUIDORA PEPINO"],
                "dominios": ["distribuidorapepino.com.ar"],
                "modalidad": "web",
                "channel": "web",
                "engine": "odoo",
                "adaptador": "pepino",
                "flow_type": "web_assisted",
                "output_format": "panel_text",
                "accion_principal": "Abrir tienda",
                "url": "https://distribuidorapepino.com.ar/shop",
                "chrome_profile_directory_env": "PEPINO_CHROME_PROFILE_DIRECTORY",
                "chrome_profile_directory_default": "Profile 6",
                "chrome_profile_name_env": "PEPINO_CHROME_PROFILE_NAME",
                "chrome_profile_name_default": "Buena Vida Tienda",
                "estado": "activo",
            },
            {
                "id": "babka",
                "nombre": "BABKA",
                "aliases": ["BABKA", "DISTRIBUIDORA BABKA"],
                "dominios": ["babkadistribuidora.com.ar", "www.babkadistribuidora.com.ar"],
                "modalidad": "web",
                "channel": "web",
                "engine": "odoo",
                "adaptador": "odoo",
                "flow_type": "web_assisted",
                "output_format": "panel_text",
                "accion_principal": "Abrir tienda",
                "url": "https://www.babkadistribuidora.com.ar/shop",
                "estado": "activo",
            },
            {
                "id": "qtv",
                "nombre": "QTV",
                "aliases": ["QTV", "DISTRIBUIDORA QTV"],
                "dominios": ["distribuidoraqtv.com.ar", "www.distribuidoraqtv.com.ar"],
                "modalidad": "web",
                "channel": "web",
                "engine": "odoo",
                "adaptador": "odoo",
                "flow_type": "web_assisted",
                "output_format": "panel_text",
                "accion_principal": "Abrir tienda",
                "url": "https://distribuidoraqtv.com.ar/shop",
                "estado": "activo",
            },
            {
                "id": "conscienciav",
                "nombre": "CONSCIENCIA V",
                "aliases": ["CONSCIENCIAV", "CONSCIENCIA V", "CONCIENCIA VEGANA", "CONSCIENCIA VEGANA"],
                "dominios": ["conscienciav.com", "conscienciav.adhoc.ar"],
                "modalidad": "web",
                "channel": "web",
                "engine": "odoo",
                "adaptador": "odoo",
                "flow_type": "web_assisted",
                "output_format": "panel_text",
                "accion_principal": "Abrir tienda",
                "url": "https://conscienciav.adhoc.ar/shop",
                "estado": "activo",
            },
            {
                "id": "zucchi",
                "nombre": "ZUCCHI",
                "aliases": ["ZUCCHI", "ALIMENTOS ZUCCHI"],
                "dominios": ["alimentoszucchi.com.ar", "www.alimentoszucchi.com.ar"],
                "modalidad": "web",
                "channel": "web",
                "engine": "woocommerce",
                "adaptador": "woocommerce",
                "flow_type": "web_assisted",
                "output_format": "panel_text",
                "accion_principal": "Abrir tienda",
                "url": "https://alimentoszucchi.com.ar/tienda/",
                "estado": "activo",
            },
            {
                "id": "almacen_del_celiaco",
                "nombre": "ALMACEN DEL CELIACO",
                "aliases": ["ALMACEN DEL CELIACO"],
                "dominios": ["tienda.almacendelceliaco.com.ar"],
                "modalidad": "web",
                "channel": "web",
                "engine": "php_custom",
                "adaptador": "php_custom_almacen_del_celiaco",
                "flow_type": "web_assisted",
                "output_format": "panel_text",
                "accion_principal": "Abrir tienda",
                "url": "https://tienda.almacendelceliaco.com.ar/",
                "requiere_login": False,
                "estado_relevamiento": "har_analizado",
                "notas_tecnicas": [
                    "GET /json/articulos.json",
                    "POST /index.php con textBuscador/bus",
                    "POST /add_carrito.php con action=ajax&cod=<codigo>&cant=<cantidad>",
                ],
                "estado": "activo",
            },
            {
                "id": "nutrerfoods",
                "nombre": "NUTRER FOODS",
                "aliases": ["NUTRER FOODS"],
                "dominios": ["nutrerfoods.com", "www.nutrerfoods.com"],
                "modalidad": "web",
                "channel": "web",
                "engine": "php_api_custom",
                "adaptador": "php_api_custom_nutrerfoods",
                "flow_type": "web_assisted",
                "output_format": "panel_text",
                "accion_principal": "Abrir tienda",
                "url": "https://nutrerfoods.com/",
                "requiere_login": False,
                "estado_relevamiento": "har_analizado",
                "notas_tecnicas": [
                    "GET /buscador/getProductosBuscador/<termino>/0",
                    "GET /index/getProductoDeAgrupador/<id>",
                    "GET /carrito/getPedidoActual",
                    "POST /carrito/addProducto con producto=<id>&cantidad=<cantidad>",
                ],
                "estado": "activo",
            },
            {
                "id": "bensor_distribuidora",
                "nombre": "BENSOR DISTRIBUIDORA",
                "aliases": ["BENSOR DISTRIBUIDORA", "BENSOR"],
                "dominios": ["bensordistribuidora.com.ar", "www.bensordistribuidora.com.ar"],
                "modalidad": "web",
                "channel": "web",
                "engine": "woocommerce_flatsome",
                "adaptador": "woocommerce_bensor",
                "flow_type": "web_assisted",
                "output_format": "panel_text",
                "accion_principal": "Abrir tienda",
                "url": "https://bensordistribuidora.com.ar/",
                "requiere_login": False,
                "estado_relevamiento": "har_analizado",
                "notas_tecnicas": [
                    "GET /wp-admin/admin-ajax.php?action=flatsome_ajax_search_products&query=<termino>",
                    "GET /?product_cat=&s=<termino>&post_type=product",
                    "POST /?wc-ajax=wooaa_add_to_cart",
                    "quantity + product_id + action=wooaa_add_to_cart + nonce",
                ],
                "estado": "activo",
            },
            {
                "id": "cv_natural",
                "nombre": "CV NATURAL",
                "aliases": ["CV NATURAL"],
                "dominios": ["cvnatural.com", "www.cvnatural.com"],
                "modalidad": "web",
                "channel": "web",
                "engine": "php_api_custom_angular",
                "adaptador": "php_api_custom_cv_natural",
                "flow_type": "web_assisted",
                "output_format": "panel_text",
                "accion_principal": "Abrir tienda",
                "url": "https://www.cvnatural.com/",
                "requiere_login": True,
                "estado_relevamiento": "har_analizado_parcial_carrito",
                "notas_tecnicas": [
                    "POST /assets/api/index.php?c=search&a=search",
                    "GET /assets/api/index.php?c=product&a=view&id=<id>",
                    "GET /assets/api/index.php?c=product&a=byCategory&catId=<id>&page=<n>",
                    "Modo inicial visual asistido; no guardar tokens.",
                ],
                "estado": "activo",
            },
        ],
    }


def load_providers_config(config_path: Path) -> dict:
    if config_path.exists():
        try:
            payload = json.loads(config_path.read_text(encoding="utf-8"))
            if isinstance(payload, dict) and isinstance(payload.get("proveedores"), list):
                payload.setdefault("schema_version", "proveedores_buena_vida.v2")
                return payload
        except json.JSONDecodeError:
            pass
    return default_providers_config()


def provider_matches_name(provider: dict, supplier_name: str) -> bool:
    wanted = _normalize_text(supplier_name)
    if not wanted:
        return False
    names = [provider.get("id", ""), provider.get("nombre", ""), *(provider.get("aliases") or [])]
    return any(_normalize_text(name) == wanted for name in names)


def provider_for_supplier(supplier_name: str, providers_config: dict) -> dict:
    for provider in providers_config.get("proveedores", []):
        if isinstance(provider, dict) and provider_matches_name(provider, supplier_name):
            return provider
    supplier_id = provider_slug(supplier_name)
    return {
        "id": supplier_id,
        "nombre": supplier_name,
        "modalidad": "manual",
        "channel": "manual",
        "engine": "manual",
        "adaptador": "",
        "flow_type": "manual_review",
        "output_format": "none",
        "accion_principal": "Revisar manualmente",
        "url": "",
        "estado": "sin_configurar",
    }


def provider_contract_config(provider: dict) -> dict:
    profile_directory = os.environ.get(
        str(provider.get("chrome_profile_directory_env") or ""),
        str(provider.get("chrome_profile_directory_default") or ""),
    ).strip()
    profile_name = os.environ.get(
        str(provider.get("chrome_profile_name_env") or ""),
        str(provider.get("chrome_profile_name_default") or ""),
    ).strip()
    return {
        "id": provider.get("id", ""),
        "nombre": provider.get("nombre", ""),
        "modalidad": provider.get("modalidad", "manual"),
        "channel": provider_channel(provider),
        "engine": provider.get("engine", provider.get("adaptador", "")),
        "adaptador": provider.get("adaptador", ""),
        "flow_type": provider.get("flow_type", ""),
        "output_format": provider.get("output_format", ""),
        "accion_principal": provider_action_label(provider),
        "url": provider.get("url", ""),
        "dominios": provider.get("dominios", []),
        "estado_config": provider.get("estado", ""),
        "chrome_profile_directory": profile_directory,
        "chrome_profile_name": profile_name,
    }
