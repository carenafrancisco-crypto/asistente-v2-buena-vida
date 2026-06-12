from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from provider_registry import provider_slug


def iso_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def default_dashboard_session() -> dict:
    return {
        "schema_version": "asistente_dashboard.v1",
        "active_order_id": "",
        "orders": [],
        "actualizado_en": iso_now(),
    }


def order_id_for_payload(payload: dict) -> str:
    provider_id = str(payload.get("contract", {}).get("proveedor", {}).get("id") or "proveedor").strip() or "proveedor"
    source_name = str(payload.get("contract", {}).get("origen", {}).get("archivo") or payload.get("summary", {}).get("proveedor") or "pedido")
    source_key = provider_slug(source_name) or "pedido"
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")
    return f"{provider_slug(provider_id) or 'proveedor'}-{source_key}-{timestamp}"


def order_record_from_payload(payload: dict) -> dict:
    summary = payload.get("summary", {}) if isinstance(payload.get("summary"), dict) else {}
    provider = payload.get("contract", {}).get("proveedor", {}) if isinstance(payload.get("contract", {}).get("proveedor"), dict) else {}
    return {
        "order_id": order_id_for_payload(payload),
        "loaded_at": iso_now(),
        "analysis_requested": False,
        "payload": payload,
        "meta": {
            "proveedor": provider.get("nombre") or summary.get("proveedor") or "",
            "proveedor_id": provider.get("id") or "",
            "source_name": payload.get("contract", {}).get("origen", {}).get("archivo") or "",
            "modalidad": provider.get("modalidad") or summary.get("modalidad") or "",
            "channel": provider.get("channel") or "",
            "engine": provider.get("engine") or "",
            "adaptador": provider.get("adaptador") or summary.get("adaptador") or "",
            "flow_type": provider.get("flow_type") or "",
            "output_format": provider.get("output_format") or "",
            "accion_principal": provider.get("accion_principal") or "",
            "productos": summary.get("productos") or len(payload.get("order", {}).get("productos", [])),
            "fecha": summary.get("fecha") or "",
            "estado_config": provider.get("estado_config") or "",
        },
    }


def upgrade_legacy_session_payload(payload: dict) -> dict:
    if not isinstance(payload, dict):
        return default_dashboard_session()
    if payload.get("schema_version") == "asistente_dashboard.v1" and isinstance(payload.get("orders"), list):
        payload.setdefault("active_order_id", "")
        payload.setdefault("actualizado_en", iso_now())
        return payload
    if payload.get("ok") and payload.get("contract"):
        record = order_record_from_payload(payload)
        return {
            "schema_version": "asistente_dashboard.v1",
            "active_order_id": record["order_id"],
            "orders": [record],
            "actualizado_en": iso_now(),
        }
    return default_dashboard_session()


def load_dashboard_session(session_path: Path, fallback_order_path: Path) -> dict:
    if session_path.exists():
        try:
            return upgrade_legacy_session_payload(json.loads(session_path.read_text(encoding="utf-8")))
        except json.JSONDecodeError:
            pass

    if fallback_order_path.exists():
        try:
            return upgrade_legacy_session_payload(json.loads(fallback_order_path.read_text(encoding="utf-8")))
        except json.JSONDecodeError:
            pass

    return default_dashboard_session()


def save_dashboard_session(
    session: dict,
    session_path: Path,
    current_order_path: Path,
    write_json_atomic,
) -> tuple[dict, dict | None]:
    session["actualizado_en"] = iso_now()
    active_id = str(session.get("active_order_id") or "")
    active_record = next((item for item in session.get("orders", []) if item.get("order_id") == active_id), None)
    current_payload = active_record.get("payload") if isinstance(active_record, dict) else None
    write_json_atomic(session_path, session)
    if current_payload:
        write_json_atomic(current_order_path, current_payload)
    return session, current_payload


def active_order_payload(session: dict, enrich_payload, order_id: str = "") -> dict | None:
    target_id = order_id or str(session.get("active_order_id") or "")
    for record in session.get("orders", []):
        if not isinstance(record, dict):
            continue
        if target_id and record.get("order_id") != target_id:
            continue
        payload = record.get("payload")
        if isinstance(payload, dict):
            return enrich_payload(payload)
    return None


def dashboard_analysis_summary(session: dict, load_catalog_payload, providers_config: dict) -> dict:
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

    all_ready_catalog = []
    all_missing_catalog = []
    providers = providers_config.get("proveedores", []) if isinstance(providers_config, dict) else []
    for provider in providers:
        if not isinstance(provider, dict):
            continue
        provider_id = str(provider.get("id") or "").strip()
        if not provider_id:
            continue
        provider_name = str(provider.get("nombre") or provider_id or "Proveedor")
        catalog = load_catalog_payload(provider_id)
        item = {
            "proveedor": provider_name,
            "proveedor_id": provider_id,
            "catalogo_productos": len(catalog.get("productos", [])),
        }
        if item["catalogo_productos"] > 0:
            all_ready_catalog.append(item)
        else:
            all_missing_catalog.append(item)

    return {
        "selected_orders": selected,
        "selected_providers": sorted(selected_providers),
        "catalog_ready": ready_catalog,
        "catalog_missing": missing_catalog,
        "catalog_ready_all": all_ready_catalog,
        "catalog_missing_all": all_missing_catalog,
        "all_providers_count": len(all_ready_catalog) + len(all_missing_catalog),
        "can_compare_prices": len(ready_catalog) >= 2,
        "can_compare_prices_all": len(all_ready_catalog) >= 2,
        "summary": (
            "Listo para comparar precios con los catalogos cargados."
            if len(all_ready_catalog) >= 2
            else "Hace falta tener al menos dos catalogos cargados para comparar precios."
        ),
    }


def dashboard_snapshot(session: dict, enrich_payload, load_catalog_payload, providers_config: dict) -> dict:
    orders = []
    for record in session.get("orders", []):
        if not isinstance(record, dict):
            continue
        orders.append({
            "order_id": record.get("order_id", ""),
            "loaded_at": record.get("loaded_at", ""),
            "analysis_requested": bool(record.get("analysis_requested")),
            "meta": record.get("meta", {}),
            "payload": enrich_payload(record.get("payload", {})) if isinstance(record.get("payload"), dict) else {},
        })
    return {
        "ok": True,
        "session": {
            "schema_version": session.get("schema_version", "asistente_dashboard.v1"),
            "active_order_id": session.get("active_order_id", ""),
            "actualizado_en": session.get("actualizado_en", ""),
            "orders": orders,
        },
        "analysis": dashboard_analysis_summary(session, load_catalog_payload, providers_config),
        "providers_config": providers_config,
    }
