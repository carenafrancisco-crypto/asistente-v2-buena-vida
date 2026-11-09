from __future__ import annotations

import argparse
import copy
import json
import math
import mimetypes
import os
import re
import subprocess
import sys
import tempfile
import threading
import time
import unicodedata
import urllib.error
import urllib.request
import webbrowser
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from catalog_store import (
    catalog_path_for_provider as catalog_path_for_provider_from_store,
    catalog_product_key as catalog_product_key_from_store,
    load_catalog_payload as load_catalog_payload_from_store,
    merge_catalog_with_freshness as merge_catalog_with_freshness_from_store,
    scrape_looks_truncated as scrape_looks_truncated_from_store,
)
from dashboard_state import (
    active_order_payload as active_order_payload_from_state,
    dashboard_snapshot as dashboard_snapshot_from_state,
    default_dashboard_session as default_dashboard_session_from_state,
    load_dashboard_session as load_dashboard_session_from_state,
    order_record_from_payload as order_record_from_payload_from_state,
    save_dashboard_session as save_dashboard_session_from_state,
)
from provider_registry import (
    default_providers_config as default_providers_config_from_registry,
    load_providers_config as load_providers_config_from_registry,
    provider_contract_config as provider_contract_config_from_registry,
    provider_for_supplier as provider_for_supplier_from_registry,
    provider_slug,
)
from boletas_store import (
    armar_vista as armar_vista_boleta,
    buscar_productos as buscar_productos_boleta,
    cargar_en_dux as cargar_boleta_en_dux,
    editar_renglon as editar_renglon_boleta,
    guardar_quien as guardar_quien_boleta,
    listar_pendientes as listar_boletas_pendientes,
)
import matcher_store
from matcher_store import (
    package_size_from_title,
    append_equivalence_journal as append_equivalence_journal_from_store,
    build_catalog_status_index as build_catalog_status_index_from_store,
    build_matcher_state as build_matcher_state_from_store,
    build_global_match_catalog as build_global_match_catalog_from_store,
    enrich_match_with_catalog_status as enrich_match_with_catalog_status_from_store,
    equivalences_lock as equivalences_lock_from_store,
    equivalence_detail_rows as equivalence_detail_rows_from_store,
    equivalence_record_fingerprint as equivalence_record_fingerprint_from_store,
    find_equivalence_record as find_equivalence_record_from_store,
    load_equivalences_db as load_equivalences_db_from_store,
    load_matcher_state as load_matcher_state_from_store,
    matcher_summary as matcher_summary_from_store,
    matcher_summary_for_order as matcher_summary_for_order_from_store,
    refresh_matcher as refresh_matcher_from_store,
    save_confirmed_equivalence as save_confirmed_equivalence_from_store,
    save_equivalences_db as save_equivalences_db_from_store,
    undo_confirmed_equivalence as undo_confirmed_equivalence_from_store,
    upsert_equivalence_record as upsert_equivalence_record_from_store,
)


ROOT = Path(__file__).resolve().parents[1]
STATIC_DIR = Path(__file__).resolve().parent / "static"
SCRIPTS_DIR = ROOT / "scripts"
PROVIDERS_CONFIG_PATH = ROOT / "datos" / "proveedores_config.json"
CURRENT_ORDER_PATH = ROOT / "datos" / "pedido_actual_asistente.json"
CURRENT_SESSION_PATH = ROOT / "datos" / "sesion_dashboard_asistente.json"
CENTRAL_CATALOG_PATH = ROOT / "datos" / "catalogo_buena_vida.json"
SERVER_RUNTIME_PATH = ROOT / "datos" / "server_runtime.json"
# Lo que Tati marca como comprado desde el recuadro del carrito (extension-resumen). Un renglon por compra.
PURCHASED_ORDERS_PATH = ROOT / "datos" / "pedidos_comprados.jsonl"
CATALOG_REFRESH_STATE_PATH = ROOT / "datos" / "estado_actualizacion_catalogos.json"
PEPINO_CATALOG_PATH = ROOT / "datos" / "catalogo_pepino_aprendido.json"
EQUIVALENCES_DB_PATH = ROOT / "datos" / "equivalencias_proveedores.json"
PEPINO_EQUIVALENCES_PATH = ROOT / "datos" / "equivalencias_pepino_sugeridas.json"
LEARNED_PACK_SIZES_PATH = ROOT / "datos" / "pack_sizes_aprendidos.jsonl"
SOMBRA_DECISIONES_PATH = ROOT / "datos" / "sombra_decisiones_pack_size.jsonl"
SOMBRA_MATCHEO_DIR = ROOT / "datos"
REJECTED_MATCHES_DIR = ROOT / "datos"
BATCH_MATCH_LOCK = threading.RLock()
CURRENT_PAYLOAD: dict | None = None
CURRENT_SESSION: dict | None = None
STATE_LOCK = threading.RLock()
CATALOG_LOCK = threading.RLock()
EQUIVALENCES_LOCK = threading.RLock()
PROVIDERS_LOCK = threading.RLock()
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from importar_catalogo_dux import import_items as import_dux_items, normalize_item as normalize_dux_item  # noqa: E402
from leer_pedido_excel import order_to_panel_text, parse_order  # noqa: E402


def load_local_env() -> None:
    for env_path in (ROOT / ".env", ROOT.parent / ".env"):
        if not env_path.exists():
            continue
        for raw_line in env_path.read_text(encoding="utf-8").splitlines():
            line = raw_line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            key = key.strip()
            value = value.strip().strip('"').strip("'")
            if key and key not in os.environ:
                os.environ[key] = value


load_local_env()


def config_value(name: str, default: str = "") -> str:
    return os.environ.get(name, default).strip()


