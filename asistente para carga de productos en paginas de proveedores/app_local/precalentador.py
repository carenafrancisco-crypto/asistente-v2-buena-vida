"""Precalentador de catalogos. Detecta pack-sizes via regex y persiste reglas
en pack_sizes_aprendidos.jsonl, sin gastar IA.

Uso:
    from app_local.precalentador import precalentar_todos
    stats = precalentar_todos()

Solo persiste cuando hay multi-pack claro:
    - family='unidad' con kind='units_only' (ej "BARRAS x 10u")
    - multiplier > 1 (ej "CHIA 1KG X 5U" -> 5kg total)

NO persiste peso unitario sin multi-pack (ej "GALLETITAS 200G"), porque la
capa 1 (package_size_from_title en runtime) lo resuelve igual sin necesidad
de regla aprendida.
"""

from __future__ import annotations

import json
from pathlib import Path
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parent.parent
CATALOGOS_DIR = ROOT / "datos"
LEARNED_PACK_SIZES_PATH = CATALOGOS_DIR / "pack_sizes_aprendidos.jsonl"


def _candidate_lookup_key(name: str) -> str:
    from server import normalize_text
    return normalize_text(str(name or ""))


def _load_existing_keys() -> set[str]:
    """Lee el jsonl existente para no re-grabar reglas que ya estan."""
    keys: set[str] = set()
    if not LEARNED_PACK_SIZES_PATH.exists():
        return keys
    try:
        with LEARNED_PACK_SIZES_PATH.open("r", encoding="utf-8") as fp:
            for line in fp:
                try:
                    rec = json.loads(line)
                except json.JSONDecodeError:
                    continue
                key = rec.get("candidate_key") or _candidate_lookup_key(rec.get("candidate_nombre", ""))
                if key:
                    keys.add(key)
    except OSError:
        pass
    return keys


def _is_clear_multipack(package: dict) -> bool:
    """True si package_size_from_title detecto multi-pack inequivoco."""
    if not isinstance(package, dict):
        return False
    if package.get("kind") == "units_only":
        return True
    if int(package.get("multiplier", 1) or 1) > 1:
        return True
    return False


def precalentar_proveedor(catalogo_path: Path, existing_keys: set[str]) -> dict:
    """Recorre un catalogo, detecta packs, persiste reglas nuevas."""
    from server import package_size_from_title, persist_learned_pack_size

    try:
        catalogo = json.loads(catalogo_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return {
            "ok": False,
            "catalogo": catalogo_path.name,
            "error": str(exc),
            "total": 0,
            "nuevas_reglas": 0,
            "ya_aprendidas": 0,
            "sin_pack_detectado": 0,
            "peso_unitario_skip": 0,
        }

    productos = catalogo.get("productos") or []
    proveedor = catalogo.get("proveedor") or catalogo_path.stem
    stats = {
        "ok": True,
        "catalogo": catalogo_path.name,
        "proveedor": proveedor,
        "total": len(productos),
        "nuevas_reglas": 0,
        "ya_aprendidas": 0,
        "sin_pack_detectado": 0,
        "peso_unitario_skip": 0,
        "ejemplos_aprendidos": [],
    }

    for prod in productos:
        nombre = str(prod.get("nombre") or prod.get("titulo") or "").strip()
        if not nombre:
            stats["sin_pack_detectado"] += 1
            continue
        key = _candidate_lookup_key(nombre)
        if key in existing_keys:
            stats["ya_aprendidas"] += 1
            continue
        package = package_size_from_title(nombre)
        if not package:
            stats["sin_pack_detectado"] += 1
            continue
        if not _is_clear_multipack(package):
            stats["peso_unitario_skip"] += 1
            continue
        persist_learned_pack_size(
            nombre,
            package,
            source="preheater_regex",
            confidence=0.93,
            extra={"detected_kind": package.get("kind") or "multipack", "multiplier": package.get("multiplier", 1)},
        )
        existing_keys.add(key)
        stats["nuevas_reglas"] += 1
        if len(stats["ejemplos_aprendidos"]) < 5:
            stats["ejemplos_aprendidos"].append({
                "nombre": nombre,
                "package": {k: package.get(k) for k in ("value", "family", "multiplier", "kind")},
            })

    return stats


def precalentar_todos() -> dict:
    inicio = datetime.now(timezone.utc).isoformat()
    existing_keys = _load_existing_keys()
    pre_existentes = len(existing_keys)
    catalogos = sorted(CATALOGOS_DIR.glob("catalogo_*_aprendido.json"))
    resultados = []
    total_productos = 0
    total_nuevas = 0
    for path in catalogos:
        stats = precalentar_proveedor(path, existing_keys)
        resultados.append(stats)
        total_productos += stats.get("total", 0)
        total_nuevas += stats.get("nuevas_reglas", 0)
    fin = datetime.now(timezone.utc).isoformat()
    return {
        "ok": True,
        "inicio": inicio,
        "fin": fin,
        "catalogos_procesados": len(resultados),
        "total_productos": total_productos,
        "reglas_existentes_antes": pre_existentes,
        "reglas_nuevas": total_nuevas,
        "reglas_totales_ahora": len(existing_keys),
        "por_proveedor": resultados,
    }