def write_json_atomic(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp_path = path.with_suffix(path.suffix + ".tmp")
    temp_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    last_error: Exception | None = None
    for attempt in range(6):
        try:
            temp_path.replace(path)
            return
        except PermissionError as exc:
            last_error = exc
            time.sleep(0.15 * (attempt + 1))
    try:
        path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        try:
            temp_path.unlink(missing_ok=True)
        except Exception:
            pass
        return
    except Exception:
        if last_error is not None:
            raise last_error
        raise


def save_server_runtime(port: int, host: str = "127.0.0.1") -> None:
    write_json_atomic(
        SERVER_RUNTIME_PATH,
        {
            "ok": True,
            "host": host,
            "port": port,
            "base_url": f"http://{host}:{port}",
            "updated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        },
    )


def default_providers_config() -> dict:
    return default_providers_config_from_registry()


def load_providers_config() -> dict:
    with PROVIDERS_LOCK:
        return load_providers_config_from_registry(PROVIDERS_CONFIG_PATH)


def provider_for_supplier(supplier_name: str) -> dict:
    return provider_for_supplier_from_registry(supplier_name, load_providers_config())


def provider_contract_config(provider: dict) -> dict:
    return provider_contract_config_from_registry(provider)


def upgrade_contract_provider(payload: dict) -> dict:
    payload_copy = copy.deepcopy(payload)
    contract = payload_copy.get("contract")
    if not isinstance(contract, dict):
        return payload_copy
    provider_block = contract.get("proveedor")
    if not isinstance(provider_block, dict):
        return payload_copy
    supplier_name = str(provider_block.get("nombre_pedido") or provider_block.get("nombre") or "").strip()
    if not supplier_name:
        return payload_copy
    provider = provider_for_supplier(supplier_name)
    upgraded = {
        **provider_contract_config(provider),
        "nombre_pedido": supplier_name,
    }
    provider_block.update({key: value for key, value in upgraded.items() if value not in ("", [], None)})
    contract["proveedor"] = provider_block
    return payload_copy


def build_contract(order: dict, source_name: str) -> dict:
    supplier_name = str(order.get("proveedor") or "").strip()
    provider = provider_for_supplier(supplier_name)
    provider_config = provider_contract_config(provider)
    provider_id = str(provider_config.get("id") or provider_config.get("adaptador") or "")

    equivalence_lookup = load_equivalence_lookup(provider_id)
    items = []
    for index, item in enumerate(order.get("productos", []), start=1):
        quantity = item.get("cantidad_a_pedir", {})
        quantity_text = quantity.get("texto", "") if isinstance(quantity, dict) else str(quantity)
        quantity_value = quantity.get("numero") if isinstance(quantity, dict) else None
        quantity_unit = quantity.get("unidad", "") if isinstance(quantity, dict) else ""

        product_name = item.get("producto", "")
        internal_code = str(item.get("codigo") or item.get("sku_interno") or "").strip()
        contract_item = {
            "linea_id": str(index),
            "sku_interno": internal_code,
            "producto_interno": product_name,
            "cantidad": {
                "valor": quantity_value,
                "unidad": quantity_unit,
                "texto": quantity_text,
            },
            "stock_real": item.get("stock_real", ""),
            "observaciones": item.get("observaciones", ""),
        }
        match = find_equivalence(product_name, equivalence_lookup, internal_code)
        if match:
            contract_item["match_proveedor"] = match
        items.append(contract_item)

    return {
        "schema_version": "pedido_para_carga.v1",
        "origen": {
            "sistema": "app_local_excel",
            "archivo": source_name,
        },
        "pedido": {
            "id": source_name,
            "tipo": "actual",
            "sucursal": "",
            "fecha_generacion": order.get("fecha", ""),
        },
        "proveedor": {
            **provider_config,
            "nombre_pedido": supplier_name,
        },
        "items": items,
    }


def build_provider_match_queue(provider_name: str) -> dict:
    provider_name = str(provider_name or "").strip()
    if not provider_name:
        raise ValueError("Falta proveedor.")

    provider = provider_for_supplier(provider_name)
    provider_config = provider_contract_config(provider)
    provider_id = str(provider_config.get("id") or provider_config.get("adaptador") or provider_slug(provider_name) or "").strip()

    rows = equivalence_detail_rows_from_store(ROOT, provider_name, "", "")
    if not rows and provider_id and provider_id != provider_name:
        rows = equivalence_detail_rows_from_store(ROOT, provider_id, "", "")

    queue_rows = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        if str(row.get("estado") or "").strip().lower() == "descartado":
            continue
        if not any(
            str(row.get(field) or "").strip()
            for field in (
                "codigo_buena_vida",
                "producto_buena_vida",
                "producto_proveedor",
                "sku_proveedor",
                "product_id_proveedor",
                "busqueda_usable",
            )
        ):
            continue
        queue_rows.append(row)

    if not queue_rows:
        raise ValueError(f"No encontré equivalencias para {provider_name}.")

    timestamp = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")
    source_name = f"cola-proveedor-{provider_slug(provider_name) or provider_id or 'proveedor'}-{timestamp}"

    order = {
        "proveedor": provider_name,
        "fecha": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "contacto": "",
        "productos": [],
    }
    for row in queue_rows:
        search_term = str(
            row.get("busqueda_usable")
            or row.get("producto_proveedor")
            or row.get("producto_buena_vida")
            or ""
        ).strip()
        notes = [
            f"Match {str(row.get('estado') or '').strip() or 'pendiente'}",
            f"Confianza {row.get('confianza', 0)}",
        ]
        if search_term:
            notes.insert(0, f"Busqueda sugerida: {search_term}")
        if row.get("url_proveedor"):
            notes.append("URL guardada en el matcheador")

        order["productos"].append(
            {
                "codigo": str(row.get("codigo_buena_vida") or "").strip(),
                "sku_interno": str(row.get("codigo_buena_vida") or "").strip(),
                "producto": str(row.get("producto_buena_vida") or "").strip(),
                "cantidad_a_pedir": {"valor": 1, "unidad": "u", "texto": "1"},
                "stock_real": "",
                "observaciones": " | ".join(part for part in notes if part),
            }
        )

    contract = build_contract(order, source_name=source_name)
    contract["origen"]["sistema"] = "matcheador"
    contract["origen"]["archivo"] = source_name
    contract["pedido"]["tipo"] = "cola_proveedor"
    contract["pedido"]["id"] = source_name

    response = {
        "ok": True,
        "order": order,
        "contract": contract,
        "panel_text": order_to_panel_text(order),
        "summary": {
            "proveedor": provider_name,
            "fecha": order.get("fecha", ""),
            "contacto": "",
            "productos": len(order.get("productos", [])),
            "adaptador": contract["proveedor"]["adaptador"],
            "modalidad": contract["proveedor"]["modalidad"],
            "tipo": "cola_proveedor",
        },
    }
    return enrich_payload_with_matches(response)


def default_dashboard_session() -> dict:
    return default_dashboard_session_from_state()


def order_record_from_payload(payload: dict) -> dict:
    return order_record_from_payload_from_state(payload)


def load_dashboard_session() -> dict:
    global CURRENT_SESSION
    with STATE_LOCK:
        if CURRENT_SESSION is None:
            CURRENT_SESSION = load_dashboard_session_from_state(CURRENT_SESSION_PATH, CURRENT_ORDER_PATH)
        return CURRENT_SESSION


def save_dashboard_session(session: dict) -> dict:
    global CURRENT_SESSION, CURRENT_PAYLOAD
    with STATE_LOCK:
        CURRENT_SESSION, CURRENT_PAYLOAD = save_dashboard_session_from_state(
            session,
            CURRENT_SESSION_PATH,
            CURRENT_ORDER_PATH,
            write_json_atomic,
        )
        return CURRENT_SESSION


def active_order_payload(session: dict, order_id: str = "") -> dict | None:
    return active_order_payload_from_state(session, enrich_payload_with_matches, order_id)


def catalog_path_for_provider(provider_id: str) -> Path:
    return catalog_path_for_provider_from_store(ROOT, provider_id)


def load_central_catalog_payload() -> dict:
    with CATALOG_LOCK:
        if CENTRAL_CATALOG_PATH.exists():
            try:
                payload = json.loads(CENTRAL_CATALOG_PATH.read_text(encoding="utf-8"))
                if isinstance(payload, dict):
                    payload.setdefault("ok", True)
                    payload.setdefault("proveedor", "BUENA VIDA")
                    payload.setdefault("productos", [])
                    payload["cantidad"] = len(payload.get("productos", []))
                    return payload
            except json.JSONDecodeError:
                pass
    return {"ok": True, "proveedor": "BUENA VIDA", "cantidad": 0, "productos": []}


def save_central_catalog_payload(payload: dict) -> None:
    write_json_atomic(CENTRAL_CATALOG_PATH, payload)


def refresh_central_catalog_from_dux() -> dict:
    token = os.environ.get("DUX_TOKEN", "").strip()
    if not token:
        raise ValueError("Falta DUX_TOKEN en el .env o en las variables de entorno. El archivo .env existe, pero no tiene esa clave.")

    raw_items = import_dux_items(token)
    products = []
    for raw_item in raw_items:
        normalized = normalize_dux_item(raw_item)
        if normalized:
            products.append(normalized)

    payload = {
        "ok": True,
        "origen": "dux_api",
        "proveedor": "BUENA VIDA",
        "actualizado_en": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "cantidad": len(products),
        "productos": products,
    }
    save_central_catalog_payload(payload)
    return payload


def dashboard_analysis_summary(session: dict) -> dict:
    selected = []
    missing_catalog = []
    ready_catalog = []
    selected_providers = set()
    for record in session.get("orders", []):
        if not isinstance(record, dict) or not record.get("analysis_requested"):
            continue
        meta = record.get("meta", {}) if isinstance(record.get("meta"), dict) else {}
        provider_id = str(meta.get("proveedor_id") or "")
        provider_name = str(meta.get("proveedor") or provider_id or "Proveedor")
        selected.append({
            "order_id": record.get("order_id", ""),
            "proveedor": provider_name,
            "proveedor_id": provider_id,
            "productos": meta.get("productos", 0),
        })
        if provider_id:
            selected_providers.add(provider_id)
        catalog = load_catalog_payload(provider_id or "pepino")
        item = {
            "proveedor": provider_name,
            "proveedor_id": provider_id,
            "catalogo_productos": len(catalog.get("productos", [])),
        }
        if item["catalogo_productos"] > 0:
            ready_catalog.append(item)
        else:
            missing_catalog.append(item)

    return {
        "selected_orders": selected,
        "selected_providers": sorted(selected_providers),
        "catalog_ready": ready_catalog,
        "catalog_missing": missing_catalog,
        "can_compare_prices": len(ready_catalog) >= 2,
        "summary": (
            "Listo para comparar precios entre proveedores seleccionados."
            if len(ready_catalog) >= 2
            else "Hace falta relevar al menos dos catalogos de proveedores seleccionados para comparar precios."
        ),
    }


def dashboard_snapshot() -> dict:
    snapshot = dashboard_snapshot_from_state(
        load_dashboard_session(),
        enrich_payload_with_matches,
        lambda provider_id="pepino": load_catalog_payload(provider_id),
        load_providers_config(),
    )
    snapshot["matcher"] = matcher_summary_from_store(load_matcher_state_from_store(ROOT))
    snapshot["catalog_refresh"] = load_catalog_refresh_state()
    return snapshot


def catalog_refresh_method(provider: dict) -> str:
    engine = str(provider.get("engine") or "").strip().lower()
    if engine in {"odoo", "woocommerce", "woocommerce_flatsome", "php_custom", "php_api_custom"}:
        return "automatico_asistido"
    if engine in {"php_api_custom_angular"}:
        return "hibrido_login"
    return "manual"


def catalog_refresh_row(provider: dict) -> dict:
    config = provider_contract_config(provider)
    provider_id = str(config.get("id") or provider.get("id") or "").strip()
    catalog = load_catalog_payload(provider_id or "pepino")
    count = len(catalog.get("productos", []))
    updated_at = str(catalog.get("actualizado_en") or "")
    requires_login = bool(provider.get("requiere_login"))
    method = catalog_refresh_method(provider)
    status = "listo"
    message = "Listo para actualizar desde la tienda."
    human_action = False
    login_hint = False

    if method == "manual":
        status = "requiere_mano_humana"
        message = "Este proveedor todavía necesita un flujo manual o un adaptador nuevo."
        human_action = True
    elif requires_login:
        login_hint = True
        message = (
            f"{config.get('nombre') or provider_id} usa sesion del navegador. "
            "Abri la tienda con la sesion iniciada y ejecuta la actualizacion desde el panel."
        )
        if count > 0:
            status = "catalogo_disponible"
        else:
            status = "listo_con_sesion"
    elif count > 0:
        status = "catalogo_disponible"
        message = "Ya hay catálogo guardado. Se puede refrescar cuando quieras."

    return {
        "provider_id": provider_id,
        "provider_name": str(config.get("nombre") or provider.get("nombre") or provider_id),
        "engine": str(config.get("engine") or provider.get("engine") or ""),
        "url": str(config.get("url") or provider.get("url") or ""),
        "chrome_profile_directory": str(config.get("chrome_profile_directory") or ""),
        "requires_login": requires_login,
        "login_hint": login_hint,
        "method": method,
        "catalog_count": count,
        "updated_at": updated_at,
        "status": status,
        "message": message,
        "requires_human_action": human_action,
    }


def build_catalog_refresh_state() -> dict:
    providers = [
        provider for provider in load_providers_config().get("proveedores", [])
        if isinstance(provider, dict) and str(provider.get("estado") or "activo").strip().lower() == "activo"
    ]
    rows = [catalog_refresh_row(provider) for provider in providers]
    ok_rows = [row for row in rows if row.get("status") in {"listo", "listo_con_sesion", "catalogo_disponible"}]
    blocked_rows = [row for row in rows if row.get("requires_human_action")]
    summary = (
        "Todos los proveedores activos quedaron listos para avanzar."
        if not blocked_rows
        else f"{len(ok_rows)} proveedor(es) listos y {len(blocked_rows)} con intervención humana pendiente."
    )
    return {
        "ok": True,
        "updated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "summary": summary,
        "all_ready": not blocked_rows,
        "providers": rows,
    }


def load_catalog_refresh_state() -> dict:
    payload = build_catalog_refresh_state()
    write_json_atomic(CATALOG_REFRESH_STATE_PATH, payload)
    return payload


def refresh_catalog_refresh_state() -> dict:
    payload = build_catalog_refresh_state()
    write_json_atomic(CATALOG_REFRESH_STATE_PATH, payload)
    return payload


def normalize_text(value: str) -> str:
    value = repair_mojibake_text(value)
    value = unicodedata.normalize("NFD", str(value or ""))
    value = "".join(char for char in value if unicodedata.category(char) != "Mn").lower()
    value = re.sub(r"[^a-z0-9\s]", " ", value)
    return re.sub(r"\s+", " ", value).strip()


# Prefijos cortos que aparecen pegados a la siguiente palabra con espacio o guion.
# Se usa SOLO para tokenizado de matcheo (token_set / ordered_tokens), NO para keys
# persistentes (normalize_product_key / equivalence_record_key) para no invalidar
# equivalencias confirmadas viejas.
_MATCHING_HYPHEN_PREFIX_RE = re.compile(
    r"\b(pre|semi|anti|post|super|ultra|mini|multi|micro|sub|extra|inter|mono|poli)[\s\-]+([a-z]{3,})"
)


def _normalize_for_matching(value: str) -> str:
    """Como normalize_text, pero antes de remover simbolos colapsa prefijos cortos.
    Asi 'PRE-MEZCLA' -> 'premezcla' (1 token) en vez de 'pre mezcla' (2 tokens).
    USAR SOLO para tokenizado de matcheo, no para keys persistentes.
    """
    value = repair_mojibake_text(value)
    value = unicodedata.normalize("NFD", str(value or ""))
    value = "".join(char for char in value if unicodedata.category(char) != "Mn").lower()
    value = _MATCHING_HYPHEN_PREFIX_RE.sub(lambda m: m.group(1) + m.group(2), value)
    value = re.sub(r"[^a-z0-9\s]", " ", value)
    return re.sub(r"\s+", " ", value).strip()


def repair_mojibake_text(value: str) -> str:
    text = str(value or "")
    if "Ã" not in text and "Â" not in text:
        return text
    try:
        return text.encode("latin1").decode("utf-8")
    except UnicodeError:
        return text

def normalize_product_key(value: str) -> str:
    text = normalize_text(value)
    text = re.sub(r"\bx\s*100\s*g\b", " ", text)
    text = re.sub(r"\b100\s*g\b", " ", text)
    text = re.sub(r"\b1\s*k\b", "1kg", text)
    return re.sub(r"\s+", " ", text).strip()


def provider_key(value: str) -> str:
    return normalize_text(value).replace(" ", "").replace("-", "").replace("_", "")


PROVIDER_KEY_ALIASES = {
    "bensor": "bensordistribuidora",
}


def resolve_provider_key(value: str) -> str:
    key = provider_key(value)
    return PROVIDER_KEY_ALIASES.get(key, key)


def sanitize_search_hint(*values: str) -> str:
    garbage = {"", "-", "x", "×", "*", "none", "null"}
    for value in values:
        text = str(value or "").strip()
        if normalize_text(text) not in garbage:
            return text
    return ""


def equivalence_record_key(provider: str, code: str, product: str) -> str:
    provider = resolve_provider_key(provider)
    if code:
        return f"{provider}:codigo:{normalize_text(code)}"
    return f"{provider}:producto:{normalize_product_key(product)}"


def match_from_stable_record(item: dict) -> dict:
    estado = item.get("estado", "")
    return {
        "estado": estado,
        "confianza": item.get("confianza", 0),
        "requiere_revision": bool(item.get("requiere_revision", estado != "sugerido_alto")),
        "busqueda_usable": sanitize_search_hint(
            item.get("busqueda_usable", ""),
            item.get("sku_proveedor", ""),
            item.get("producto_proveedor", ""),
        ),
        "product_id": item.get("product_id_proveedor", ""),
        "sku": item.get("sku_proveedor", ""),
        "nombre": item.get("producto_proveedor", ""),
        "descripcion": item.get("descripcion_proveedor", ""),
        "url": item.get("url_proveedor", ""),
        "precio": item.get("precio_referencia", ""),
        "package_size": item.get("package_size") if isinstance(item.get("package_size"), dict) else None,
        "producto_buena_vida": item.get("producto_buena_vida", ""),
        "codigo_buena_vida": item.get("codigo_buena_vida", ""),
        "origen": "equivalencias_proveedores",
    }


def add_lookup_entry(lookup: dict[str, dict], product: str, code: str, match: dict) -> None:
    # Una sola regla para los dos: la de matcher_store (una confirmada no la pisa una sugerida).
    matcher_store.add_lookup_entry(lookup, product, code, match)


def token_set(value: str) -> set[str]:
    stop_words = {
        "x",
        "de",
        "del",
        "la",
        "el",
        "los",
        "las",
        "con",
        "sin",
        "y",
        "en",
        "un",
        "una",
        "kg",
        "g",
        "gr",
        "grs",
        "ml",
        "cc",
        "lt",
        "l",
        "u",
        "un",
        "pack",
        "sabor",
        "rellena",
        "rellenas",
        "mila",
        "milas",
        "vegetariana",
        "vegetarianas",
        "unidades",
        "unidad",
    }
    return {token for token in _normalize_for_matching(value).split() if len(token) > 1 and token not in stop_words}


def ordered_tokens(value: str) -> list[str]:
    stop_words = {
        "x",
        "de",
        "del",
        "la",
        "el",
        "los",
        "las",
        "con",
        "sin",
        "y",
        "en",
        "un",
        "una",
        "kg",
        "g",
        "gr",
        "grs",
        "ml",
        "cc",
        "lt",
        "l",
        "u",
        "un",
        "pack",
        "sabor",
        "rellena",
        "rellenas",
        "mila",
        "milas",
        "vegetariana",
        "vegetarianas",
        "unidades",
        "unidad",
    }
    return [
        token
        for token in _normalize_for_matching(value).split()
        if len(token) > 1 and token not in stop_words and not token.isdigit()
    ]


def likely_brand_tokens(value: str) -> list[str]:
    tokens = ordered_tokens(value)
    if not tokens:
        return []
    if len(tokens) >= 2 and len(tokens[0]) <= 3:
        return tokens[:2]
    return tokens[:1]


VARIANT_TOKENS = {
    "aceite",
    "almendras",
    "amargo",
    "azucar",
    "blanco",
    "cacao",
    "chocolate",
    "coco",
    "cremosa",
    "dulce",
    "extra",
    "gluten",
    "integral",
    "leche",
    "mani",
    "miel",
    "negro",
    "oliva",
    "organico",
    "organica",
    "oregano",
    "pasas",
    "sal",
    "salado",
    "semillas",
    "solida",
    "tostado",
    "uva",
    "vegano",
    "virgen",
}


CRITICAL_VARIANT_TOKENS = {
    "amargo",
    "azucar",
    "blanco",
    "cacao",
    "chocolate",
    "cremosa",
    "extra",
    "gluten",
    "integral",
    "leche",
    "negro",
    "oliva",
    "organico",
    "organica",
    "salado",
    "solida",
    "tostado",
    "vegano",
    "virgen",
}


def critical_variant_match(source_name: str, candidate_name: str) -> bool:
    source_tokens = token_set(source_name)
    candidate_tokens = token_set(candidate_name)
    required = {token for token in source_tokens if token in CRITICAL_VARIANT_TOKENS}
    return not required or required.issubset(candidate_tokens)


def same_variant_family(current_name: str, candidate_name: str) -> bool:
    """Avoid comparing a loaded product with a cheaper but different variant."""
    current_tokens = token_set(current_name)
    candidate_tokens = token_set(candidate_name)
    if not current_tokens or not candidate_tokens:
        return False

    # If the current product has a defining modifier, alternatives must keep it.
    required = {token for token in current_tokens if token in VARIANT_TOKENS}
    if required and not required.issubset(candidate_tokens):
        return False

    # Very short products like "pasas" are too broad; require enough overlap too.
    overlap_ratio = len(current_tokens & candidate_tokens) / max(1, len(current_tokens))
    return overlap_ratio >= 0.5


def normalize_unit(unit: str) -> str:
    value = normalize_text(unit)
    if value in {"kg", "kgs", "kilo", "kilos"}:
        return "kg"
    if value in {"g", "gr", "grs", "gramo", "gramos"}:
        return "g"
    if value in {"l", "lt", "lts", "litro", "litros"}:
        return "l"
    if value in {"ml", "cc"}:
        return "ml"
    if value in {"u", "un", "uni", "unidad", "unidades"}:
        return "u"
    return ""


def to_base_amount(value: float, unit: str) -> dict | None:
    if unit == "kg":
        return {"value": value, "family": "peso"}
    if unit == "g":
        return {"value": value / 1000, "family": "peso"}
    if unit == "l":
        return {"value": value, "family": "volumen"}
    if unit == "ml":
        return {"value": value / 1000, "family": "volumen"}
    if unit == "u":
        return {"value": value, "family": "unidad"}
    return None


def requested_quantity(raw: str) -> dict | None:
    match = re.search(r"([0-9]+(?:[,.][0-9]+)?)\s*([a-zA-Z]*)", str(raw or "").lower())
    if not match:
        return None
    return {
        "value": float(match.group(1).replace(",", ".")),
        "unit": normalize_unit(match.group(2) or ""),
        "text": str(raw or "").strip(),
    }


def parse_price(value) -> float | None:
    if isinstance(value, int | float):
        return float(value)
    cleaned = re.sub(r"[^0-9,.-]", "", str(value or ""))
    if not cleaned:
        return None
    if "," in cleaned and "." in cleaned:
        cleaned = cleaned.replace(".", "").replace(",", ".")
    else:
        cleaned = cleaned.replace(",", ".")
    try:
        return float(cleaned)
    except ValueError:
        return None


def candidate_score(product: str, candidate: dict) -> float:
    wanted = token_set(product)
    name = repair_mojibake_text(candidate.get("nombre", ""))
    sku = str(candidate.get("sku", ""))
    candidate_tokens = token_set(name)
    if not wanted or not candidate_tokens:
        return 0

    brand_tokens = likely_brand_tokens(product)
    if brand_tokens and not set(brand_tokens).issubset(candidate_tokens):
        return 0

    overlap = len(wanted & candidate_tokens)
    recall = overlap / max(1, len(wanted))
    precision = overlap / max(1, len(candidate_tokens))
    score = recall * 0.72 + precision * 0.18
    if normalize_text(product) in normalize_text(name):
        score += 0.45
    if sku and normalize_text(sku) in normalize_text(product):
        score += 0.35
    return round(min(score, 1.0), 4)


def catalog_candidates(product: str, limit: int = 25, provider_id: str = "pepino") -> list[dict]:
    catalog = load_catalog_payload(provider_id).get("productos", [])
    scored = []
    for candidate in catalog:
        if not isinstance(candidate, dict):
            continue
        score = candidate_score(product, candidate)
        if score <= 0:
            continue
        scored.append(
            {
                "score_local": score,
                "sku": candidate.get("sku", ""),
                "product_id": candidate.get("product_id", ""),
                "nombre": repair_mojibake_text(candidate.get("nombre", "")),
                "descripcion": repair_mojibake_text(candidate.get("descripcion", "")),
                "precio": candidate.get("precio", ""),
                "url": candidate.get("url", ""),
                "package_size": package_size_from_title(str(candidate.get("nombre", ""))),
            }
        )
    return sorted(scored, key=lambda item: item["score_local"], reverse=True)[:limit]


def ai_settings() -> dict:
    provider = os.environ.get("AI_PROVIDER", "").strip().lower()
    if not provider:
        if os.environ.get("DEEPSEEK_API_KEY"):
            provider = "deepseek"
        elif os.environ.get("OPENROUTER_API_KEY"):
            provider = "openrouter"
        elif os.environ.get("GROQ_API_KEY"):
            provider = "groq"

    if provider == "deepseek":
        return {
            "provider": provider,
            "api_key": os.environ.get("DEEPSEEK_API_KEY", ""),
            "model": os.environ.get("DEEPSEEK_MODEL") or os.environ.get("AI_MODEL", "deepseek-chat"),
            "url": "https://api.deepseek.com/v1/chat/completions",
        }
    if provider == "openrouter":
        return {
            "provider": provider,
            "api_key": os.environ.get("OPENROUTER_API_KEY", ""),
            "model": os.environ.get("OPENROUTER_MODEL") or os.environ.get("AI_MODEL", "openai/gpt-oss-120b:free"),
            "url": "https://openrouter.ai/api/v1/chat/completions",
        }
    if provider == "groq":
        return {
            "provider": provider,
            "api_key": os.environ.get("GROQ_API_KEY", ""),
            "model": os.environ.get("GROQ_MODEL") or os.environ.get("AI_MODEL", ""),
            "url": "https://api.groq.com/openai/v1/chat/completions",
        }
    return {"provider": "", "api_key": "", "model": "", "url": ""}


def call_chat_completion(messages: list[dict]) -> dict:
    settings = ai_settings()
    if not settings["provider"] or not settings["api_key"] or not settings["model"]:
        return {
            "ok": False,
            "configured": False,
            "error": "Configurar AI_PROVIDER, API key y modelo en .env para usar IA.",
            "settings": {"provider": settings["provider"], "model": settings["model"]},
        }

    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {settings['api_key']}",
    }
    if settings["provider"] == "openrouter":
        headers["HTTP-Referer"] = "http://127.0.0.1:8765"
        headers["X-Title"] = "Buena Vida Asistente"

    models = [settings["model"]]
    if settings["provider"] == "openrouter":
        fallback_models = [
            "google/gemma-4-31b-it:free",
            "openai/gpt-oss-120b:free",
            "meta-llama/llama-3.3-70b-instruct:free",
        ]
        for model in fallback_models:
            if model not in models:
                models.append(model)

    errors = []
    payload = None
    selected_model = settings["model"]
    for model in models:
        body = json.dumps({"model": model, "messages": messages, "temperature": 0.1}).encode("utf-8")
        request = urllib.request.Request(settings["url"], data=body, headers=headers, method="POST")
        try:
            with urllib.request.urlopen(request, timeout=45) as response:
                payload = json.loads(response.read().decode("utf-8"))
            selected_model = model
            break
        except urllib.error.HTTPError as exc:
            details = exc.read().decode("utf-8", errors="replace")
            errors.append(f"{model}: HTTP {exc.code}: {details[:250]}")
            if exc.code not in (429, 500, 502, 503, 504):
                break
        except Exception as exc:  # noqa: BLE001
            errors.append(f"{model}: {exc}")
            break

    if payload is None:
        return {"ok": False, "configured": True, "error": " | ".join(errors)}

    content = payload.get("choices", [{}])[0].get("message", {}).get("content", "{}")
    try:
        parsed = json.loads(content)
    except json.JSONDecodeError:
        start = content.find("{")
        end = content.rfind("}")
        if start >= 0 and end > start:
            try:
                parsed = json.loads(content[start : end + 1])
            except json.JSONDecodeError:
                parsed = {"raw": content}
        else:
            parsed = {"raw": content}
    return {
        "ok": True,
        "configured": True,
        "provider": settings["provider"],
        "model": selected_model,
        "fallbacks_probados": models[: models.index(selected_model) + 1] if selected_model in models else models,
        "suggestion": parsed,
    }


def suggest_with_ai(item: dict, candidates: list[dict], examples: list[dict] | None = None) -> dict:
    compact_candidates = candidates[:18]
    messages = [
        {
            "role": "system",
            "content": (
                "Sos un asistente para matchear productos de una dietetica con catalogos de proveedores. "
                "No confirmes compras. Elegi el mejor candidato o marca sin_match. "
                "Respeta que packs grandes pueden ser equivalentes si el pedido pide varias unidades o varios kilos. "
                "Si hay precedentes_de_decision, son decisiones reales de la dueña del negocio para productos "
                "parecidos: 'aceptado' marca un cambio de presentacion que ella confirmo, 'rechazado' uno que "
                "rechazo. Usalos de guia sobre que tan grande un cambio de presentacion tolera, no los copies ciegamente. "
                "Responde solo JSON con: sku, product_id, nombre, confianza 0..1, motivo, cantidad_revision."
            ),
        },
        {
            "role": "user",
            "content": json.dumps(
                {
                    "producto_buena_vida": item.get("producto", ""),
                    "codigo_buena_vida": item.get("codigo", ""),
                    "cantidad_pedida": item.get("cantidad", ""),
                    "candidatos_proveedor": compact_candidates,
                    **({"precedentes_de_decision": examples} if examples else {}),
                },
                ensure_ascii=False,
            ),
        },
    ]
    return call_chat_completion(messages)


def catalog_product_by_match(match: dict) -> dict | None:
    catalog = load_catalog_payload().get("productos", [])
    wanted_sku = normalize_text(str(match.get("sku", "")))
    wanted_product_id = normalize_text(str(match.get("product_id", "")))
    wanted_name = normalize_text(str(match.get("nombre", "")))
    wanted_url = str(match.get("url", "")).split("?", 1)[0]
    for product in catalog:
        if not isinstance(product, dict):
            continue
        if wanted_sku and normalize_text(str(product.get("sku", ""))) == wanted_sku:
            return product
        if wanted_product_id and normalize_text(str(product.get("product_id", ""))) == wanted_product_id:
            return product
        if wanted_url and str(product.get("url", "")).split("?", 1)[0] == wanted_url:
            return product
        if wanted_name and normalize_text(str(product.get("nombre", ""))) == wanted_name:
            return product
    return None


def _candidate_lookup_key(name: str) -> str:
    return normalize_text(str(name or ""))


def _append_jsonl(path: Path, record: dict) -> None:
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as fp:
            fp.write(json.dumps(record, ensure_ascii=False) + "\n")
    except OSError as exc:
        print(f"[learn] no pude escribir {path}: {exc}")


def lookup_learned_pack_size(candidate_nombre: str) -> dict | None:
    """Capa 0 distillation: pack_size aprendido previamente para este producto.

    Recorre el JSONL completo, queda con el ULTIMO match (mas reciente).
    Costo: O(n) lineas. Para n<10k es <50ms. Si crece, indexar.
    """
    if not LEARNED_PACK_SIZES_PATH.exists():
        return None
    key = _candidate_lookup_key(candidate_nombre)
    if not key:
        return None
    latest = None
    try:
        with LEARNED_PACK_SIZES_PATH.open("r", encoding="utf-8") as fp:
            for line in fp:
                try:
                    rec = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if rec.get("candidate_key") == key or _candidate_lookup_key(rec.get("candidate_nombre", "")) == key:
                    latest = rec
    except OSError as exc:
        print(f"[learn] no pude leer {LEARNED_PACK_SIZES_PATH}: {exc}")
        return None
    return latest


def persist_learned_pack_size(
    candidate_nombre: str,
    package: dict,
    source: str,
    confidence: float,
    extra: dict | None = None,
) -> None:
    if not candidate_nombre or not isinstance(package, dict) or not package.get("value"):
        return
    record = {
        "candidate_nombre": candidate_nombre,
        "candidate_key": _candidate_lookup_key(candidate_nombre),
        "package": package,
        "source": source,
        "confidence": confidence,
        "ts": datetime.now(timezone.utc).isoformat(),
    }
    if extra:
        record["extra"] = extra
    _append_jsonl(LEARNED_PACK_SIZES_PATH, record)


def append_sombra_decision(record: dict) -> None:
    payload = {**record, "ts": datetime.now(timezone.utc).isoformat()}
    _append_jsonl(SOMBRA_DECISIONES_PATH, payload)


def _clamp_units(units: int, stock_max: int | None) -> int:
    units_int = max(1, int(units))
    if stock_max and units_int > int(stock_max):
        units_int = max(1, int(stock_max))
    return units_int


TOPE_DE_GASTO = 2_000_000


def gasto_excesivo(total: float | None) -> dict | None:
    """Criterio C-004... no, C-011 de Tati: "generalmente si un pedido sale arriba de 1
    millon es un exceso, hay que ver si no esta mal cargado algo". Su ejemplo: faltaban 7
    cubanitos y se cargaron 7 CAJAS de 10, porque la web no aclaraba que el precio era por
    caja. No frena nada: avisa para que ella mire antes de comprar.
    """
    if total is None:
        return None
    try:
        total = float(total)
    except (TypeError, ValueError):
        return None
    if total <= TOPE_DE_GASTO:
        return None
    return {
        "total": total,
        "tope": TOPE_DE_GASTO,
        "motivo": (
            f"El carrito da ${total:,.0f} y arriba de ${TOPE_DE_GASTO:,.0f} suele haber algo "
            "mal cargado: casi siempre una cantidad que se leyo como cajas en vez de unidades. "
            "Reviselo antes de comprar."
        ).replace(",", "."),
    }


def unidades_a_comprar(cantidad_pedida: float, tamano_pack: float) -> int:
    """Cuantos packs hay que poner en el carrito.

    Criterio C-004 de Tati: "redondea siempre hacia el peso que este mas cercano".
    Antes esto era ceil() y compraba de mas: 35 kg de avena en bolsas de 30 daban 2 bolsas
    (60 kg) cuando va 1. Medido el 2026-09-14 sobre 4 pedidos reales: cambiaba 2 lineas,
    las dos comprando de mas.

    En el empate (2,5 bolsas) se redondea para arriba: quedarse corto deja a Tati sin
    mercaderia esa semana, pasarse un poco solo ocupa deposito.
    """
    if tamano_pack <= 0:
        return 1
    return max(1, math.floor((cantidad_pedida / float(tamano_pack)) + 0.5))


def _compute_units_from_pack(requested: dict, package: dict, stock_max: int | None) -> dict | None:
    if not requested or not package or not package.get("value"):
        return None
    # Si el pedido no trae unidad ("14" pelado) y el pack es por unidades, asumi unidades sueltas.
    if not requested.get("unit") and package.get("family") == "unidad":
        requested_base = {"value": float(requested["value"]), "unit": "u", "family": "unidad"}
    elif requested.get("unit"):
        requested_base = to_base_amount(requested["value"], requested["unit"])
    else:
        return None
    if not requested_base or requested_base["family"] != package.get("family"):
        return None
    units = unidades_a_comprar(requested_base["value"], float(package["value"]))
    units = _clamp_units(units, stock_max)
    covered = units * float(package["value"])
    excedente = covered - requested_base["value"]
    return {
        "units": units,
        "covered": covered,
        "excedente": excedente,
        "requested_base": requested_base,
    }


def decide_purchase_units(
    item_producto: str,
    item_cantidad: str,
    candidate_nombre: str,
    stock_max: int | None = None,
) -> dict:
    """Decide cuantos packs comprar. 3 capas distillation Fase 1.2.

    Capa 0: regla aprendida (pack_size persistido en sesiones anteriores)
    Capa 1: heuristica local (package_size_from_title)
    Capa 2: IA DeepSeek/openrouter

    Cualquier decision con confidence>=0.85 persiste como regla aprendida
    (auto-evolucion: futuras consultas mismos productos resuelven en capa 0).
    Todas las decisiones se loggean en sombra_decisiones_pack_size.jsonl.
    """
    requested = requested_quantity(item_cantidad)
    input_snapshot = {
        "item_producto": item_producto,
        "item_cantidad": item_cantidad,
        "candidate_nombre": candidate_nombre,
        "stock_max": stock_max,
    }

    # Capa 0: regla aprendida
    learned = lookup_learned_pack_size(candidate_nombre)
    if learned and isinstance(learned.get("package"), dict):
        computed = _compute_units_from_pack(requested, learned["package"], stock_max)
        if computed:
            result = {
                "units_to_buy": computed["units"],
                "source": "learned_rule",
                "reasoning": (
                    f"Regla aprendida pack={learned['package'].get('value')} {learned['package'].get('family')}. "
                    f"ceil({computed['requested_base']['value']:g}/{learned['package']['value']:g}) = {computed['units']}."
                ),
                "confidence": float(learned.get("confidence", 0.95)),
                "package_detected": learned["package"],
                "requested_parsed": requested,
                "learned_origin": learned.get("source"),
                "learned_ts": learned.get("ts"),
            }
            append_sombra_decision({"input": input_snapshot, "output": result})
            return result

    # Capa 1: heuristica local
    package = package_size_from_title(candidate_nombre)
    if package:
        computed = _compute_units_from_pack(requested, package, stock_max)
        if computed:
            result = {
                "units_to_buy": computed["units"],
                "source": "local_rule",
                "reasoning": (
                    f"Pedido {requested['value']:g} {requested['unit']}, "
                    f"pack x{package['value']:g} ({package.get('kind') or package.get('family')}). "
                    f"ceil({computed['requested_base']['value']:g}/{package['value']:g}) = {computed['units']}."
                    + (f" Sobra {computed['excedente']:g}." if computed["excedente"] > 0 else "")
                ),
                "confidence": 0.93,
                "package_detected": package,
                "requested_parsed": requested,
            }
            persist_learned_pack_size(candidate_nombre, package, "local_rule", 0.93)
            append_sombra_decision({"input": input_snapshot, "output": result})
            return result

    # Capa 2: IA
    settings = ai_settings()
    if not settings["provider"] or not settings["api_key"]:
        fallback_units = int(requested["value"]) if requested and requested.get("value") else 1
        fallback_units = _clamp_units(fallback_units, stock_max)
        result = {
            "units_to_buy": fallback_units,
            "source": "fallback_raw",
            "reasoning": "Heuristica no resolvio y no hay IA configurada. Cargo cantidad pedida literal.",
            "confidence": 0.3,
            "package_detected": package,
            "requested_parsed": requested,
        }
        append_sombra_decision({"input": input_snapshot, "output": result})
        return result

    prompt_system = (
        "Sos un asistente que decide cuantos PACKS (unidades de venta del proveedor) sumar al carrito. "
        "Respondes SOLO con JSON valido, sin texto extra."
    )
    prompt_user = json.dumps(
        {
            "definiciones": {
                "cantidad_pedida": "Lo que necesita el cliente. Puede ser en unidades sueltas, kg, g, l o ml.",
                "pack_size": "Cuantas unidades del cliente trae UN pack del proveedor. Si el nombre dice '10U' o 'pack 6' o 'caja 12', pack_size es ese numero. Si NO lo dice explicito, pack_size=1.",
                "packs_a_comprar": "ESTO ES LO QUE TENES QUE DEVOLVER. Es cuantos packs hay que CLICKEAR en el carrito. = redondear(cantidad_pedida / pack_size) AL MAS CERCANO, no siempre arriba. En el empate (2.5) redondea arriba. Minimo 1.",
            },
            "ejemplos": [
                {"pedido": "14 unidades", "candidato": "BARRAS - 10U", "razonamiento": "pack_size=10, 14/10=1.4, lo mas cercano es 1", "packs_a_comprar": 1},
                {"pedido": "35 kg", "candidato": "AVENA x 30KG", "razonamiento": "pack_size=30, 35/30=1.17, lo mas cercano es 1. Dos bolsas serian 60kg, el doble de lo pedido", "packs_a_comprar": 1},
                {"pedido": "2.5 kg", "candidato": "ARROZ x 1KG", "razonamiento": "2.5/1=2.5, empate: se redondea arriba para no quedarse corto", "packs_a_comprar": 3},
                {"pedido": "5 kg", "candidato": "ARROZ x 1KG", "razonamiento": "pack_size=1 (no dice multi-pack), 5kg/1kg=5", "packs_a_comprar": 5},
                {"pedido": "3 unidades", "candidato": "GALLETITAS 200G", "razonamiento": "pack_size=1 (200g es peso unitario, NO multi-pack), 3/1=3", "packs_a_comprar": 3},
                {"pedido": "5 kg", "candidato": "CHIA 1KG X 5U", "razonamiento": "pack_size=5 (5 unidades de 1kg = 5kg), 5kg/5kg=1", "packs_a_comprar": 1},
            ],
            "reglas": [
                "REGLA 1: SOLO extraes pack_size del nombre real del candidato. NUNCA inventes.",
                "REGLA 2: Si el nombre NO dice multi-pack (ej '10U', 'pack 6', 'caja 12', 'x N U'), pack_size=1.",
                "REGLA 3: packs_a_comprar = cantidad_pedida / pack_size redondeado AL MAS CERCANO (criterio de Tati: 'redondea siempre hacia el peso que este mas cercano'). Solo en el empate exacto redondea arriba. Minimo 1, nunca 0.",
                "REGLA 4: Si stock_max>0, packs_a_comprar no lo supera.",
                "REGLA 5: Devolver packs_a_comprar (numero de clicks en carrito), NO devolver unidades totales.",
            ],
            "pedido": {"producto_nombre": item_producto, "cantidad_pedida": item_cantidad},
            "candidato_proveedor": {"nombre": candidate_nombre},
            "stock_max": stock_max or 0,
            "formato_respuesta_estricto": {
                "packs_a_comprar": "int >= 1 (lo que va al carrito)",
                "pack_size_value": "number, 0 si no podes inferirlo del nombre",
                "pack_size_unit": "string: u|kg|g|l|ml, vacio si no podes",
                "reasoning": "string corta explicando pack_size detectado y la division",
                "confidence": "float 0-1",
            },
        },
        ensure_ascii=False,
    )
    ia = call_chat_completion(
        [
            {"role": "system", "content": prompt_system},
            {"role": "user", "content": prompt_user},
        ]
    )
    suggestion = ia.get("suggestion", {}) if isinstance(ia, dict) else {}
    # Compat: prompt nuevo devuelve "packs_a_comprar". Fallback a "units_to_buy" si modelo viejo aun usa ese nombre.
    units_raw = suggestion.get("packs_a_comprar")
    if units_raw is None:
        units_raw = suggestion.get("units_to_buy")
    try:
        units_int = max(1, int(units_raw))
    except (TypeError, ValueError):
        units_int = int(requested["value"]) if requested and requested.get("value") else 1
        units_int = max(1, units_int)
    units_int = _clamp_units(units_int, stock_max)
    confidence = float(suggestion.get("confidence") or 0.7)

    inferred_package = None
    try:
        ps_value = float(suggestion.get("pack_size_value") or 0)
        ps_unit_raw = str(suggestion.get("pack_size_unit") or "").strip()
        ps_unit = normalize_unit(ps_unit_raw) if ps_unit_raw else ""
        if ps_value > 0 and ps_unit:
            base = to_base_amount(ps_value, ps_unit)
            if base:
                inferred_package = {
                    "value": base["value"],
                    "family": base["family"],
                    "multiplier": 1,
                    "title": candidate_nombre,
                    "kind": "ia_inferred",
                }
    except (TypeError, ValueError):
        inferred_package = None

    result = {
        "units_to_buy": units_int,
        "source": "ia",
        "reasoning": str(suggestion.get("reasoning", "")) or "IA decidio sin razonamiento explicito.",
        "confidence": confidence,
        "package_detected": inferred_package or package,
        "requested_parsed": requested,
        "ia_model": ia.get("model"),
        "ia_provider": ia.get("provider"),
        "ia_ok": ia.get("ok"),
    }

    # Aprendizaje: si IA dio pack con confianza alta, persistir como regla
    if inferred_package and confidence >= 0.85:
        persist_learned_pack_size(
            candidate_nombre,
            inferred_package,
            f"ia_{ia.get('model','desconocido')}",
            confidence,
            extra={"reasoning": result["reasoning"]},
        )
    append_sombra_decision({"input": input_snapshot, "output": result})
    return result


def _sombra_matcheo_path(provider_id: str) -> Path:
    key = provider_key(provider_id) or "unknown"
    return SOMBRA_MATCHEO_DIR / f"sombra_matcheo_{key}.jsonl"


def _rejected_matches_path(provider_id: str) -> Path:
    key = provider_key(provider_id) or "unknown"
    return REJECTED_MATCHES_DIR / f"rechazos_matcheo_{key}.jsonl"


def _resolved_matches_path(provider_id: str) -> Path:
    key = provider_key(provider_id) or "unknown"
    return SOMBRA_MATCHEO_DIR / f"sombra_resueltos_{key}.jsonl"


def _load_resolved_idx(provider_id: str) -> set[int]:
    """idx de propuestas ya procesadas (OK/NO/SKIP grabado)."""
    path = _resolved_matches_path(provider_id)
    if not path.exists():
        return set()
    out: set[int] = set()
    try:
        with path.open("r", encoding="utf-8") as fp:
            for line in fp:
                line = line.strip()
                if not line:
                    continue
                try:
                    rec = json.loads(line)
                    out.add(int(rec.get("idx")))
                except (json.JSONDecodeError, TypeError, ValueError):
                    continue
    except OSError:
        pass
    return out


def _items_pendientes_para_proveedor(provider_id: str, items: list[dict]) -> list[dict]:
    """Filtra items que NO tienen ya equivalencia confirmada para este proveedor."""
    if not items:
        return []
    provider_norm = provider_key(provider_id)
    confirmed_keys: set[str] = set()
    try:
        with EQUIVALENCES_LOCK:
            db = load_equivalences_db()
        for record in db.get("equivalencias", []) or []:
            if not isinstance(record, dict):
                continue
            if provider_key(record.get("proveedor", "")) != provider_norm:
                continue
            if not record.get("usable_directo") or record.get("requiere_revision"):
                continue
            producto_bv = normalize_product_key(record.get("producto_buena_vida", ""))
            sku_bv = normalize_text(str(record.get("codigo_buena_vida", "") or ""))
            confirmed_keys.add(f"{sku_bv}|{producto_bv}")
    except Exception as exc:
        print(f"[batch] no pude cargar equivalencias confirmadas: {exc}")

    pendientes = []
    for item in items:
        if not isinstance(item, dict):
            continue
        producto = item.get("producto") or item.get("producto_interno") or ""
        sku = item.get("codigo") or item.get("sku_interno") or item.get("sku") or ""
        if not producto:
            continue
        key = f"{normalize_text(str(sku))}|{normalize_product_key(str(producto))}"
        if key in confirmed_keys:
            continue
        pendientes.append({
            "producto": str(producto),
            "codigo": str(sku),
            "cantidad": str(item.get("cantidad") or item.get("cantidad_pedida") or ""),
        })
    return pendientes


def buena_vida_products_for_provider(provider_id: str) -> list[dict]:
    """Lista productos del catalogo Buena Vida (Dux) cuyo proveedor o proveedor_2
    matchea el provider_id (normalizado).
    """
    if not provider_id:
        return []
    provider_norm = provider_key(provider_id)
    # Mapear provider_id de la extension al nombre Dux. Probamos con el config.
    providers_config = load_providers_config()
    target_names: set[str] = set()
    for p in providers_config.get("proveedores", []) or []:
        if provider_key(p.get("id", "")) == provider_norm or provider_key(p.get("nombre", "")) == provider_norm:
            for alias in [p.get("nombre"), p.get("id")] + (p.get("aliases") or []):
                if alias:
                    target_names.add(normalize_text(str(alias)))
            break
    # Tambien aceptar el provider_id como nombre directo
    target_names.add(normalize_text(str(provider_id)))

    if not CENTRAL_CATALOG_PATH.exists():
        return []
    try:
        bv = json.loads(CENTRAL_CATALOG_PATH.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return []
    out = []
    for prod in bv.get("productos", []) or []:
        if not isinstance(prod, dict):
            continue
        p1 = normalize_text(str(prod.get("proveedor") or ""))
        p2 = normalize_text(str(prod.get("proveedor_2") or ""))
        if p1 in target_names or p2 in target_names:
            out.append({
                "producto": str(prod.get("producto") or ""),
                "codigo": str(prod.get("codigo") or ""),
                "cantidad": "",
                "proveedor_dux": prod.get("proveedor"),
            })
    return out


def _candidate_identity_keys(data: dict) -> set[str]:
    """Claves de identidad de un candidato (sku, product_id, nombre normalizados).

    Sirve para comparar candidatos entre fuentes distintas (rechazos, propuestas,
    catalogo) sin depender de que un campo puntual este siempre presente: los
    rechazos reales tienen casos con sku vacio y solo product_id (ver
    datos/rechazos_matcheo_conscienciav.jsonl).
    """
    keys = set()
    sku = normalize_text(str(data.get("sku") or ""))
    if sku:
        keys.add(f"sku:{sku}")
    pid = normalize_text(str(data.get("product_id") or ""))
    if pid:
        keys.add(f"pid:{pid}")
    nombre = normalize_text(str(data.get("nombre") or ""))
    if nombre:
        keys.add(f"nombre:{nombre}")
    return keys


def load_rejection_records(provider_id: str, rejected_dir: Path) -> list[dict]:
    """Lee rechazos_matcheo_<provider>.jsonl entero. Se llama una vez por corrida
    de batch_suggest_matches, no por item (son cientos de lineas)."""
    path = rejected_dir / f"rechazos_matcheo_{provider_key(provider_id) or 'unknown'}.jsonl"
    if not path.exists():
        return []
    records: list[dict] = []
    try:
        with path.open("r", encoding="utf-8") as fp:
            for line in fp:
                line = line.strip()
                if not line:
                    continue
                try:
                    records.append(json.loads(line))
                except json.JSONDecodeError:
                    continue
    except OSError:
        pass
    return records


def rejected_keys_by_product(records: list[dict]) -> dict[str, set[str]]:
    """Agrupa las claves de identidad rechazadas por producto_buena_vida normalizado."""
    out: dict[str, set[str]] = {}
    for rec in records:
        if not isinstance(rec, dict):
            continue
        producto_bv = normalize_product_key(str(rec.get("producto_buena_vida") or ""))
        candidato = rec.get("candidato_rechazado")
        if not producto_bv or not isinstance(candidato, dict):
            continue
        keys = _candidate_identity_keys(candidato)
        if keys:
            out.setdefault(producto_bv, set()).update(keys)
    return out


def deprioritize_rejected_candidates(candidates: list[dict], rejected_keys: set[str]) -> list[dict]:
    """Manda al fondo los candidatos que Tati ya rechazo para este producto.

    No los elimina: si son los unicos candidatos, mejor mostrarlos (rechazados)
    que dejar el item sin ningun candidato (server.py:1494 documenta ese riesgo).
    Orden estable: entre los no rechazados y entre los rechazados se respeta el
    orden de score que ya traian.
    """
    if not rejected_keys or not candidates:
        return candidates
    return sorted(candidates, key=lambda c: bool(_candidate_identity_keys(c) & rejected_keys))


def resolved_requested_amount(item_producto: str, item_cantidad: str) -> dict | None:
    """Cuanto se pide en total, en unidad fisica (kg/l), para el chequeo de excedente.

    El campo 'cantidad' del pedido casi siempre es un numero pelado: cuantos
    paquetes de ESTE producto interno hacen falta, no una cantidad fisica
    (verificado contra datos/pedido_actual_asistente.json: 'cantidad': {'texto':
    '4', 'unidad': ''}). El tamano fisico esta en el nombre del producto BV
    ("... 500G", "... 1KG"). Si 'cantidad' ya trae una unidad fisica (ej '5kg'),
    se usa directo.
    """
    requested = requested_quantity(item_cantidad)
    if requested and requested.get("unit") and requested["unit"] != "u":
        return requested
    bv_size = package_size_from_title(str(item_producto or ""))
    if not bv_size or not bv_size.get("value") or bv_size.get("family") == "unidad":
        return requested
    count = float(requested["value"]) if requested and requested.get("value") else 1.0
    unit_by_family = {"peso": "kg", "volumen": "l"}
    return {
        "value": count * float(bv_size["value"]),
        "unit": unit_by_family.get(bv_size["family"], ""),
        "text": f"{count:g} x {str(item_producto).strip()}",
    }


def excedente_bloqueado(requested: dict | None, candidate: dict) -> dict | None:
    """Si el pack elegido trae mas de lo pedido, esto NO puede salir como
    resuelto automatico (ROADMAP 17.7 punto 2). No depende del precio: almacen-
    del-celiaco (0/2067) y zucchi (0/921) no tienen precio en el catalogo
    aprendido, pero igual hay que frenar el excedente de cantidad.
    """
    package = candidate.get("package_size") if isinstance(candidate.get("package_size"), dict) else None
    if not package:
        package = package_size_from_title(str(candidate.get("nombre") or ""))
    if not package:
        return None
    computed = _compute_units_from_pack(requested, package, None)
    if not computed:
        return None
    pedido = computed["requested_base"]["value"]
    excedente = computed["excedente"]
    if pedido <= 0 or excedente <= pedido:
        return None
    info = {
        "family": computed["requested_base"]["family"],
        "pedido": pedido,
        "pack": float(package["value"]),
        "excedente": excedente,
        "costo_total": None,
    }
    price = parse_price(candidate.get("precio"))
    if price is not None:
        info["costo_total"] = round(computed["units"] * price, 2)
    return info


def _motivo_excedente(info: dict) -> str:
    unidad = {"peso": "kg", "volumen": "l"}.get(info["family"], "u")
    texto = (
        f"OJO: pedis {info['pedido']:g}{unidad} y el paquete del proveedor trae "
        f"{info['pack']:g}{unidad}. Sobran {info['excedente']:g}{unidad}"
    )
    if info.get("costo_total") is not None:
        texto += f" y sale ${info['costo_total']:.0f}"
    texto += ". Revisalo antes de aprobar."
    return texto


def _match_candidate_detail(propuesta: dict, candidates: list[dict]) -> dict:
    """Busca en 'candidates' el dict completo (con package_size/precio) de la
    propuesta elegida (IA o heuristica), para poder calcular el plan de compra.
    Si no lo encuentra (la IA a veces devuelve el nombre con formato levemente
    distinto), devuelve la propuesta misma: alcanza para derivar el pack del
    nombre via package_size_from_title.
    """
    keys = _candidate_identity_keys(propuesta)
    for cand in candidates:
        if keys & _candidate_identity_keys(cand):
            return cand
    return propuesta


def compute_size_factor(producto_buena_vida: str, package_elegido: dict | None) -> float | None:
    """Factor tamano-elegido / tamano-nominal-BV. Resume el criterio de Tati
    ("si vende de a 3kg, compramos ese"): cuanto mas grande es lo que el
    proveedor vende hoy respecto de lo que el nombre BV promete.
    """
    bv_size = package_size_from_title(str(producto_buena_vida or ""))
    if not bv_size or not bv_size.get("value") or not package_elegido or not package_elegido.get("value"):
        return None
    if bv_size.get("family") != package_elegido.get("family"):
        return None
    if bv_size["value"] <= 0:
        return None
    return round(float(package_elegido["value"]) / float(bv_size["value"]), 2)


def build_criterio_decision(producto_buena_vida: str, candidate: dict) -> dict | None:
    """El POR QUE, no solo el QUE (ROADMAP 17.5). Se guarda junto a la
    equivalencia confirmada para servir de precedente few-shot la proxima vez
    que el proveedor cambie de presentacion en un producto parecido
    (find_reasoning_examples).
    """
    package = candidate.get("package_size") if isinstance(candidate.get("package_size"), dict) else None
    if not package:
        package = package_size_from_title(str(candidate.get("nombre") or ""))
    factor = compute_size_factor(producto_buena_vida, package)
    if factor is None:
        return None
    return {
        "factor_vs_nombre_bv": factor,
        "presentacion_elegida": package,
        "aceptado": True,
    }


def find_reasoning_examples(
    item_producto: str,
    provider_id: str,
    equivalencias: list[dict],
    rejection_records: list[dict],
    limit: int = 3,
) -> list[dict]:
    """Precedentes para few-shot en suggest_with_ai. Funciona desde el primer
    dia aunque ningun record de datos/ tenga 'criterio_decision' guardado
    todavia: el factor se calcula al vuelo con compute_size_factor. Mezcla
    aceptados y al menos un rechazado (si hay) para no ensenar que "mas grande
    esta bien" (eso es justo lo que bloquea excedente_bloqueado).
    """
    provider_norm = provider_key(provider_id)
    wanted_tokens = token_set(item_producto)
    if not wanted_tokens:
        return []

    aceptados = []
    for record in equivalencias:
        if not isinstance(record, dict) or record.get("estado") != "confirmado":
            continue
        if provider_key(record.get("proveedor", "")) != provider_norm:
            continue
        producto_bv = str(record.get("producto_buena_vida", ""))
        overlap = len(wanted_tokens & token_set(producto_bv))
        if overlap == 0:
            continue
        criterio = record.get("criterio_decision")
        factor = criterio.get("factor_vs_nombre_bv") if isinstance(criterio, dict) else None
        if factor is None:
            package = record.get("package_size") if isinstance(record.get("package_size"), dict) else None
            factor = compute_size_factor(producto_bv, package)
        if factor is None:
            continue
        aceptados.append((overlap, {
            "producto_buena_vida": producto_bv,
            "producto_proveedor_elegido": str(record.get("producto_proveedor", ""))[:80],
            "factor_vs_nombre_bv": factor,
            "decision": "aceptado",
        }))
    aceptados.sort(key=lambda x: x[0], reverse=True)

    rechazados = []
    for rec in rejection_records:
        if not isinstance(rec, dict):
            continue
        producto_bv = str(rec.get("producto_buena_vida", ""))
        overlap = len(wanted_tokens & token_set(producto_bv))
        if overlap == 0:
            continue
        candidato = rec.get("candidato_rechazado") or {}
        rechazados.append((overlap, {
            "producto_buena_vida": producto_bv,
            "producto_proveedor_rechazado": str(candidato.get("nombre", ""))[:80],
            "decision": "rechazado",
        }))
    rechazados.sort(key=lambda x: x[0], reverse=True)

    examples = [ex for _, ex in aceptados[: max(limit - 1, 1)]]
    if rechazados:
        examples.append(rechazados[0][1])
    return examples[:limit]


def batch_suggest_matches(
    provider_id: str,
    items: list[dict],
    score_min_local: float = 0.10,
    score_cutoff_skip_ia: float = 0.10,
    use_ia: bool = True,
) -> dict:
    """Procesa lote items Buena Vida vs catalogo del proveedor.

    Por cada item:
      1. Pre-filtro local: catalog_candidates limit=5. Si top < score_cutoff_skip_ia, skip IA.
      2. Llama IA con candidates -> obtiene match propuesto + confianza + motivo.
      3. Persiste decision en sombra_matcheo_<provider>.jsonl (NO equivalencias_proveedores.json).

    Devuelve stats agregados + ruta del jsonl sombra.
    """
    inicio = datetime.now(timezone.utc).isoformat()
    sombra_path = _sombra_matcheo_path(provider_id)
    pendientes = _items_pendientes_para_proveedor(provider_id, items)
    stats = {
        "total_items_input": len(items),
        "total_ya_confirmados": len(items) - len(pendientes),
        "total_a_procesar": len(pendientes),
        "sin_candidatos_locales": 0,
        "score_local_bajo_skip_ia": 0,
        "ia_ok": 0,
        "ia_falla": 0,
        "conf_alta_95": 0,
        "conf_media_80_95": 0,
        "conf_baja_menos_80": 0,
        "sin_match_ia": 0,
        "excedente_bloqueado": 0,
        "rechazo_evitado": 0,
        "errores": [],
    }

    # Calcular max idx existente para no reusar idx entre runs
    max_existing_idx = -1
    if sombra_path.exists():
        try:
            with sombra_path.open("r", encoding="utf-8") as fp:
                for line in fp:
                    try:
                        r = json.loads(line)
                        max_existing_idx = max(max_existing_idx, int(r.get("idx", -1)))
                    except Exception:
                        pass
        except OSError:
            pass

    # Se cargan una sola vez por corrida, no por item (escalon 0 leia rechazos
    # nunca; ROADMAP 17.3).
    rejection_records = load_rejection_records(provider_id, REJECTED_MATCHES_DIR)
    rejected_by_product = rejected_keys_by_product(rejection_records)
    equivalencias_cache = load_equivalences_db().get("equivalencias", []) or []

    with BATCH_MATCH_LOCK:
        for idx_offset, item in enumerate(pendientes):
            idx = max_existing_idx + 1 + idx_offset
            try:
                raw_candidates = catalog_candidates(item["producto"], limit=8, provider_id=provider_id)
                rejected_keys = rejected_by_product.get(normalize_product_key(item["producto"]), set())
                if rejected_keys and raw_candidates and (_candidate_identity_keys(raw_candidates[0]) & rejected_keys):
                    stats["rechazo_evitado"] += 1
                candidates = deprioritize_rejected_candidates(raw_candidates, rejected_keys)[:5]
                top_score = float(candidates[0].get("score_local", 0) or 0) if candidates else 0.0
                requested = requested_quantity(item["cantidad"])
                excedente_requested = resolved_requested_amount(item["producto"], item["cantidad"])
                propuesta: dict | None = None
                candidate_for_gate: dict | None = None
                fuente = "skip"

                if not candidates:
                    stats["sin_candidatos_locales"] += 1
                elif top_score < score_cutoff_skip_ia:
                    stats["score_local_bajo_skip_ia"] += 1
                    top = candidates[0]
                    propuesta = {
                        "sku": str(top.get("sku") or ""),
                        "product_id": str(top.get("product_id") or ""),
                        "nombre": str(top.get("nombre") or ""),
                        "confianza": float(top_score),
                        "motivo": f"Candidato local con baja similaridad ({round(top_score * 100)}%). No se consulto a la IA. Revisar manualmente.",
                        "cantidad_revision": None,
                        "ia_model": None,
                    }
                    fuente = "local_bajo_skip_ia"
                    stats["conf_baja_menos_80"] += 1
                    candidate_for_gate = top
                elif use_ia:
                    ia_input_item = {
                        "producto": item["producto"],
                        "codigo": item["codigo"],
                        "cantidad": item["cantidad"],
                    }
                    examples = find_reasoning_examples(
                        item["producto"], provider_id, equivalencias_cache, rejection_records
                    )
                    ia_result = suggest_with_ai(ia_input_item, candidates, examples)
                    suggestion = ia_result.get("suggestion") if isinstance(ia_result, dict) else None
                    if ia_result and ia_result.get("ok") and isinstance(suggestion, dict):
                        stats["ia_ok"] += 1
                        propuesta = {
                            "sku": str(suggestion.get("sku") or ""),
                            "product_id": str(suggestion.get("product_id") or ""),
                            "nombre": str(suggestion.get("nombre") or ""),
                            "confianza": float(suggestion.get("confianza") or 0),
                            "motivo": str(suggestion.get("motivo") or "")[:300],
                            "cantidad_revision": suggestion.get("cantidad_revision"),
                            "ia_model": ia_result.get("model"),
                        }
                        fuente = "ia"
                        candidate_for_gate = _match_candidate_detail(propuesta, candidates)
                        c = propuesta["confianza"]
                        if c >= 0.95:
                            stats["conf_alta_95"] += 1
                        elif c >= 0.80:
                            stats["conf_media_80_95"] += 1
                        else:
                            stats["conf_baja_menos_80"] += 1
                        if propuesta["nombre"].strip().lower() in {"sin_match", "ninguno", "none", ""}:
                            stats["sin_match_ia"] += 1
                    else:
                        stats["ia_falla"] += 1
                        top = candidates[0]
                        propuesta = {
                            "sku": str(top.get("sku") or ""),
                            "product_id": str(top.get("product_id") or ""),
                            "nombre": str(top.get("nombre") or ""),
                            "confianza": float(top_score),
                            "motivo": f"IA fallo al evaluar. Quedo el candidato local con {round(top_score * 100)}% de similaridad para revision manual.",
                            "cantidad_revision": None,
                            "ia_model": None,
                        }
                        fuente = "local_ia_fallo"
                        stats["conf_baja_menos_80"] += 1
                        candidate_for_gate = top
                else:
                    fuente = "skip_no_ia"

                excedente_info = None
                if propuesta and candidate_for_gate:
                    excedente_info = excedente_bloqueado(excedente_requested, candidate_for_gate)
                    if excedente_info:
                        propuesta["confianza"] = min(float(propuesta.get("confianza") or 0), 0.5)
                        propuesta["motivo"] = f"{_motivo_excedente(excedente_info)} {propuesta.get('motivo') or ''}".strip()
                        stats["excedente_bloqueado"] += 1

                record = {
                    "idx": idx,
                    "ts": datetime.now(timezone.utc).isoformat(),
                    "proveedor_id": provider_id,
                    "item": item,
                    "score_local_top": top_score,
                    "candidatos_locales_top5": [
                        {
                            "sku": str(c.get("sku") or ""),
                            "product_id": str(c.get("product_id") or ""),
                            "nombre": str(c.get("nombre") or ""),
                            "precio": c.get("precio"),
                            "score_local": float(c.get("score_local", 0) or 0),
                            "package_size": c.get("package_size") if isinstance(c.get("package_size"), dict) else None,
                            "url": str(c.get("url") or ""),
                        }
                        for c in (candidates or [])[:5]
                    ],
                    "requested_parsed": requested,
                    "propuesta": propuesta,
                    "alerta_excedente": excedente_info,
                    "fuente": fuente,
                    "estado_sombra": "pendiente_revision",
                }
                _append_jsonl(sombra_path, record)
            except Exception as exc:
                stats["errores"].append({"idx": idx, "item": item.get("producto"), "error": str(exc)})

    fin = datetime.now(timezone.utc).isoformat()
    return {
        "ok": True,
        "inicio": inicio,
        "fin": fin,
        "proveedor_id": provider_id,
        "sombra_path": str(sombra_path.relative_to(ROOT)),
        "stats": stats,
    }


def load_sombra_matcheo(provider_id: str) -> list[dict]:
    """Lee propuestas pendientes de revision. Fuente doble:
    1. sombra_matcheo_<provider>.jsonl (batch IA).
    2. equivalencias_proveedores.json con estado != confirmado (sugerencias locales
       que el script generó pero Tati no aprobó).

    Filtra: estado_sombra == "pendiente_revision" AND idx no resuelto.
    Las del archivo de equivalencias se mapean a formato sombra con idx negativo
    (-1, -2, ...) para no chocar con los del batch.
    """
    rows = []
    path = _sombra_matcheo_path(provider_id)
    if path.exists():
        try:
            with path.open("r", encoding="utf-8") as fp:
                for line in fp:
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        rows.append(json.loads(line))
                    except json.JSONDecodeError:
                        continue
        except OSError:
            pass

    # Dedup por item_key (codigo|producto normalizado): gana el record con mayor idx (mas reciente).
    # Necesario porque cada run del batch asigna idx incrementales sin pisar los viejos,
    # entonces sin este dedup la tabla de revision muestra records pre-fix con propuesta=null
    # mezclados con los nuevos del mismo item.
    if rows:
        best_by_item: dict[str, dict] = {}
        for r in rows:
            item = r.get("item") or {}
            codigo = str(item.get("codigo") or "").strip().lower()
            producto = normalize_product_key(str(item.get("producto") or ""))
            item_key = f"{codigo}|{producto}" if (codigo or producto) else f"__noid__{r.get('idx')}"
            try:
                idx_val = int(r.get("idx", -999999))
            except (TypeError, ValueError):
                idx_val = -999999
            existing = best_by_item.get(item_key)
            if existing is None:
                best_by_item[item_key] = r
                continue
            try:
                existing_idx = int(existing.get("idx", -999999))
            except (TypeError, ValueError):
                existing_idx = -999999
            if idx_val > existing_idx:
                best_by_item[item_key] = r
        rows = list(best_by_item.values())

    resolved = _load_resolved_idx(provider_id)
    pendientes = [
        r for r in rows
        if r.get("estado_sombra") == "pendiente_revision"
        and int(r.get("idx", -1)) not in resolved
    ]

    # Fuente 2: equivalencias_proveedores.json con estado sugerido_*
    try:
        provider_norm = provider_key(provider_id)
        with EQUIVALENCES_LOCK:
            db = load_equivalences_db()
        equivalencias = db.get("equivalencias", []) or []
        # Construir set de (codigo_bv, producto_bv) ya cubiertos por el batch sombra para no duplicar
        cubiertos = set()
        for r in pendientes:
            item = r.get("item") or {}
            cubiertos.add((str(item.get("codigo") or "").strip(), str(item.get("producto") or "").strip()))
        # Tambien tomar las resueltas en batch para no re-mostrar
        resolved_keys: set[tuple] = set()
        next_neg_idx = -1
        for e in equivalencias:
            if not isinstance(e, dict):
                continue
            if provider_key(str(e.get("proveedor", ""))) != provider_norm:
                continue
            estado = str(e.get("estado", "") or "").lower()
            if estado.startswith("confirmad") or estado == "equivalencia_confirmada":
                continue
            # Solo incluir sugerencias REALES (tienen producto_proveedor asignado).
            # "pendiente" sin producto_proveedor = item sin match, no es sugerencia.
            if estado not in ("sugerido_alto", "sugerido_medio"):
                continue
            if not e.get("producto_proveedor"):
                continue
            codigo_bv = str(e.get("codigo_buena_vida", "") or "").strip()
            producto_bv = str(e.get("producto_buena_vida", "") or "").strip()
            if not producto_bv:
                continue
            if (codigo_bv, producto_bv) in cubiertos:
                continue
            # Mapear a formato sombra
            propuesta_nombre = str(e.get("producto_proveedor", "") or "")
            row = {
                "idx": next_neg_idx,
                "ts": e.get("actualizado_en"),
                "proveedor_id": provider_id,
                "item": {
                    "producto": producto_bv,
                    "codigo": codigo_bv,
                    "cantidad": "",
                },
                "score_local_top": float(e.get("confianza", 0) or 0),
                "candidatos_locales_top5": [{
                    "sku": str(e.get("sku_proveedor") or ""),
                    "product_id": str(e.get("product_id_proveedor") or ""),
                    "nombre": propuesta_nombre,
                    "precio": e.get("precio_referencia") or "",
                    "score_local": float(e.get("confianza", 0) or 0),
                    "package_size": e.get("package_size") if isinstance(e.get("package_size"), dict) else None,
                    "url": str(e.get("url_proveedor") or ""),
                }],
                "requested_parsed": None,
                "propuesta": {
                    "sku": str(e.get("sku_proveedor") or ""),
                    "product_id": str(e.get("product_id_proveedor") or ""),
                    "nombre": propuesta_nombre,
                    "confianza": float(e.get("confianza", 0) or 0),
                    "motivo": f"Sugerencia local (origen={e.get('origen','?')}, estado={estado}). NO aprobada por Tati.",
                    "cantidad_revision": 1,
                    "ia_model": None,
                },
                "fuente": "local_sugerido",
                "estado_sombra": "pendiente_revision",
                "origen_equivalencia_existente": True,
            }
            pendientes.append(row)
            cubiertos.add((codigo_bv, producto_bv))
            next_neg_idx -= 1
    except Exception as exc:
        print(f"[load_sombra_matcheo] no pude leer equivalencias sugeridas: {exc}")

    return pendientes


def lookup_catalog_by_sku(provider_id: str, sku_or_code: str) -> dict:
    """Busca un producto en el catalogo aprendido del proveedor por SKU, codigo o product_id.
    Devuelve {ok, found, producto} con info para preview antes de grabar equivalencia manual.
    """
    sku_norm = str(sku_or_code or "").strip()
    if not sku_norm:
        return {"ok": False, "error": "Falta SKU o codigo."}
    path = catalog_path_for_provider(provider_id)
    if not path.exists():
        return {"ok": False, "error": f"No hay catalogo aprendido para {provider_id}."}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:
        return {"ok": False, "error": f"No pude leer catalogo: {exc}"}
    prods = data.get("productos") if isinstance(data, dict) else []
    if not isinstance(prods, list):
        return {"ok": False, "error": "Catalogo malformado."}
    sku_lower = sku_norm.lower()
    for p in prods:
        if not isinstance(p, dict):
            continue
        for key in ("sku", "codigo", "product_id"):
            if str(p.get(key) or "").strip().lower() == sku_lower:
                return {"ok": True, "found": True, "producto": p}
    return {"ok": True, "found": False, "producto": None}


def assign_manual_equivalence(
    provider_id: str,
    producto_buena_vida: str,
    codigo_buena_vida: str,
    sku_proveedor: str,
    nombre_proveedor_override: str = "",
    url_override: str = "",
) -> dict:
    """Graba equivalencia manual: enriquece desde catalogo aprendido si SKU existe,
    o usa override si Tati ingreso nombre/URL manual (cuando SKU no esta en catalogo).
    """
    sku_norm = str(sku_proveedor or "").strip()
    producto_norm = str(producto_buena_vida or "").strip()
    if not sku_norm:
        return {"ok": False, "error": "Falta SKU o codigo del proveedor."}
    if not producto_norm:
        return {"ok": False, "error": "Falta producto Buena Vida."}
    lookup = lookup_catalog_by_sku(provider_id, sku_norm)
    nombre = ""
    url = ""
    package = None
    precio = ""
    if lookup.get("ok") and lookup.get("found"):
        prod = lookup.get("producto") or {}
        nombre = str(prod.get("nombre") or "")
        url = str(prod.get("url") or "")
        precio = prod.get("precio") or ""
        package = prod.get("package_size") if isinstance(prod.get("package_size"), dict) else None
    if nombre_proveedor_override.strip():
        nombre = nombre_proveedor_override.strip()
    if url_override.strip():
        url = url_override.strip()
    if not nombre:
        return {"ok": False, "error": "SKU no esta en catalogo aprendido y no diste nombre manual."}
    proveedor_label = provider_id
    try:
        config = load_providers_config()
        for prov in config.get("proveedores", []) or []:
            if provider_key(str(prov.get("id", ""))) == provider_key(provider_id):
                proveedor_label = str(prov.get("nombre") or prov.get("id") or provider_id)
                break
    except Exception:
        pass
    payload = {
        "proveedor": proveedor_label,
        "producto_buena_vida": producto_norm,
        "codigo_buena_vida": str(codigo_buena_vida or "").strip(),
        "producto_proveedor": nombre,
        "sku_proveedor": sku_norm,
        "product_id_proveedor": sku_norm,
        "url_proveedor": url,
        "precio_referencia": precio,
        # "confirmado" es el unico estado que el resto del sistema reconoce: protege el record
        # de ser pisado por el batch (matcher_store.py:657 y :1164) y lo hace usable_directo.
        "estado": "confirmado",
        "confianza": 1.0,
        "origen": "manual_tati",
        "busqueda_usable": sku_norm,
    }
    if package:
        payload["package_size"] = package
    criterio = build_criterio_decision(producto_norm, {"nombre": nombre, "package_size": package})
    if criterio:
        payload["criterio_decision"] = criterio
    try:
        record = upsert_equivalence_record_from_store(ROOT, payload)
        return {"ok": True, "equivalencia": record}
    except Exception as exc:
        return {"ok": False, "error": str(exc)}


def clear_sombra_matcheo(provider_id: str) -> dict:
    """Rota sombra_matcheo_<provider>.jsonl a archive con timestamp y deja .jsonl vacio.
    Tambien rota sombra_resueltos_<provider>.jsonl con el mismo criterio para que el
    proximo batch empiece con tabla de revision virgen.
    No borra archivos: mueve a .archived_<ts>.jsonl. Recuperable.
    """
    moved: list[str] = []
    ts = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    with BATCH_MATCH_LOCK:
        for path in [_sombra_matcheo_path(provider_id), _resolved_matches_path(provider_id)]:
            if not path.exists():
                continue
            archived = path.with_name(f"{path.stem}.archived_{ts}{path.suffix}")
            try:
                path.rename(archived)
                moved.append(str(archived.relative_to(ROOT)))
            except OSError as exc:
                return {"ok": False, "error": f"No pude rotar {path.name}: {exc}"}
    return {"ok": True, "proveedor_id": provider_id, "archived": moved}


def confirm_batch_decisions(provider_id: str, decisiones: list[dict]) -> dict:
    """Aplica decisiones del lote.

    decisiones: [{idx, ok|no|skip, sombra_entry}]
      - ok: graba como equivalencia confirmada en equivalencias_proveedores.json.
      - no: registra en rechazos_matcheo_<provider>.jsonl (IA aprende lo que NO).
      - skip: solo marca estado_sombra=postpuesto (queda para proxima revision).

    Atomico bajo EQUIVALENCES_LOCK + BATCH_MATCH_LOCK.
    """
    provider = str(provider_id or "").strip().upper()
    inicio = datetime.now(timezone.utc).isoformat()
    aprobadas = 0
    rechazadas = 0
    saltadas = 0
    errores: list[dict] = []
    rejected_path = _rejected_matches_path(provider_id)
    resolved_path = _resolved_matches_path(provider_id)
    resolved_to_append: list[dict] = []

    with BATCH_MATCH_LOCK, EQUIVALENCES_LOCK, equivalences_lock_from_store(equivalences_root()):
        db = load_equivalences_db()
        records_by_key = {
            equivalence_record_key(
                str(existing.get("proveedor", "")),
                str(existing.get("codigo_buena_vida", "") or ""),
                str(existing.get("producto_buena_vida", "")),
            ): existing
            for existing in db.get("equivalencias", [])
            if isinstance(existing, dict)
        }
        now = datetime.now(timezone.utc).isoformat(timespec="seconds")

        for d in decisiones:
            if not isinstance(d, dict):
                continue
            accion = str(d.get("accion") or d.get("decision") or "").lower()
            entry = d.get("sombra_entry") if isinstance(d.get("sombra_entry"), dict) else None
            if not entry:
                errores.append({"idx": d.get("idx"), "error": "Falta sombra_entry"})
                continue
            item = entry.get("item", {}) if isinstance(entry.get("item"), dict) else {}
            propuesta = entry.get("propuesta") if isinstance(entry.get("propuesta"), dict) else None
            producto_bv = str(item.get("producto") or "").strip()
            codigo_bv = str(item.get("codigo") or "").strip()

            if accion == "ok":
                if not propuesta or not propuesta.get("nombre"):
                    errores.append({"idx": d.get("idx"), "error": "OK sin propuesta valida"})
                    continue
                # Encontrar el candidato detallado para preservar url, precio, package_size
                propuesta_sku = normalize_text(str(propuesta.get("sku") or ""))
                propuesta_pid = normalize_text(str(propuesta.get("product_id") or ""))
                propuesta_nombre_norm = normalize_text(str(propuesta.get("nombre") or ""))
                full_candidate = None
                for cand in entry.get("candidatos_locales_top5", []) or []:
                    if not isinstance(cand, dict):
                        continue
                    if propuesta_sku and normalize_text(str(cand.get("sku") or "")) == propuesta_sku:
                        full_candidate = cand
                        break
                    if propuesta_pid and normalize_text(str(cand.get("product_id") or "")) == propuesta_pid:
                        full_candidate = cand
                        break
                    if propuesta_nombre_norm and normalize_text(str(cand.get("nombre") or "")) == propuesta_nombre_norm:
                        full_candidate = cand
                        break
                if not full_candidate:
                    full_candidate = {
                        "sku": propuesta.get("sku"),
                        "product_id": propuesta.get("product_id"),
                        "nombre": propuesta.get("nombre"),
                    }
                record = {
                    "proveedor": provider,
                    "proveedor_key": provider_key(provider),
                    "codigo_buena_vida": codigo_bv,
                    "producto_buena_vida": producto_bv,
                    "sku_proveedor": str(full_candidate.get("sku") or ""),
                    "product_id_proveedor": str(full_candidate.get("product_id") or ""),
                    "producto_proveedor": str(full_candidate.get("nombre") or ""),
                    "descripcion_proveedor": "",
                    "url_proveedor": str(full_candidate.get("url") or ""),
                    "precio_referencia": full_candidate.get("precio", ""),
                    "package_size": full_candidate.get("package_size") if isinstance(full_candidate.get("package_size"), dict) else None,
                    "busqueda_usable": str(full_candidate.get("product_id") or full_candidate.get("sku") or full_candidate.get("nombre") or "").strip(),
                    "estado": "confirmado",
                    "confianza": float(propuesta.get("confianza") or 0),
                    "requiere_revision": False,
                    "usable_directo": True,
                    "origen": "batch_ia_revisado",
                    "ia_motivo": propuesta.get("motivo"),
                    "actualizado_en": now,
                }
                criterio = build_criterio_decision(producto_bv, full_candidate)
                if criterio:
                    record["criterio_decision"] = criterio
                key = equivalence_record_key(provider, codigo_bv, producto_bv)
                records_by_key[key] = record
                # Journal append (mismo formato que confirmacion individual)
                try:
                    append_equivalence_journal_from_store(ROOT, "save_confirmed_equivalence", {
                        "proveedor": provider,
                        "proveedor_key": provider_key(provider),
                        "codigo_buena_vida": codigo_bv,
                        "producto_buena_vida": producto_bv,
                        "estado": "confirmado",
                        "sku_proveedor": record["sku_proveedor"],
                        "product_id_proveedor": record["product_id_proveedor"],
                        "producto_proveedor": record["producto_proveedor"],
                        "url_proveedor": record["url_proveedor"],
                        "busqueda_usable": record["busqueda_usable"],
                        "origen": "batch_ia_revisado",
                    })
                except Exception as journal_exc:
                    print(f"[batch confirm] journal warning: {journal_exc}")
                aprobadas += 1
                resolved_to_append.append({"idx": d.get("idx"), "accion": "ok", "ts": now})
            elif accion == "no":
                _append_jsonl(rejected_path, {
                    "ts": now,
                    "proveedor": provider,
                    "producto_buena_vida": producto_bv,
                    "codigo_buena_vida": codigo_bv,
                    "candidato_rechazado": propuesta or {},
                    "candidatos_alternativos": entry.get("candidatos_locales_top5", [])[:5],
                    "motivo": "revisado_tati_rechazo",
                })
                rechazadas += 1
                resolved_to_append.append({"idx": d.get("idx"), "accion": "no", "ts": now})
            elif accion == "skip":
                saltadas += 1
            else:
                errores.append({"idx": d.get("idx"), "error": f"Accion invalida: {accion}"})

        if aprobadas > 0:
            db["equivalencias"] = sorted(
                records_by_key.values(),
                key=lambda row: (provider_key(row.get("proveedor", "")), normalize_product_key(row.get("producto_buena_vida", ""))),
            )
            db["actualizado_en"] = now
            save_equivalences_db_from_store(equivalences_root(), db)

        # Persistir resueltos para que load_sombra_matcheo no los muestre de nuevo
        for r in resolved_to_append:
            _append_jsonl(resolved_path, r)

    fin = datetime.now(timezone.utc).isoformat()
    return {
        "ok": True,
        "inicio": inicio,
        "fin": fin,
        "proveedor_id": provider_id,
        "aprobadas": aprobadas,
        "rechazadas": rechazadas,
        "saltadas": saltadas,
        "errores": errores,
    }


def purchase_plan_for_candidate(requested: dict, candidate: dict) -> dict | None:
    package = candidate.get("package_size") if isinstance(candidate.get("package_size"), dict) else None
    if not package:
        package = package_size_from_title(str(candidate.get("nombre", "")))
    price = parse_price(candidate.get("precio"))
    requested_base = to_base_amount(requested["value"], requested["unit"]) if requested.get("unit") else None
    if not package or not requested_base or requested_base["family"] != package.get("family") or not package.get("value"):
        return None
    if price is None:
        return None
    units = unidades_a_comprar(requested_base["value"], float(package["value"]))
    covered = units * float(package["value"])
    return {
        "sku": candidate.get("sku", ""),
        "product_id": candidate.get("product_id", ""),
        "nombre": candidate.get("nombre", ""),
        "url": candidate.get("url", ""),
        "precio_pack": round(price, 2),
        "presentacion": package,
        "unidades_a_comprar": units,
        "cantidad_cubierta": round(covered, 4),
        "excedente": round(covered - requested_base["value"], 4),
        "costo_total": round(units * price, 2),
        "precio_por_base": round(price / float(package["value"]), 4),
    }


def audit_cart_locally(items: list[dict]) -> dict:
    findings = []
    observations = []
    audited = 0
    for item in items:
        if not isinstance(item, dict):
            continue
        if item.get("estado") != "cargado" and not item.get("match"):
            continue
        requested = requested_quantity(str(item.get("cantidad", "")))
        if not requested or not requested.get("unit"):
            continue
        match = item.get("match") if isinstance(item.get("match"), dict) else {}
        current_product = catalog_product_by_match(match) or {
            "sku": match.get("sku", ""),
            "product_id": match.get("product_id", ""),
            "nombre": match.get("nombre", ""),
            "url": match.get("url", ""),
            "precio": match.get("precio", ""),
            "package_size": match.get("package_size"),
        }
        current_plan = purchase_plan_for_candidate(requested, current_product)
        if not current_plan:
            continue
        audited += 1

        product_name = str(item.get("producto", ""))
        if not critical_variant_match(product_name, str(current_plan.get("nombre", ""))):
            observations.append(
                {
                    "producto_buena_vida": item.get("producto", ""),
                    "cantidad_pedida": item.get("cantidad", ""),
                    "actual": current_plan,
                    "alternativas": [],
                    "motivo": "La equivalencia cargada parece tener una variante distinta al producto de Buena Vida. No optimizo precios sobre un posible match incorrecto.",
                }
            )
            continue

        alternatives = []
        neutral_alternatives = []
        seen = {normalize_text(str(current_plan.get("sku") or current_plan.get("nombre") or ""))}
        for candidate in catalog_candidates(str(item.get("producto", "")), limit=45):
            if not critical_variant_match(product_name, str(candidate.get("nombre", ""))):
                continue
            if not same_variant_family(str(current_plan.get("nombre", "")), str(candidate.get("nombre", ""))):
                continue
            if candidate_score(str(current_plan.get("nombre", "")), candidate) < 0.55:
                continue
            plan = purchase_plan_for_candidate(requested, candidate)
            if not plan:
                continue
            key = normalize_text(str(plan.get("sku") or plan.get("nombre") or ""))
            if key in seen:
                continue
            seen.add(key)
            if plan["costo_total"] < current_plan["costo_total"] - 0.01 or (
                plan["precio_por_base"] < current_plan["precio_por_base"] - 0.01
                and plan["costo_total"] <= current_plan["costo_total"] * 1.12
            ):
                alternatives.append(plan)
            elif (
                plan["unidades_a_comprar"] < current_plan["unidades_a_comprar"]
                and abs(plan["costo_total"] - current_plan["costo_total"]) <= 0.01
            ):
                neutral_alternatives.append(plan)

        alternatives = sorted(alternatives, key=lambda plan: (plan["costo_total"], plan["precio_por_base"]))[:5]
        if alternatives:
            best = alternatives[0]
            findings.append(
                {
                    "producto_buena_vida": item.get("producto", ""),
                    "cantidad_pedida": item.get("cantidad", ""),
                    "actual": current_plan,
                    "alternativas": alternatives,
                    "ahorro_estimado": round(current_plan["costo_total"] - best["costo_total"], 2),
                    "motivo": "Hay otra presentacion con menor costo total o mejor precio unitario sin subir demasiado el total.",
                }
            )
        elif neutral_alternatives:
            neutral_alternatives = sorted(
                neutral_alternatives,
                key=lambda plan: (plan["unidades_a_comprar"], plan["costo_total"], plan["precio_por_base"]),
            )[:3]
            observations.append(
                {
                    "producto_buena_vida": item.get("producto", ""),
                    "cantidad_pedida": item.get("cantidad", ""),
                    "actual": current_plan,
                    "alternativas": neutral_alternatives,
                    "motivo": "Hay una presentacion mas grande del mismo producto, pero no mejora el costo segun el catalogo actual.",
                }
            )

    return {"auditados": audited, "hallazgos": findings, "observaciones": observations}


def audit_cart_with_ai(items: list[dict], local_audit: dict) -> dict:
    findings = local_audit.get("hallazgos", [])[:18]
    observations = local_audit.get("observaciones", [])[:18]
    variant_observations = [
        item for item in observations if "variante distinta" in str(item.get("motivo", "")).lower()
    ]
    if variant_observations and not findings:
        return {
            "ok": True,
            "configured": False,
            "suggestion": {
                "resumen": "Hay equivalencias con variante distinta. Conviene revisar esas equivalencias antes de comparar precios.",
                "acciones": [
                    {
                        "producto": item.get("producto_buena_vida", ""),
                        "recomendacion": f"Revisar equivalencia: el proveedor tiene {item.get('actual', {}).get('nombre', '')}.",
                        "ahorro_estimado": 0,
                        "riesgo": "posible producto distinto",
                    }
                    for item in variant_observations[:6]
                ],
            },
        }
    if not findings and not observations:
        return {
            "ok": True,
            "configured": False,
            "suggestion": {
                "resumen": "No encontre alternativas claramente mejores dentro del catalogo actual del proveedor.",
                "acciones": [],
            },
        }
    messages = [
        {
            "role": "system",
            "content": (
                "Sos auditor de compras mayoristas para una dietetica. "
                "No inventes productos ni precios. Usa solo los hallazgos y observaciones calculadas. "
                "Tu tarea es explicar si conviene cambiar presentaciones para ahorrar, o si hay packs equivalentes sin ahorro. "
                "Responde solo JSON con: resumen, acciones. acciones debe tener producto, recomendacion, ahorro_estimado, riesgo."
            ),
        },
        {
            "role": "user",
            "content": json.dumps(
                {
                    "proveedor": "PROVEEDOR",
                    "hallazgos_calculados": findings,
                    "observaciones_calculadas": observations,
                    "regla_negocio": "Tati confirma. La IA no cambia carrito ni compra.",
                },
                ensure_ascii=False,
            ),
        },
    ]
    return call_chat_completion(messages)


def load_equivalence_lookup(adapter: str) -> dict[str, dict]:
    if not adapter:
        return {}

    with EQUIVALENCES_LOCK:
        if EQUIVALENCES_DB_PATH.exists():
            try:
                payload = json.loads(EQUIVALENCES_DB_PATH.read_text(encoding="utf-8"))
            except json.JSONDecodeError:
                payload = {}
        else:
            payload = None

    if payload is not None:
        lookup: dict[str, dict] = {}
        adapter_key = resolve_provider_key(adapter)
        catalog_index = build_catalog_status_index_from_store(ROOT, adapter)
        for item in payload.get("equivalencias", []):
            if resolve_provider_key(item.get("proveedor_key") or item.get("proveedor", "")) != adapter_key:
                continue
            if not item.get("usable_directo"):
                continue
            if not item.get("producto_proveedor") or not item.get("url_proveedor"):
                continue
            match = match_from_stable_record(item)
            enrich_match_with_catalog_status_from_store(match, catalog_index)
            add_lookup_entry(
                lookup,
                item.get("producto_buena_vida", ""),
                str(item.get("codigo_buena_vida", "") or ""),
                match,
            )
        if lookup:
            return lookup

    if resolve_provider_key(adapter) != "pepino" or not PEPINO_EQUIVALENCES_PATH.exists():
        return {}

    try:
        payload = json.loads(PEPINO_EQUIVALENCES_PATH.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {}

    lookup: dict[str, dict] = {}
    for item in payload.get("equivalencias", []):
        product = item.get("producto_buena_vida", "")
        if not product:
            continue
        estado = item.get("estado", "")
        if estado == "pendiente":
            continue
        match = item.get("match", {}) or {}
        if not match.get("nombre") or not match.get("url"):
            continue
        add_lookup_entry(lookup, product, str(item.get("codigo_buena_vida", "") or ""), {
            "estado": estado,
            "confianza": item.get("confianza", 0),
            "requiere_revision": estado != "sugerido_alto",
            "busqueda_usable": sanitize_search_hint(
                item.get("busqueda_usable", ""),
                match.get("sku", ""),
                match.get("nombre", ""),
            ),
            "product_id": match.get("product_id", ""),
            "sku": match.get("sku", ""),
            "nombre": match.get("nombre", ""),
            "url": match.get("url", ""),
            "precio": match.get("precio", ""),
            "producto_buena_vida": product,
            "codigo_buena_vida": item.get("codigo_buena_vida", ""),
            "origen": "equivalencias_legacy_sugeridas",
        })
    return lookup


def find_equivalence(product_name: str, lookup: dict[str, dict], internal_code: str = "") -> dict | None:
    if internal_code:
        code_key = f"codigo:{normalize_text(internal_code)}"
        if code_key in lookup:
            return lookup[code_key]

    key = normalize_product_key(product_name)
    if key in lookup:
        return lookup[key]

    return None


def match_from_catalog_candidate(item: dict, candidate: dict, provider_id: str) -> dict:
    score = float(candidate.get("score_local", 0) or 0)
    estado = "sugerido_alto" if score >= 0.82 else "sugerido_medio" if score >= 0.62 else "pendiente"
    provider_name = str(candidate.get("nombre", "") or "").strip()
    provider_sku = str(candidate.get("sku", "") or "").strip()
    return {
        "estado": estado,
        "confianza": score,
        "requiere_revision": estado != "sugerido_alto",
        "busqueda_usable": sanitize_search_hint(provider_sku, provider_name, item.get("producto_interno", "")),
        "product_id": candidate.get("product_id", ""),
        "sku": candidate.get("sku", ""),
        "nombre": provider_name,
        "descripcion": str(candidate.get("descripcion") or "").strip(),
        "url": candidate.get("url", ""),
        "precio": candidate.get("precio", ""),
        "package_size": candidate.get("package_size") if isinstance(candidate.get("package_size"), dict) else None,
        "producto_buena_vida": item.get("producto_interno", ""),
        "codigo_buena_vida": item.get("sku_interno", ""),
        "origen": f"catalogo_{provider_key(provider_id)}_aprendido",
    }


def search_hint_from_names(product_name: str, provider_name: str) -> str:
    product_tokens = list(token_set(product_name))
    provider_tokens = token_set(provider_name)
    common = [token for token in product_tokens if token in provider_tokens]
    if common:
        return " ".join(common[:4])
    return " ".join(product_tokens[:4]) or product_name


def suggest_match_from_catalog(item: dict, provider_id: str) -> dict | None:
    """Bug chia 1kg x5u: si pedido 5kg y candidato pack 1kgx5u (=5kg total),
    score tokens lo empata con "CHIA 5KG" suelta. Validar pack_size vs
    cantidad pedida antes de aceptar el best candidate.

    Estrategia:
    - Traer top 5, no solo 1.
    - Por cada uno, computar purchase_plan_for_candidate (cuanto cubre el pack).
    - Penalizar score si el plan da excedente alto (sobra mas del 50% del pedido).
    - Si top-1 y top-2 quedan cerca (delta < 0.08), marcar requiere_revision.
    - Si NO se puede calcular plan pero pedido tiene unidad, marcar dudoso.
    """
    product_name = str(item.get("producto_interno", "") or "")
    if not product_name or not provider_id:
        return None
    candidates = catalog_candidates(product_name, limit=5, provider_id=provider_id)
    if not candidates:
        return None

    requested = requested_quantity(str(item.get("cantidad", "") or ""))
    has_request_unit = bool(requested and requested.get("unit"))

    scored = []
    for cand in candidates:
        score = float(cand.get("score_local", 0) or 0)
        if score < 0.62:
            continue
        plan = purchase_plan_for_candidate(requested, cand) if has_request_unit else None
        penalty = 0.0
        if plan:
            excedente = float(plan.get("excedente", 0) or 0)
            cubierta = float(plan.get("cantidad_cubierta", 0) or 0)
            requested_value = max(cubierta - excedente, 1e-6)
            ratio = excedente / requested_value
            if ratio > 1.0:
                penalty = 0.25
            elif ratio > 0.5:
                penalty = 0.15
            elif ratio > 0.2:
                penalty = 0.05
        scored.append({
            "candidate": cand,
            "score_raw": score,
            "score_adjusted": max(score - penalty, 0.0),
            "plan": plan,
            "penalty": penalty,
        })

    if not scored:
        return None

    scored.sort(key=lambda x: x["score_adjusted"], reverse=True)
    top = scored[0]
    best = top["candidate"]
    match = match_from_catalog_candidate(item, best, provider_id)

    notas = []
    forzar_revision = False

    if top["plan"]:
        excedente = float(top["plan"].get("excedente", 0) or 0)
        cubierta = float(top["plan"].get("cantidad_cubierta", 0) or 0)
        requested_value = max(cubierta - excedente, 1e-6)
        ratio = excedente / requested_value
        if ratio > 0.5:
            notas.append(
                f"Pack cubre {cubierta:g} pero pedido {requested_value:g} ({top['plan']['presentacion'].get('family','?')}). "
                f"Sobra {excedente:g} ({ratio*100:.0f}% extra)."
            )
            forzar_revision = True
    elif has_request_unit:
        notas.append("No se pudo validar pack vs cantidad pedida.")
        forzar_revision = True

    if len(scored) > 1:
        delta = top["score_adjusted"] - scored[1]["score_adjusted"]
        if delta < 0.08:
            notas.append(
                f"Top-2 candidato cercano (delta {delta:.2f}): \"{scored[1]['candidate'].get('nombre','')[:50]}\"."
            )
            forzar_revision = True

    if forzar_revision:
        match["requiere_revision"] = True
        if match.get("estado") == "sugerido_alto":
            match["estado"] = "sugerido_medio"
    if notas:
        match["nota_pack_validation"] = " ".join(notas)

    save_suggested_equivalence(provider_id, item, match)
    return match


def save_suggested_equivalence(provider_id: str, item: dict, match: dict) -> None:
    internal_product = str(item.get("producto_interno") or "").strip()
    internal_code = str(item.get("sku_interno") or "").strip()
    provider_product = str(match.get("nombre") or "").strip()
    provider_url = str(match.get("url") or "").strip()
    if not internal_product or not provider_product:
        return

    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    provider = str(provider_id or "").strip().upper()
    estado = str(match.get("estado") or "pendiente")
    record = {
        "proveedor": provider,
        "proveedor_key": provider_key(provider),
        "codigo_buena_vida": internal_code,
        "producto_buena_vida": internal_product,
        "sku_proveedor": str(match.get("sku") or "").strip(),
        "product_id_proveedor": str(match.get("product_id") or "").strip(),
        "producto_proveedor": provider_product,
        "descripcion_proveedor": str(match.get("descripcion") or "").strip(),
        "url_proveedor": provider_url,
        "precio_referencia": match.get("precio", ""),
        "package_size": match.get("package_size") if isinstance(match.get("package_size"), dict) else None,
        "busqueda_usable": str(match.get("busqueda_usable") or provider_product).strip(),
        "estado": estado,
        "confianza": float(match.get("confianza", 0) or 0),
        "requiere_revision": True,
        "usable_directo": False,
        "origen": match.get("origen", f"catalogo_{resolve_provider_key(provider)}_aprendido"),
        "actualizado_en": now,
    }

    with EQUIVALENCES_LOCK, equivalences_lock_from_store(equivalences_root()):
        db = load_equivalences_db()
        key = equivalence_record_key(provider, internal_code, internal_product)
        records_by_key = {
            equivalence_record_key(existing.get("proveedor", ""), str(existing.get("codigo_buena_vida", "") or ""), existing.get("producto_buena_vida", "")): existing
            for existing in db.get("equivalencias", [])
            if isinstance(existing, dict)
        }
        current = records_by_key.get(key)
        if current and current.get("estado") == "confirmado":
            return
        records_by_key[key] = record
        db["equivalencias"] = sorted(
            records_by_key.values(),
            key=lambda row: (provider_key(row.get("proveedor", "")), normalize_product_key(row.get("producto_buena_vida", ""))),
        )
        db["actualizado_en"] = now
        save_equivalences_db_from_store(equivalences_root(), db)
        append_equivalence_journal_from_store(equivalences_root(), "save_suggested_equivalence", record)


def enrich_payload_with_matches(payload: dict) -> dict:
    payload = upgrade_contract_provider(payload)
    provider_block = payload.get("contract", {}).get("proveedor", {})
    provider_id = provider_block.get("id") or provider_block.get("adaptador", "")
    lookup = load_equivalence_lookup(provider_id)
    for item in payload.get("contract", {}).get("items", []):
        if not isinstance(item, dict):
            continue
        match = find_equivalence(
            item.get("producto_interno", ""),
            lookup,
            str(item.get("sku_interno", "") or ""),
        )
        if match:
            item["match_proveedor"] = match
        else:
            suggested = suggest_match_from_catalog(item, str(provider_id))
            if suggested:
                item["match_proveedor"] = suggested
            else:
                item.pop("match_proveedor", None)
    return payload


def equivalences_root() -> Path:
    return EQUIVALENCES_DB_PATH.parents[1]


def load_equivalences_db() -> dict:
    with EQUIVALENCES_LOCK:
        return load_equivalences_db_from_store(equivalences_root())


def save_confirmed_equivalence(payload: dict) -> dict:
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    provider = str(payload.get("proveedor") or "PROVEEDOR").strip().upper()
    internal_product = str(payload.get("producto_buena_vida") or "").strip()
    internal_code = str(payload.get("codigo_buena_vida") or "").strip()
    provider_product = str(payload.get("producto_proveedor") or "").strip()
    provider_url = str(payload.get("url_proveedor") or "").strip()

    if not internal_product:
        raise ValueError("Falta el producto Buena Vida.")
    if not provider_product and not provider_url:
        raise ValueError("Falta el producto o la URL del proveedor.")

    record = {
        "proveedor": provider,
        "proveedor_key": provider_key(provider),
        "codigo_buena_vida": internal_code,
        "producto_buena_vida": internal_product,
        "proveedor_operativo": payload.get("proveedor_operativo", provider),
        "proveedor_operativo_2": payload.get("proveedor_operativo_2", ""),
        "sku_proveedor": str(payload.get("sku_proveedor") or "").strip(),
        "product_id_proveedor": str(payload.get("product_id_proveedor") or "").strip(),
        "producto_proveedor": provider_product,
        "descripcion_proveedor": str(payload.get("descripcion_proveedor") or "").strip(),
        "url_proveedor": provider_url,
        "precio_referencia": payload.get("precio_referencia", ""),
        "package_size": payload.get("package_size") if isinstance(payload.get("package_size"), dict) else None,
        "busqueda_usable": sanitize_search_hint(
            payload.get("busqueda_usable"),
            payload.get("sku_proveedor"),
            provider_product,
            internal_product,
        ),
        "estado": "confirmado",
        "confianza": 1,
        "requiere_revision": False,
        "usable_directo": True,
        "origen": "confirmado_por_usuario",
        "actualizado_en": now,
    }

    with EQUIVALENCES_LOCK, equivalences_lock_from_store(equivalences_root()):
        db = load_equivalences_db()
        records_by_key = {
            equivalence_record_key(item.get("proveedor", ""), str(item.get("codigo_buena_vida", "") or ""), item.get("producto_buena_vida", "")): item
            for item in db.get("equivalencias", [])
            if isinstance(item, dict)
        }
        records_by_key[equivalence_record_key(provider, internal_code, internal_product)] = record
        db["equivalencias"] = sorted(
            records_by_key.values(),
            key=lambda item: (provider_key(item.get("proveedor", "")), normalize_product_key(item.get("producto_buena_vida", ""))),
        )
        db["actualizado_en"] = now
        save_equivalences_db_from_store(equivalences_root(), db)
        append_equivalence_journal_from_store(equivalences_root(), "save_confirmed_equivalence", record)
    return record


class AssistantHandler(BaseHTTPRequestHandler):
    server_version = "BuenaVidaAssistant/0.1"

    def log_message(self, format: str, *args) -> None:
        return

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        query = parse_qs(parsed.query)
        if parsed.path == "/":
            return self.send_static("index.html")
        if parsed.path.startswith("/static/"):
            return self.send_static(parsed.path.removeprefix("/static/"))
        if parsed.path == "/api/health":
            catalog = load_central_catalog_payload()
            equivalences = load_equivalences_db().get("equivalencias", [])
            providers_config = load_providers_config()
            provider_catalog_counts = {}
            provider_equivalence_counts = {}
            for provider_item in providers_config.get("proveedores", []):
                if not isinstance(provider_item, dict):
                    continue
                provider_id = str(provider_item.get("id") or provider_item.get("adaptador") or "").strip()
                if not provider_id:
                    continue
                provider_catalog_counts[f"catalogo_{provider_id}_productos"] = len(
                    load_catalog_payload(provider_id).get("productos", [])
                )
                provider_key_value = resolve_provider_key(provider_id)
                provider_equivalence_counts[f"equivalencias_{provider_id}_confirmadas"] = len(
                    [
                        item
                        for item in equivalences
                        if isinstance(item, dict)
                        and resolve_provider_key(str(item.get("proveedor_key") or item.get("proveedor") or "")) == provider_key_value
                        and item.get("usable_directo")
                        and not item.get("requiere_revision")
                    ]
                )
            confirmed = [
                item
                for item in equivalences
                if isinstance(item, dict) and item.get("usable_directo") and not item.get("requiere_revision")
            ]
            return self.send_json(
                {
                    "ok": True,
                    "version": self.server_version,
                    "schema_equivalencias": "equivalencias_proveedor.v1",
                    "catalogo_proveedor_productos": len(catalog.get("productos", [])),
                    "equivalencias_confirmadas": len(confirmed),
                    "proveedores_configurados": len(providers_config.get("proveedores", [])),
                    "ai_provider": ai_settings().get("provider", ""),
                    "ai_model": ai_settings().get("model", ""),
                    **provider_catalog_counts,
                    **provider_equivalence_counts,
                }
            )
        if parsed.path == "/api/providers":
            return self.send_json(load_providers_config())
        if parsed.path == "/api/dashboard-session":
            return self.send_json(dashboard_snapshot())
        if parsed.path == "/api/match/batch-sombra":
            provider_q = (query.get("proveedor", [""])[0] or query.get("provider", [""])[0] or "").strip()
            if not provider_q:
                return self.send_json({"ok": False, "error": "Falta proveedor."}, status=400)
            rows = load_sombra_matcheo(provider_q)
            return self.send_json({"ok": True, "proveedor_id": provider_q, "total": len(rows), "propuestas": rows})
        if parsed.path == "/api/catalog/lookup-sku":
            provider_q = (query.get("proveedor", [""])[0] or query.get("provider", [""])[0] or "").strip()
            sku_q = (query.get("sku", [""])[0] or query.get("codigo", [""])[0] or "").strip()
            if not provider_q or not sku_q:
                return self.send_json({"ok": False, "error": "Falta proveedor o sku."}, status=400)
            return self.send_json(lookup_catalog_by_sku(provider_q, sku_q))
        if parsed.path == "/api/dux/products-by-provider":
            provider_q = (query.get("proveedor", [""])[0] or query.get("provider", [""])[0] or "").strip()
            if not provider_q:
                return self.send_json({"ok": False, "error": "Falta proveedor."}, status=400)
            products = buena_vida_products_for_provider(provider_q)
            return self.send_json({"ok": True, "proveedor_id": provider_q, "total": len(products), "productos": products})
        if parsed.path == "/api/matcher/summary":
            matcher_state = load_matcher_state_from_store(ROOT)
            payload = matcher_summary_from_store(matcher_state)
            global_query = query.get("q", [""])[0]
            global_limit_raw = query.get("limit", [""])[0]
            try:
                global_limit = int(global_limit_raw) if global_limit_raw else None
            except ValueError:
                global_limit = None
            payload["catalogo_global"] = build_global_match_catalog_from_store(
                ROOT,
                load_providers_config(),
                query=global_query,
                limit=global_limit,
            )
            order_id = query.get("id", [""])[0]
            if order_id:
                session = load_dashboard_session()
                order_payload = active_order_payload(session, order_id)
                order_items = []
                if isinstance(order_payload, dict):
                    order_items = order_payload.get("contract", {}).get("items", [])
                payload["pedido_activo"] = matcher_summary_for_order_from_store(matcher_state, order_items)
            return self.send_json({"ok": True, "matcher": payload})
        if parsed.path == "/api/equivalences":
            provider_value = query.get("provider", [""])[0]
            status_value = query.get("status", [""])[0]
            search_value = query.get("q", [""])[0]
            rows = equivalence_detail_rows_from_store(ROOT, provider_value, status_value, search_value)
            return self.send_json(
                {
                    "ok": True,
                    "total": len(rows),
                    "equivalencias": rows[:500],
                }
            )
        if parsed.path == "/api/current-order":
            session = load_dashboard_session()
            current_payload = active_order_payload(session, query.get("id", [""])[0])
            if current_payload is None:
                return self.send_json({"ok": False, "error": "Todavia no hay un pedido cargado."}, status=404)
            return self.send_json(current_payload)
        if parsed.path == "/api/catalog/pepino":
            return self.send_json(load_catalog_payload("pepino"))
        if parsed.path in {"/api/catalog/dux", "/api/catalog/buena-vida"}:
            return self.send_json(load_central_catalog_payload())
        if parsed.path == "/api/catalog":
            return self.send_json(load_catalog_payload(query.get("provider", ["pepino"])[0]))
        if parsed.path == "/boletas":
            return self.send_static("boletas.html")
        if parsed.path == "/api/boletas/buscar-producto":
            return self.send_json({
                "ok": True,
                "productos": buscar_productos_boleta(ROOT, query.get("q", [""])[0]),
            })
        if parsed.path == "/api/boletas":
            return self.send_json({"ok": True, "boletas": listar_boletas_pendientes(ROOT)})
        if parsed.path == "/api/boletas/detalle":
            boleta_id = query.get("id", [""])[0]
            try:
                vista = armar_vista_boleta(ROOT, boleta_id)
            except Exception as error:  # noqa: BLE001 - el motivo se muestra en pantalla
                return self.send_json({"ok": False, "error": str(error)}, status=502)
            if vista is None:
                return self.send_json({"ok": False, "error": "No encontre esa boleta."}, status=404)
            return self.send_json({"ok": True, **vista})
        self.send_error(404)

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        if parsed.path == "/api/boletas/quien":
            payload = self.read_json_body()
            resultado = guardar_quien_boleta(
                ROOT,
                str(payload.get("id") or ""),
                payload.get("id_sucursal") or 0,
                payload.get("id_personal") or 0,
            )
            return self.send_json(resultado, status=200 if resultado.get("ok") else 400)
        if parsed.path == "/api/boletas/renglon":
            payload = self.read_json_body()
            resultado = editar_renglon_boleta(
                ROOT,
                str(payload.get("id") or ""),
                payload.get("indice"),
                str(payload.get("accion") or ""),
                str(payload.get("cod_item") or ""),
            )
            return self.send_json(resultado, status=200 if resultado.get("ok") else 400)
        if parsed.path == "/api/boletas/cargar":
            payload = self.read_json_body()
            if payload.get("confirmar") is not True:
                return self.send_json({"ok": False, "error": "Falta confirmar la carga."}, status=400)
            try:
                resultado = cargar_boleta_en_dux(ROOT, str(payload.get("id") or ""))
            except Exception as error:  # noqa: BLE001 - el motivo se muestra en pantalla
                return self.send_json({"ok": False, "error": str(error)}, status=500)
            return self.send_json(resultado, status=200 if resultado.get("ok") else 409)
        if parsed.path == "/api/open-chrome":
            return self.open_chrome()
        if parsed.path == "/api/catalog/pepino/save":
            return self.save_pepino_catalog()
        if parsed.path == "/api/catalog/dux/refresh":
            return self.refresh_dux_catalog()
        if parsed.path == "/api/catalog/save":
            return self.save_catalog()
        if parsed.path == "/api/equivalences/save":
            return self.save_equivalence()
        if parsed.path == "/api/equivalences/undo":
            return self.undo_equivalence()
        if parsed.path == "/api/equivalences/upsert":
            return self.upsert_equivalence()
        if parsed.path == "/api/pedidos/comprado":
            return self.mark_order_purchased()
        if parsed.path == "/api/matcher/refresh":
            return self.refresh_matcher()
        if parsed.path == "/api/matcher/provider-queue":
            return self.prepare_matcher_provider_queue()
        if parsed.path == "/api/catalogs/refresh-all":
            return self.refresh_all_catalogs()
        if parsed.path == "/api/ai/suggest-equivalence":
            return self.suggest_equivalence()
        if parsed.path == "/api/ai/audit-cart":
            return self.audit_cart()
        if parsed.path == "/api/match/decide-quantity":
            return self.decide_quantity()
        if parsed.path == "/api/preheat/run":
            return self.run_preheater()
        if parsed.path == "/api/match/batch-suggest":
            return self.batch_suggest()
        if parsed.path == "/api/equivalences/confirm-batch":
            return self.confirm_batch()
        if parsed.path == "/api/match/clear-sombra":
            return self.clear_sombra()
        if parsed.path == "/api/equivalences/assign-manual":
            return self.assign_manual()
        if parsed.path == "/api/session/reset":
            return self.reset_dashboard_session()
        if parsed.path == "/api/session/activate":
            return self.activate_order()
        if parsed.path == "/api/session/remove-order":
            return self.remove_order()
        if parsed.path == "/api/session/set-analysis":
            return self.set_analysis_requested()

        if parsed.path != "/api/parse-xlsx":
            self.send_error(404)
            return

        query = parse_qs(parsed.query)
        source_name = query.get("filename", ["pedido.xlsx"])[0]
        length = int(self.headers.get("Content-Length", "0"))
        content = self.rfile.read(length)

        if not content:
            self.send_json({"ok": False, "error": "No llego ningun archivo."}, status=400)
            return

        try:
            suffix = Path(source_name).suffix.lower()
            if suffix not in {".xlsx", ".xls"}:
                suffix = ".xlsx"
            with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as temp_file:
                temp_file.write(content)
                temp_path = Path(temp_file.name)

            order = parse_order(temp_path)
            panel_text = order_to_panel_text(order)
            contract = build_contract(order, source_name=source_name)
            response = {
                "ok": True,
                "order": order,
                "contract": contract,
                "panel_text": panel_text,
                "summary": {
                    "proveedor": order.get("proveedor", ""),
                    "fecha": order.get("fecha", ""),
                    "contacto": order.get("contacto", ""),
                    "productos": len(order.get("productos", [])),
                    "adaptador": contract["proveedor"]["adaptador"],
                    "modalidad": contract["proveedor"]["modalidad"],
                },
            }
            response = enrich_payload_with_matches(response)
            record = order_record_from_payload(response)
            session = load_dashboard_session()
            session["orders"] = [item for item in session.get("orders", []) if isinstance(item, dict)]
            session["orders"].append(record)
            session["active_order_id"] = record["order_id"]
            save_dashboard_session(session)
            self.send_json(response)
        except Exception as exc:  # noqa: BLE001
            self.send_json({"ok": False, "error": str(exc)}, status=400)
        finally:
            try:
                temp_path.unlink(missing_ok=True)
            except Exception:
                pass

    def open_chrome(self) -> None:
        payload = self.read_json_body()

        url = str(payload.get("url") or "https://distribuidorapepino.com.ar/shop")
        profile_directory = str(payload.get("profile_directory") or "").strip()
        if not url.startswith(("https://", "http://")):
            self.send_json({"ok": False, "error": "URL invalida."}, status=400)
            return

        chrome_paths = [
            Path(os.environ.get("ProgramFiles", "")) / "Google" / "Chrome" / "Application" / "chrome.exe",
            Path(os.environ.get("ProgramFiles(x86)", "")) / "Google" / "Chrome" / "Application" / "chrome.exe",
            Path(os.environ.get("LocalAppData", "")) / "Google" / "Chrome" / "Application" / "chrome.exe",
        ]

        chrome_path = next((path for path in chrome_paths if path.exists()), None)
        try:
            if chrome_path:
                args = [str(chrome_path)]
                if profile_directory:
                    args.append(f"--profile-directory={profile_directory}")
                args.append(url)
                subprocess.Popen(args, close_fds=True)
            else:
                os.startfile(url)  # type: ignore[attr-defined]
            self.send_json(
                {
                    "ok": True,
                    "opened": url,
                    "browser": "chrome" if chrome_path else "default",
                    "profile_directory": profile_directory,
                }
            )
        except Exception as exc:  # noqa: BLE001
            self.send_json({"ok": False, "error": str(exc)}, status=500)

    def save_pepino_catalog(self) -> None:
        return self.save_catalog(default_provider="pepino")

    def refresh_dux_catalog(self) -> None:
        try:
            with CATALOG_LOCK:
                payload = refresh_central_catalog_from_dux()
        except Exception as exc:  # noqa: BLE001
            self.send_json({"ok": False, "error": str(exc)}, status=400)
            return
        self.send_json(
            {
                "ok": True,
                "proveedor": payload.get("proveedor", "BUENA VIDA"),
                "cantidad": payload.get("cantidad", 0),
                "actualizado_en": payload.get("actualizado_en", ""),
            }
        )

    def save_catalog(self, default_provider: str = "") -> None:
        payload = self.read_json_body()
        provider_id = str(payload.get("provider") or default_provider or "pepino").strip().lower()
        incoming_products = payload.get("productos", [])
        if not isinstance(incoming_products, list):
            self.send_json({"ok": False, "error": "Formato de catalogo invalido."}, status=400)
            return

        forzar = bool(payload.get("forzar") or payload.get("force"))

        with CATALOG_LOCK:
            current = load_catalog_payload(provider_id)
            truncado = None if forzar else scrape_looks_truncated_from_store(
                current.get("productos", []), incoming_products
            )
            if truncado:
                self.send_json(
                    {"ok": False, "error": truncado["motivo"], "detalle": truncado},
                    status=409,
                )
                return
            now_iso = datetime.now(timezone.utc).isoformat(timespec="seconds")
            products = merge_catalog_with_freshness_from_store(
                current.get("productos", []),
                incoming_products,
                now_iso=now_iso,
            )
            fuera_count = sum(1 for p in products if p.get("probable_fuera_de_catalogo"))
            reaparecidos_count = sum(1 for p in products if p.get("reaparecido_pendiente_revision"))
            saved = {
                "ok": True,
                "proveedor": provider_id.upper(),
                "cantidad": len(products),
                "actualizado_en": now_iso,
                "productos": products,
            }
            write_json_atomic(catalog_path_for_provider(provider_id), saved)
            refresh_catalog_refresh_state()
        self.send_json({
            "ok": True,
            "proveedor": provider_id.upper(),
            "cantidad": len(products),
            "guardados": len(incoming_products),
            "probable_fuera_de_catalogo": fuera_count,
            "reaparecidos_pendiente_revision": reaparecidos_count,
        })

    def reset_dashboard_session(self) -> None:
        save_dashboard_session(default_dashboard_session())
        self.send_json({"ok": True, "dashboard": dashboard_snapshot()})

    def activate_order(self) -> None:
        payload = self.read_json_body()
        order_id = str(payload.get("order_id") or "").strip()
        if not order_id:
            self.send_json({"ok": False, "error": "Falta order_id."}, status=400)
            return
        with STATE_LOCK:
            session = load_dashboard_session()
            if not any(isinstance(item, dict) and item.get("order_id") == order_id for item in session.get("orders", [])):
                self.send_json({"ok": False, "error": "No encontré esa pestaña."}, status=404)
                return
            session["active_order_id"] = order_id
            save_dashboard_session(session)
        self.send_json({"ok": True, "dashboard": dashboard_snapshot()})

    def remove_order(self) -> None:
        payload = self.read_json_body()
        order_id = str(payload.get("order_id") or "").strip()
        if not order_id:
            self.send_json({"ok": False, "error": "Falta order_id."}, status=400)
            return
        with STATE_LOCK:
            session = load_dashboard_session()
            orders = [item for item in session.get("orders", []) if isinstance(item, dict) and item.get("order_id") != order_id]
            session["orders"] = orders
            if session.get("active_order_id") == order_id:
                session["active_order_id"] = orders[-1]["order_id"] if orders else ""
            save_dashboard_session(session)
        self.send_json({"ok": True, "dashboard": dashboard_snapshot()})

    def set_analysis_requested(self) -> None:
        payload = self.read_json_body()
        order_id = str(payload.get("order_id") or "").strip()
        requested = bool(payload.get("analysis_requested"))
        with STATE_LOCK:
            session = load_dashboard_session()
            for item in session.get("orders", []):
                if not isinstance(item, dict) or item.get("order_id") != order_id:
                    continue
                item["analysis_requested"] = requested
                save_dashboard_session(session)
                self.send_json({"ok": True, "dashboard": dashboard_snapshot()})
                return
        self.send_json({"ok": False, "error": "No encontré esa pestaña."}, status=404)

    def save_equivalence(self) -> None:
        length = int(self.headers.get("Content-Length", "0"))
        raw = self.rfile.read(length)
        try:
            payload = json.loads(raw.decode("utf-8") or "{}")
            with EQUIVALENCES_LOCK:
                previous_record = find_equivalence_record_from_store(ROOT, payload)
                record = save_confirmed_equivalence_from_store(ROOT, payload)
            build_matcher_state_from_store(ROOT, load_providers_config())
            undo = {
                "proveedor": record.get("proveedor", ""),
                "codigo_buena_vida": record.get("codigo_buena_vida", ""),
                "producto_buena_vida": record.get("producto_buena_vida", ""),
                "saved_actualizado_en": record.get("actualizado_en", ""),
                "saved_fingerprint": equivalence_record_fingerprint_from_store(record),
                "saved_product_id": record.get("product_id_proveedor", ""),
                "saved_url": record.get("url_proveedor", ""),
                "previous_record": previous_record,
            }
            self.send_json({"ok": True, "equivalencia": record, "undo": undo, "matcher": matcher_summary_from_store(load_matcher_state_from_store(ROOT))})
        except json.JSONDecodeError:
            self.send_json({"ok": False, "error": "JSON invalido."}, status=400)
        except Exception as exc:  # noqa: BLE001
            self.send_json({"ok": False, "error": str(exc)}, status=400)

    def undo_equivalence(self) -> None:
        length = int(self.headers.get("Content-Length", "0"))
        raw = self.rfile.read(length)
        try:
            payload = json.loads(raw.decode("utf-8") or "{}")
            with EQUIVALENCES_LOCK:
                result = undo_confirmed_equivalence_from_store(ROOT, payload)
            build_matcher_state_from_store(ROOT, load_providers_config())
            result["matcher"] = matcher_summary_from_store(load_matcher_state_from_store(ROOT))
            self.send_json(result)
        except json.JSONDecodeError:
            self.send_json({"ok": False, "error": "JSON invalido."}, status=400)
        except Exception as exc:  # noqa: BLE001
            self.send_json({"ok": False, "error": str(exc)}, status=409)

    def mark_order_purchased(self) -> None:
        length = int(self.headers.get("Content-Length", "0"))
        try:
            payload = json.loads(self.rfile.read(length).decode("utf-8") or "{}")
        except json.JSONDecodeError:
            return self.send_json({"ok": False, "error": "JSON invalido."}, status=400)
        if not str(payload.get("proveedor") or "").strip():
            return self.send_json({"ok": False, "error": "Falta el proveedor."}, status=400)
        record = {
            "ts": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "clave": str(payload.get("clave") or ""),
            "proveedor": str(payload.get("proveedor") or ""),
            "sucursal": str(payload.get("sucursal") or ""),
            "armado_en": payload.get("armado_en"),
            "comprado_en": payload.get("comprado_en"),
            "total_al_armar": payload.get("total_al_armar"),
        }
        try:
            PURCHASED_ORDERS_PATH.parent.mkdir(parents=True, exist_ok=True)
            with PURCHASED_ORDERS_PATH.open("a", encoding="utf-8") as fp:
                fp.write(json.dumps(record, ensure_ascii=False) + "\n")
        except OSError as exc:
            return self.send_json({"ok": False, "error": f"No pude anotarlo: {exc}"}, status=500)
        self.send_json({"ok": True, "registro": record})

    def upsert_equivalence(self) -> None:
        length = int(self.headers.get("Content-Length", "0"))
        raw = self.rfile.read(length)
        try:
            payload = json.loads(raw.decode("utf-8") or "{}")
            record = upsert_equivalence_record_from_store(ROOT, payload)
            build_matcher_state_from_store(ROOT, load_providers_config())
            self.send_json(
                {
                    "ok": True,
                    "equivalencia": record,
                    "matcher": matcher_summary_from_store(load_matcher_state_from_store(ROOT)),
                }
            )
        except json.JSONDecodeError:
            self.send_json({"ok": False, "error": "JSON invalido."}, status=400)
        except Exception as exc:  # noqa: BLE001
            self.send_json({"ok": False, "error": str(exc)}, status=400)

    def refresh_matcher(self) -> None:
        try:
            payload = refresh_matcher_from_store(ROOT, load_providers_config())
            payload["catalogo_global"] = build_global_match_catalog_from_store(ROOT, load_providers_config())
        except Exception as exc:  # noqa: BLE001
            self.send_json({"ok": False, "error": str(exc)}, status=400)
            return
        self.send_json(payload)

    def prepare_matcher_provider_queue(self) -> None:
        payload = self.read_json_body()
        provider_name = str(payload.get("proveedor") or payload.get("provider") or "").strip()
        if not provider_name:
            self.send_json({"ok": False, "error": "Falta proveedor."}, status=400)
            return

        try:
            queue_payload = build_provider_match_queue(provider_name)
            record = order_record_from_payload(queue_payload)
            record.setdefault("meta", {})
            record["meta"]["queue_kind"] = "provider_match_queue"
            record["meta"]["queue_provider_name"] = provider_name
            record["meta"]["queue_provider_id"] = str(record["meta"].get("proveedor_id") or "")
            record["meta"]["queue_item_count"] = len(queue_payload.get("order", {}).get("productos", []))

            with STATE_LOCK:
                session = load_dashboard_session()
                session["orders"] = [
                    item
                    for item in session.get("orders", [])
                    if not (
                        isinstance(item, dict)
                        and item.get("meta", {}).get("queue_kind") == "provider_match_queue"
                        and str(item.get("meta", {}).get("queue_provider_id") or "") == str(record["meta"].get("queue_provider_id") or "")
                    )
                ]
                session["orders"].append(record)
                session["active_order_id"] = record["order_id"]
                save_dashboard_session(session)

            self.send_json(
                {
                    "ok": True,
                    "queue": {
                        "proveedor": provider_name,
                        "productos": record["meta"].get("productos", 0),
                        "order_id": record["order_id"],
                        "source_name": record["meta"].get("source_name", ""),
                    },
                    "dashboard": dashboard_snapshot(),
                }
            )
        except Exception as exc:  # noqa: BLE001
            self.send_json({"ok": False, "error": str(exc)}, status=400)

    def refresh_all_catalogs(self) -> None:
        payload = refresh_catalog_refresh_state()
        self.send_json({"ok": True, "catalog_refresh": payload, "dashboard": dashboard_snapshot()})

    def suggest_equivalence(self) -> None:
        length = int(self.headers.get("Content-Length", "0"))
        raw = self.rfile.read(length)
        try:
            payload = json.loads(raw.decode("utf-8") or "{}")
        except json.JSONDecodeError:
            self.send_json({"ok": False, "error": "JSON invalido."}, status=400)
            return

        item = payload.get("item", {})
        if not isinstance(item, dict) or not item.get("producto"):
            self.send_json({"ok": False, "error": "Falta producto pendiente."}, status=400)
            return

        provider_id = str(payload.get("provider") or payload.get("proveedor") or "pepino")
        candidates = catalog_candidates(str(item.get("producto", "")), limit=25, provider_id=provider_id)
        ai_result = suggest_with_ai(item, candidates)
        self.send_json(
            {
                "ok": True,
                "producto": item.get("producto", ""),
                "cantidad": item.get("cantidad", ""),
                "candidatos_locales": candidates[:10],
                "ia": ai_result,
            }
        )

    def audit_cart(self) -> None:
        length = int(self.headers.get("Content-Length", "0"))
        raw = self.rfile.read(length)
        try:
            payload = json.loads(raw.decode("utf-8") or "{}")
        except json.JSONDecodeError:
            self.send_json({"ok": False, "error": "JSON invalido."}, status=400)
            return

        items = payload.get("items", [])
        if not isinstance(items, list):
            self.send_json({"ok": False, "error": "Falta lista de productos."}, status=400)
            return

        local_audit = audit_cart_locally(items)
        ai_result = audit_cart_with_ai(items, local_audit)
        self.send_json(
            {
                "ok": True,
                "proveedor": str(payload.get("provider") or payload.get("proveedor") or "PROVEEDOR").strip().upper(),
                "auditados": local_audit.get("auditados", 0),
                "hallazgos": local_audit.get("hallazgos", []),
                "observaciones": local_audit.get("observaciones", []),
                "ia": ai_result,
                "nota": "Auditoria informativa: no modifica carrito ni equivalencias.",
            }
        )

    def decide_quantity(self) -> None:
        payload = self.read_json_body()
        item_producto = str(payload.get("item_producto") or payload.get("producto") or "").strip()
        item_cantidad = str(payload.get("item_cantidad") or payload.get("cantidad") or "").strip()
        candidate_nombre = str(payload.get("candidate_nombre") or payload.get("candidato") or "").strip()
        stock_max_raw = payload.get("stock_max")
        try:
            stock_max = int(stock_max_raw) if stock_max_raw not in (None, "", 0, "0") else None
        except (TypeError, ValueError):
            stock_max = None
        if not item_cantidad or not candidate_nombre:
            self.send_json(
                {"ok": False, "error": "Falta item_cantidad o candidate_nombre."},
                status=400,
            )
            return
        result = decide_purchase_units(item_producto, item_cantidad, candidate_nombre, stock_max)
        self.send_json({"ok": True, **result})

    def run_preheater(self) -> None:
        from precalentador import precalentar_todos
        try:
            result = precalentar_todos()
            self.send_json(result)
        except Exception as exc:
            self.send_json({"ok": False, "error": str(exc)}, status=500)

    def batch_suggest(self) -> None:
        payload = self.read_json_body()
        provider_id = str(payload.get("proveedor_id") or payload.get("provider") or "").strip()
        items_raw = payload.get("items")
        use_ia = bool(payload.get("use_ia", True))
        if not provider_id or not isinstance(items_raw, list) or not items_raw:
            self.send_json({"ok": False, "error": "Falta proveedor_id o items."}, status=400)
            return
        try:
            result = batch_suggest_matches(provider_id, items_raw, use_ia=use_ia)
            self.send_json(result)
        except Exception as exc:
            self.send_json({"ok": False, "error": str(exc)}, status=500)

    def confirm_batch(self) -> None:
        payload = self.read_json_body()
        provider_id = str(payload.get("proveedor_id") or payload.get("provider") or "").strip()
        decisiones = payload.get("decisiones")
        if not provider_id or not isinstance(decisiones, list):
            self.send_json({"ok": False, "error": "Falta proveedor_id o decisiones."}, status=400)
            return
        try:
            result = confirm_batch_decisions(provider_id, decisiones)
            self.send_json(result)
        except Exception as exc:
            self.send_json({"ok": False, "error": str(exc)}, status=500)

    def clear_sombra(self) -> None:
        payload = self.read_json_body()
        provider_id = str(payload.get("proveedor_id") or payload.get("provider") or "").strip()
        if not provider_id:
            self.send_json({"ok": False, "error": "Falta proveedor_id."}, status=400)
            return
        try:
            result = clear_sombra_matcheo(provider_id)
            self.send_json(result)
        except Exception as exc:
            self.send_json({"ok": False, "error": str(exc)}, status=500)

    def assign_manual(self) -> None:
        payload = self.read_json_body()
        provider_id = str(payload.get("proveedor_id") or payload.get("provider") or "").strip()
        producto_bv = str(payload.get("producto_buena_vida") or "").strip()
        codigo_bv = str(payload.get("codigo_buena_vida") or "").strip()
        sku = str(payload.get("sku_proveedor") or payload.get("codigo_proveedor") or "").strip()
        nombre_override = str(payload.get("nombre_proveedor_override") or "").strip()
        url_override = str(payload.get("url_proveedor_override") or "").strip()
        if not provider_id:
            self.send_json({"ok": False, "error": "Falta proveedor_id."}, status=400)
            return
        try:
            result = assign_manual_equivalence(
                provider_id, producto_bv, codigo_bv, sku, nombre_override, url_override
            )
            self.send_json(result, status=200 if result.get("ok") else 400)
        except Exception as exc:
            self.send_json({"ok": False, "error": str(exc)}, status=500)

    def read_json_body(self) -> dict:
        length = int(self.headers.get("Content-Length", "0"))
        raw = self.rfile.read(length)
        if not raw:
            return {}
        try:
            payload = json.loads(raw.decode("utf-8") or "{}")
        except json.JSONDecodeError:
            return {}
        return payload if isinstance(payload, dict) else {}

    def send_static(self, relative_name: str) -> None:
        safe_name = relative_name.strip("/").replace("\\", "/")
        path = (STATIC_DIR / safe_name).resolve()
        if not str(path).startswith(str(STATIC_DIR.resolve())) or not path.exists() or not path.is_file():
            self.send_error(404)
            return

        content_type = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
        data = path.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", content_type + "; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def send_json(self, payload: dict, status: int = 200) -> None:
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


def find_server(start_port: int) -> tuple[ThreadingHTTPServer, int]:
    for port in range(start_port, start_port + 10):
        try:
            return ThreadingHTTPServer(("127.0.0.1", port), AssistantHandler), port
        except OSError:
            continue
    raise RuntimeError("No encontre un puerto libre para iniciar el asistente.")


def load_catalog_payload(provider_id: str = "pepino") -> dict:
    with CATALOG_LOCK:
        return load_catalog_payload_from_store(ROOT, provider_id)


def catalog_product_key(product: dict) -> str:
    return catalog_product_key_from_store(product)


def main() -> int:
    parser = argparse.ArgumentParser(description="Asistente local Buena Vida.")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--open", action="store_true")
    args = parser.parse_args()

    server, port = find_server(args.port)
    url = f"http://{args.host}:{port}/"
    save_server_runtime(port=port, host=args.host)
    if args.open:
        threading.Timer(0.8, lambda: webbrowser.open(url)).start()

    print(f"Asistente Buena Vida abierto en {url}")
    if port != args.port:
        print(f"Puerto preferido ocupado. Se usó {port} en lugar de {args.port}.")
    print("Cerrar esta ventana cuando termines de usarlo.")
    server.serve_forever()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
