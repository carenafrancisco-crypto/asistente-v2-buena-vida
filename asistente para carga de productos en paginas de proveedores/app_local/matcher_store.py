from __future__ import annotations

import functools
import json
import hashlib
import msvcrt
import os
import re
import threading
import time
import unicodedata
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

from catalog_store import load_catalog_payload
from provider_registry import provider_slug


EQUIVALENCES_DB_FILENAME = "equivalencias_proveedores.json"
MATCHER_STATE_FILENAME = "matcheador_productos.json"
LEGACY_PEPINO_EQ_FILENAME = "equivalencias_pepino_sugeridas.json"
EQUIVALENCES_BACKUP_DIRNAME = "equivalencias_proveedores"
EQUIVALENCES_JOURNAL_FILENAME = "equivalencias_proveedores.journal.jsonl"


def iso_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def equivalence_record_fingerprint(record: dict) -> str:
    encoded = json.dumps(record, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def repair_mojibake_text(value: str) -> str:
    text = str(value or "")
    if "Ã" not in text and "Â" not in text:
        return text
    try:
        return text.encode("latin1").decode("utf-8")
    except UnicodeError:
        return text


def normalize_text(value: str) -> str:
    value = repair_mojibake_text(value)
    value = unicodedata.normalize("NFD", str(value or ""))
    value = "".join(char for char in value if unicodedata.category(char) != "Mn").lower()
    value = re.sub(r"[^a-z0-9\s]", " ", value)
    return re.sub(r"\s+", " ", value).strip()


def normalize_product_key(value: str) -> str:
    text = normalize_text(value)
    text = re.sub(r"\bx\s*100\s*g\b", " ", text)
    text = re.sub(r"\b100\s*g\b", " ", text)
    text = re.sub(r"\b1\s*k\b", "1kg", text)
    # La R suelta al final es basura del sistema, no parte del nombre: queda cuando se le
    # borra el "X100G" a "CACAO AMARGO ALCALINO X100GR" y sobra la R. Criterio C-005 de
    # Tati: "debe ser porque el asistente borra X100G pero la R no. ignorala".
    # Solo la ULTIMA, y solo si esta sola: en el medio puede ser parte del nombre.
    text = re.sub(r"\sr$", "", text)
    return re.sub(r"\s+", " ", text).strip()


def provider_key(value: str) -> str:
    return normalize_text(value).replace(" ", "").replace("-", "")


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


def add_lookup_entry(lookup: dict[str, dict], product: str, code: str, match: dict) -> None:
    # Una confirmada no la pisa una sugerida del mismo nombre: el 2026-10-30 equivalencias
    # recien confirmadas (por codigo) quedaban tapadas por sugeridas viejas (por nombre).
    def poner(clave: str) -> None:
        previo = lookup.get(clave)
        if previo and previo.get("estado") == "confirmado" and match.get("estado") != "confirmado":
            return
        lookup[clave] = match

    if code:
        poner(f"codigo:{normalize_text(code)}")
    if product:
        poner(normalize_product_key(product))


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
        "metodo_busqueda": str(item.get("metodo_busqueda") or "").strip().lower(),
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
        "probable_fuera_de_catalogo": False,
        "ultima_vez_visto": "",
        "reaparecido_pendiente_revision": False,
    }


def build_catalog_status_index(root: Path, provider_id: str) -> dict:
    catalog = load_catalog_payload(root, provider_id).get("productos", [])
    index: dict[str, dict] = {}
    for product in catalog:
        if not isinstance(product, dict):
            continue
        status = {
            "probable_fuera_de_catalogo": bool(product.get("probable_fuera_de_catalogo")),
            "ultima_vez_visto": str(product.get("ultima_vez_visto") or ""),
            "reaparecido_pendiente_revision": bool(product.get("reaparecido_pendiente_revision")),
        }
        for field in ("product_id", "sku"):
            value = str(product.get(field) or "").strip()
            if value:
                index[f"{field}:{value}"] = status
        url = str(product.get("url") or "").strip()
        if url:
            index[f"url:{url}"] = status
    return index


def enrich_match_with_catalog_status(match: dict, catalog_index: dict) -> dict:
    if not match or not catalog_index:
        return match
    for field in ("product_id", "sku"):
        value = str(match.get(field) or "").strip()
        if value:
            status = catalog_index.get(f"{field}:{value}")
            if status:
                match.update(status)
                return match
    url = str(match.get("url") or "").strip()
    if url:
        status = catalog_index.get(f"url:{url}")
        if status:
            match.update(status)
    return match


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
    return {token for token in normalize_text(value).split() if len(token) > 1 and token not in stop_words}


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
        for token in normalize_text(value).split()
        if len(token) > 1 and token not in stop_words and not token.isdigit()
    ]


def likely_brand_tokens(value: str) -> list[str]:
    tokens = ordered_tokens(value)
    if not tokens:
        return []
    if len(tokens) >= 2 and len(tokens[0]) <= 3:
        return tokens[:2]
    return tokens[:1]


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


# UNICA version de esta funcion. server.py la importa de aca.
# Antes habia una copia en cada modulo y se arreglaba solo una: el 2026-09-13 la de
# matcher_store leia "x 0.5 kg" como 5 kg mientras la de server ya estaba corregida,
# y 70 registros quedaron con el tamano mal guardado.
def package_size_from_title(title: str) -> dict | None:
    # normalize_text borra el separador decimal ("x 0.5 kg" -> "x 0 5 kg"), y el patron
    # de abajo terminaba leyendo "5 kg" donde dice medio kilo. Se protege el decimal con
    # un marcador alfanumerico, que sobrevive el normalizado, y se restaura despues.
    text = normalize_text(re.sub(r"(?<=\d)[.,](?=\d)", "QDECQ", title)).replace("qdecq", ".")
    amount_pattern = re.compile(
        r"(?:^|\s|x)([0-9]+(?:[,.][0-9]+)?)\s*"
        r"(kg|kgs|kilo|kilos|g|gr|grs|l|lt|lts|litro|litros|ml|cc)\b"
    )
    amounts = []
    for match in amount_pattern.finditer(text):
        value = float(match.group(1).replace(",", "."))
        unit = normalize_unit(match.group(2))
        base = to_base_amount(value, unit)
        if base:
            amounts.append(base)

    units_match = re.search(
        r"x\s*([0-9]+)\s*(unidades|unidad|unid|uni|un|u|caps|capsulas|saches|saquitos|sobres|bolsitas|barras|barritas|tabletas|comprimidos)\b",
        text,
    )
    # "CAJA X 200 G" es una caja de 200 GRAMOS, no de 200 unidades. Sin el lookahead el
    # multiplicador quedaba en 200 y un pote de 230g se leia como 52,9 kg. Medido:
    # 154 productos de catalogo y 50 equivalencias con el tamano inflado asi.
    pack_match = re.search(
        r"\b(?:pack|caja|estuche|blister|display|pote|frasco)\s*(?:de|x)?\s*([0-9]+)\b"
        r"(?!\s*(?:kg|kgs|kilo|kilos|g|gr|grs|l|lt|lts|litro|litros|ml|cc)\b)",
        text,
    )

    if not amounts:
        units_value = None
        if units_match:
            units_value = int(units_match.group(1))
        elif pack_match:
            units_value = int(pack_match.group(1))
        if not units_value:
            return None
        return {
            "value": float(units_value),
            "family": "unidad",
            "multiplier": units_value,
            "title": title,
            "kind": "units_only",
        }

    multiplier = 1
    if units_match:
        multiplier = int(units_match.group(1))
    elif pack_match:
        multiplier = int(pack_match.group(1))
    selected = amounts[0]
    return {
        "value": selected["value"] * multiplier,
        "family": selected["family"],
        "multiplier": multiplier,
        "title": title,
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
    return round(score, 4)


def catalog_candidates_from_products(product: str, products: list[dict], limit: int = 25) -> list[dict]:
    scored = []
    for candidate in products:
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


def catalog_candidates(root: Path, product: str, limit: int = 25, provider_id: str = "pepino") -> list[dict]:
    catalog = load_catalog_payload(root, provider_id).get("productos", [])
    return catalog_candidates_from_products(product, catalog, limit=limit)


def matcher_state_path(root: Path) -> Path:
    return root / "datos" / MATCHER_STATE_FILENAME


def equivalences_db_path(root: Path) -> Path:
    return root / "datos" / EQUIVALENCES_DB_FILENAME


def equivalences_backup_dir(root: Path) -> Path:
    return root / "datos" / "backups" / EQUIVALENCES_BACKUP_DIRNAME


def equivalences_journal_path(root: Path) -> Path:
    return root / "datos" / EQUIVALENCES_JOURNAL_FILENAME


def legacy_pepino_equivalences_path(root: Path) -> Path:
    return root / "datos" / LEGACY_PEPINO_EQ_FILENAME


def write_json_atomic(path: Path, payload: dict, strict: bool = False) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp_path = path.with_suffix(path.suffix + ".tmp")
    temp_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    last_error: Exception | None = None
    for attempt in range(12 if strict else 6):
        try:
            temp_path.replace(path)
            return
        except PermissionError as exc:
            last_error = exc
            time.sleep(0.15 * (attempt + 1))
    if strict:
        # Nunca escribir en el lugar: si se corta a la mitad, el archivo queda roto.
        raise PermissionError(f"No se pudo reemplazar {path.name} (otro programa lo tiene abierto). No se escribio nada.") from last_error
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


def prune_backup_files(files: list[Path], keep: int = 120) -> None:
    if len(files) <= keep:
        return
    for old_file in files[:-keep]:
        try:
            old_file.unlink()
        except OSError:
            continue


def backup_equivalences_db(root: Path) -> None:
    source = equivalences_db_path(root)
    if not source.exists():
        return
    backup_dir = equivalences_backup_dir(root).resolve()
    # Las copias quedan a mas de 260 caracteres en la PC de siempre y Windows no las escribia
    # (fallaba sin avisar desde 2026-05). El prefijo \\?\ habilita las rutas largas.
    if os.name == "nt" and not str(backup_dir).startswith("\\\\?\\"):
        backup_dir = Path("\\\\?\\" + str(backup_dir))
    backup_dir.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    snapshot_path = backup_dir / f"equivalencias_{timestamp}.json"
    snapshot_text = source.read_text(encoding="utf-8")
    snapshot_path.write_text(snapshot_text, encoding="utf-8")
    (backup_dir / "equivalencias_latest.json").write_text(snapshot_text, encoding="utf-8")
    backups = sorted(
        [
            path
            for path in backup_dir.glob("equivalencias_*.json")
            if path.name != "equivalencias_latest.json"
        ],
        key=lambda item: item.name,
    )
    prune_backup_files(backups)


def append_equivalence_journal(root: Path, action: str, record: dict) -> None:
    journal_path = equivalences_journal_path(root)
    journal_path.parent.mkdir(parents=True, exist_ok=True)
    event = {
        "timestamp": iso_now(),
        "action": action,
        "proveedor": str(record.get("proveedor") or "").strip(),
        "proveedor_key": str(record.get("proveedor_key") or "").strip(),
        "codigo_buena_vida": str(record.get("codigo_buena_vida") or "").strip(),
        "producto_buena_vida": str(record.get("producto_buena_vida") or "").strip(),
        "estado": str(record.get("estado") or "").strip(),
        "sku_proveedor": str(record.get("sku_proveedor") or "").strip(),
        "product_id_proveedor": str(record.get("product_id_proveedor") or "").strip(),
        "producto_proveedor": str(record.get("producto_proveedor") or "").strip(),
        "url_proveedor": str(record.get("url_proveedor") or "").strip(),
        "busqueda_usable": str(record.get("busqueda_usable") or "").strip(),
    }
    with journal_path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(event, ensure_ascii=False) + "\n")


class EquivalencesCorruptError(RuntimeError):
    """El archivo de equivalencias existe pero no se puede leer. No se escribe nada encima."""


class EquivalencesShrinkError(RuntimeError):
    """Una escritura iba a dejar menos equivalencias de las que hay, sin borrado explicito."""


_EQ_THREAD_LOCK = threading.RLock()
_EQ_FILE_LOCKS: dict[str, list] = {}
# Cantidad de registros del archivo tal como se leyo/escribio por ultima vez: (mtime_ns, tamanio, cantidad).
_EQ_KNOWN_COUNTS: dict[str, tuple[int, int, int]] = {}
# Al cargar un pedido se guarda una vez por producto: un backup de 6,7 MB en cada guardado barreria
# los 120 rotativos en un par de pedidos. Entre backups manda el journal.
EQUIVALENCES_BACKUP_MIN_SECONDS = 600


def equivalences_lock_path(root: Path) -> Path:
    return root / "datos" / "equivalencias_proveedores.lock"


@contextmanager
def equivalences_lock(root: Path, timeout: float = 120.0):
    """Candado entre procesos (server, aprender-proveedor.py, ...) para leer-modificar-guardar.

    Reentrante dentro del proceso: el candado de archivo se toma solo la primera vez.
    """
    key = str(equivalences_lock_path(root).resolve())
    with _EQ_THREAD_LOCK:
        entry = _EQ_FILE_LOCKS.get(key)
        if entry is None:
            lock_path = equivalences_lock_path(root)
            lock_path.parent.mkdir(parents=True, exist_ok=True)
            handle = open(lock_path, "a+b")
            deadline = time.monotonic() + timeout
            while True:
                try:
                    handle.seek(0)
                    msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
                    break
                except OSError:
                    if time.monotonic() > deadline:
                        handle.close()
                        raise TimeoutError("Otro programa esta escribiendo las equivalencias hace mucho. No se escribio nada.")
                    time.sleep(0.05)
            entry = _EQ_FILE_LOCKS[key] = [handle, 0]
        entry[1] += 1
        try:
            yield
        finally:
            entry[1] -= 1
            if entry[1] == 0:
                del _EQ_FILE_LOCKS[key]
                handle = entry[0]
                try:
                    handle.seek(0)
                    msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
                finally:
                    handle.close()


def _with_equivalences_lock(func):
    @functools.wraps(func)
    def wrapper(root, *args, **kwargs):
        with equivalences_lock(root):
            return func(root, *args, **kwargs)
    return wrapper


def load_equivalences_db(root: Path) -> dict:
    path = equivalences_db_path(root)
    if not path.exists():
        return {
            "schema_version": "equivalencias_proveedor.v1",
            "descripcion": "Mapa paralelo entre productos Buena Vida/Dux y productos de proveedores.",
            "equivalencias": [],
        }
    st = path.stat()  # antes de leer: si otro proceso lo reemplaza en el medio, el cache no coincide y se relee
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise EquivalencesCorruptError(
            f"{path.name} esta danado y no se puede leer ({exc}). No se escribio nada. "
            "Restaurar desde datos/backups/equivalencias_proveedores/ o una carpeta _backup_*."
        ) from exc
    if not isinstance(payload, dict) or not isinstance(payload.get("equivalencias", []), list):
        raise EquivalencesCorruptError(f"{path.name} no tiene la forma esperada. No se escribio nada.")
    payload.setdefault("schema_version", "equivalencias_proveedor.v1")
    payload.setdefault("equivalencias", [])
    _remember_count(path, len(payload["equivalencias"]), st)
    return payload


def _remember_count(path: Path, count: int, st=None) -> None:
    st = st or path.stat()
    _EQ_KNOWN_COUNTS[str(path)] = (st.st_mtime_ns, st.st_size, count)


def _count_on_disk(root: Path, path: Path) -> int:
    st = path.stat()
    known = _EQ_KNOWN_COUNTS.get(str(path))
    if known and known[:2] == (st.st_mtime_ns, st.st_size):
        return known[2]
    return len(load_equivalences_db(root)["equivalencias"])


def save_equivalences_db(root: Path, payload: dict, allow_shrink: bool = False) -> None:
    with equivalences_lock(root):
        path = equivalences_db_path(root)
        after = len(payload.get("equivalencias") or [])
        if path.exists():
            before = _count_on_disk(root, path)
            if after < before and not allow_shrink:
                raise EquivalencesShrinkError(
                    f"Se iban a guardar {after} equivalencias y hay {before}. No se escribio nada."
                )
            latest = equivalences_backup_dir(root) / "equivalencias_latest.json"
            if not latest.exists() or time.time() - latest.stat().st_mtime > EQUIVALENCES_BACKUP_MIN_SECONDS:
                backup_equivalences_db(root)  # si falla el backup, no se escribe
        write_json_atomic(path, payload, strict=True)
        _remember_count(path, after)


def load_equivalence_lookup(root: Path, adapter: str) -> dict[str, dict]:
    if not adapter:
        return {}

    payload = load_equivalences_db(root)
    lookup: dict[str, dict] = {}
    adapter_key = resolve_provider_key(adapter)
    for item in payload.get("equivalencias", []):
        if resolve_provider_key(item.get("proveedor_key") or item.get("proveedor", "")) != adapter_key:
            continue
        if not item.get("usable_directo"):
            continue
        if not item.get("producto_proveedor") or not item.get("url_proveedor"):
            continue
        match = match_from_stable_record(item)
        add_lookup_entry(
            lookup,
            item.get("producto_buena_vida", ""),
            str(item.get("codigo_buena_vida", "") or ""),
            match,
        )
    if lookup:
        return lookup

    legacy_path = legacy_pepino_equivalences_path(root)
    if resolve_provider_key(adapter) != "pepino" or not legacy_path.exists():
        return {}

    try:
        legacy_payload = json.loads(legacy_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {}

    for item in legacy_payload.get("equivalencias", []):
        product = item.get("producto_buena_vida", "")
        if not product:
            continue
        estado = item.get("estado", "")
        if estado == "pendiente":
            continue
        match = item.get("match", {}) or {}
        if not match.get("nombre") or not match.get("url"):
            continue
        add_lookup_entry(
            lookup,
            product,
            str(item.get("codigo_buena_vida", "") or ""),
            {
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
            },
        )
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
        "origen": f"catalogo_{resolve_provider_key(provider_id)}_aprendido",
    }


def build_suggested_equivalence_record(provider_id: str, item: dict, match: dict) -> dict:
    provider = str(provider_id or "").strip().upper()
    estado = str(match.get("estado") or "pendiente")
    provider_product = str(match.get("nombre") or "").strip()
    return {
        "proveedor": provider,
        "proveedor_key": resolve_provider_key(provider),
        "codigo_buena_vida": str(item.get("sku_interno") or "").strip(),
        "producto_buena_vida": str(item.get("producto_interno") or "").strip(),
        "sku_proveedor": str(match.get("sku") or "").strip(),
        "product_id_proveedor": str(match.get("product_id") or "").strip(),
        "producto_proveedor": provider_product,
        "descripcion_proveedor": str(match.get("descripcion") or "").strip(),
        "url_proveedor": str(match.get("url") or "").strip(),
        "precio_referencia": match.get("precio", ""),
        "package_size": match.get("package_size") if isinstance(match.get("package_size"), dict) else None,
        "busqueda_usable": sanitize_search_hint(
            match.get("busqueda_usable"),
            match.get("sku"),
            provider_product,
            item.get("producto_interno", ""),
        ),
        "estado": estado,
        "confianza": float(match.get("confianza", 0) or 0),
        "requiere_revision": bool(match.get("requiere_revision", estado != "sugerido_alto")),
        "usable_directo": estado == "sugerido_alto" and not match.get("requiere_revision"),
        "origen": match.get("origen", f"catalogo_{resolve_provider_key(provider)}_aprendido"),
        "actualizado_en": iso_now(),
    }


@_with_equivalences_lock
def save_suggested_equivalence(root: Path, provider_id: str, item: dict, match: dict) -> None:
    internal_product = str(item.get("producto_interno") or "").strip()
    provider_product = str(match.get("nombre") or "").strip()
    if not internal_product or not provider_product:
        return

    db = load_equivalences_db(root)
    key = equivalence_record_key(
        provider_id,
        str(item.get("sku_interno") or "").strip(),
        internal_product,
    )
    records_by_key = {
        equivalence_record_key(
            existing.get("proveedor", ""),
            str(existing.get("codigo_buena_vida", "") or ""),
            existing.get("producto_buena_vida", ""),
        ): existing
        for existing in db.get("equivalencias", [])
        if isinstance(existing, dict)
    }
    current = records_by_key.get(key)
    if current and current.get("estado") == "confirmado":
        return
    record = build_suggested_equivalence_record(provider_id, item, match)
    records_by_key[key] = record
    db["equivalencias"] = sort_equivalence_records(records_by_key.values())
    db["actualizado_en"] = iso_now()
    save_equivalences_db(root, db)
    append_equivalence_journal(root, "save_suggested_equivalence", record)


def sort_equivalence_records(records) -> list[dict]:
    return sorted(
        records,
        key=lambda row: (
            resolve_provider_key(row.get("proveedor", "")),
            normalize_product_key(row.get("producto_buena_vida", "")),
        ),
    )


@_with_equivalences_lock
def save_confirmed_equivalence(root: Path, payload: dict) -> dict:
    now = iso_now()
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
        "proveedor_key": resolve_provider_key(provider),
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
        "metodo_busqueda": str(payload.get("metodo_busqueda") or "").strip().lower(),
        "estado": "confirmado",
        "confianza": 1,
        "requiere_revision": False,
        "usable_directo": True,
        "origen": "confirmado_por_usuario",
        "actualizado_en": now,
    }

    db = load_equivalences_db(root)
    records_by_key = {
        equivalence_record_key(
            item.get("proveedor", ""),
            str(item.get("codigo_buena_vida", "") or ""),
            item.get("producto_buena_vida", ""),
        ): item
        for item in db.get("equivalencias", [])
        if isinstance(item, dict)
    }
    records_by_key[equivalence_record_key(provider, internal_code, internal_product)] = record
    db["equivalencias"] = sort_equivalence_records(records_by_key.values())
    db["actualizado_en"] = now
    save_equivalences_db(root, db)
    append_equivalence_journal(root, "save_confirmed_equivalence", record)
    return record


def find_equivalence_record(root: Path, payload: dict) -> dict | None:
    key = equivalence_record_key(
        str(payload.get("proveedor") or ""),
        str(payload.get("codigo_buena_vida") or ""),
        str(payload.get("producto_buena_vida") or ""),
    )
    for record in load_equivalences_db(root).get("equivalencias", []):
        if not isinstance(record, dict):
            continue
        record_key = equivalence_record_key(
            str(record.get("proveedor") or ""),
            str(record.get("codigo_buena_vida") or ""),
            str(record.get("producto_buena_vida") or ""),
        )
        if record_key == key:
            return dict(record)
    return None


@_with_equivalences_lock
def undo_confirmed_equivalence(root: Path, payload: dict) -> dict:
    provider = str(payload.get("proveedor") or "").strip()
    internal_code = str(payload.get("codigo_buena_vida") or "").strip()
    internal_product = str(payload.get("producto_buena_vida") or "").strip()
    expected_updated_at = str(payload.get("saved_actualizado_en") or "").strip()
    expected_fingerprint = str(payload.get("saved_fingerprint") or "").strip()
    expected_product_id = str(payload.get("saved_product_id") or "").strip()
    expected_url = str(payload.get("saved_url") or "").strip()
    previous_record = payload.get("previous_record")
    if previous_record is not None and not isinstance(previous_record, dict):
        raise ValueError("El estado anterior de la equivalencia es invalido.")
    if not provider or not internal_product or not expected_updated_at or not expected_fingerprint:
        raise ValueError("Faltan datos para deshacer la equivalencia.")

    key = equivalence_record_key(provider, internal_code, internal_product)
    db = load_equivalences_db(root)
    records_by_key = {
        equivalence_record_key(
            item.get("proveedor", ""),
            str(item.get("codigo_buena_vida", "") or ""),
            item.get("producto_buena_vida", ""),
        ): item
        for item in db.get("equivalencias", [])
        if isinstance(item, dict)
    }
    current = records_by_key.get(key)
    if not current:
        raise ValueError("La equivalencia ya no existe; no se modifico nada.")
    if (
        str(current.get("actualizado_en") or "") != expected_updated_at
        or equivalence_record_fingerprint(current) != expected_fingerprint
        or str(current.get("product_id_proveedor") or "") != expected_product_id
        or str(current.get("url_proveedor") or "") != expected_url
    ):
        raise ValueError("La equivalencia cambio despues de confirmarla; no se modifico nada.")

    if previous_record is None:
        records_by_key.pop(key, None)
    else:
        previous_key = equivalence_record_key(
            str(previous_record.get("proveedor") or ""),
            str(previous_record.get("codigo_buena_vida") or ""),
            str(previous_record.get("producto_buena_vida") or ""),
        )
        if previous_key != key:
            raise ValueError("El estado anterior no corresponde a esta equivalencia.")
        records_by_key[key] = dict(previous_record)

    db["equivalencias"] = sort_equivalence_records(records_by_key.values())
    db["actualizado_en"] = iso_now()
    save_equivalences_db(root, db, allow_shrink=previous_record is None)
    append_equivalence_journal(root, "undo_confirmed_equivalence", current)
    return {"ok": True, "equivalencia": previous_record, "eliminada": previous_record is None}


def upsert_equivalence_record(root: Path, payload: dict) -> dict:
    return upsert_equivalence_records(root, [build_equivalence_record(payload)])[0]


@_with_equivalences_lock
def upsert_equivalence_records(root: Path, records: list[dict]) -> list[dict]:
    """Guarda varios registros ya armados con build_equivalence_record: una lectura, un guardado."""
    if not records:
        return []
    db = load_equivalences_db(root)
    records_by_key = {
        equivalence_record_key(
            item.get("proveedor", ""),
            str(item.get("codigo_buena_vida", "") or ""),
            item.get("producto_buena_vida", ""),
        ): item
        for item in db.get("equivalencias", [])
        if isinstance(item, dict)
    }
    for record in records:
        records_by_key[equivalence_record_key(record["proveedor"], record["codigo_buena_vida"], record["producto_buena_vida"])] = record
    db["equivalencias"] = sort_equivalence_records(records_by_key.values())
    db["actualizado_en"] = iso_now()
    save_equivalences_db(root, db)
    for record in records:
        append_equivalence_journal(root, "upsert_equivalence_record", record)
    return records


def build_equivalence_record(payload: dict) -> dict:
    provider = str(payload.get("proveedor") or "PROVEEDOR").strip().upper()
    internal_product = str(payload.get("producto_buena_vida") or "").strip()
    internal_code = str(payload.get("codigo_buena_vida") or "").strip()
    provider_product = str(payload.get("producto_proveedor") or "").strip()
    provider_url = str(payload.get("url_proveedor") or "").strip()
    estado = str(payload.get("estado") or "pendiente").strip().lower()
    confianza = float(payload.get("confianza", 0) or 0)
    requiere_revision = bool(payload.get("requiere_revision", estado != "confirmado"))

    if not internal_product:
        raise ValueError("Falta el producto Buena Vida.")
    if not provider:
        raise ValueError("Falta el proveedor.")
    if estado == "confirmado" and not provider_product and not provider_url:
        raise ValueError("Para confirmar hace falta el producto o la URL del proveedor.")

    # Cuando la IA contesta "sin_match" quiere decir que NO encontro nada. Ese valor se
    # estaba guardando como si fuera un producto: quedaban equivalencias confirmadas que
    # apuntaban a la nada y fallaban recien al intentar cargar el carrito.
    if estado == "confirmado":
        vacios = {"sin_match", "sin match", "ninguno", "none", "null", "-", ""}
        for campo, valor in (
            ("producto_proveedor", provider_product),
            ("sku_proveedor", payload.get("sku_proveedor")),
            ("product_id_proveedor", payload.get("product_id_proveedor")),
        ):
            if str(valor or "").strip().lower() in vacios and campo == "producto_proveedor":
                raise ValueError(f"No se puede confirmar una equivalencia sin producto: {campo}={valor!r}")
            if str(valor or "").strip().lower() in vacios - {""}:
                raise ValueError(f"No se puede confirmar una equivalencia con {campo}={valor!r}")

    if estado == "confirmado":
        confianza = 1
        requiere_revision = False

    record = {
        "proveedor": provider,
        "proveedor_key": resolve_provider_key(provider),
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
        "package_size": payload.get("package_size") if isinstance(payload.get("package_size"), dict) else package_size_from_title(provider_product),
        "busqueda_usable": sanitize_search_hint(
            payload.get("busqueda_usable"),
            payload.get("sku_proveedor"),
            provider_product,
            internal_product,
        ),
        "estado": estado,
        "confianza": round(confianza, 4),
        "requiere_revision": requiere_revision,
        "usable_directo": bool(payload.get("usable_directo", estado in {"confirmado", "sugerido_alto"} and not requiere_revision)),
        "origen": str(payload.get("origen") or ("confirmado_por_usuario" if estado == "confirmado" else "calibrado_desde_dashboard")).strip(),
        "actualizado_en": iso_now(),
    }
    if isinstance(payload.get("criterio_decision"), dict):
        record["criterio_decision"] = payload["criterio_decision"]
    return record


def suggest_match_from_catalog(root: Path, item: dict, provider_id: str) -> dict | None:
    product_name = str(item.get("producto_interno", "") or "")
    if not product_name or not provider_id:
        return None
    candidates = catalog_candidates(root, product_name, limit=1, provider_id=provider_id)
    if not candidates:
        return None
    best = candidates[0]
    if float(best.get("score_local", 0) or 0) < 0.62:
        return None
    match = match_from_catalog_candidate(item, best, provider_id)
    save_suggested_equivalence(root, provider_id, item, match)
    return match


def enrich_payload_with_matches(root: Path, payload: dict) -> dict:
    provider_block = payload.get("contract", {}).get("proveedor", {})
    provider_id = provider_block.get("id") or provider_block.get("adaptador", "")
    lookup = load_equivalence_lookup(root, provider_id)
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
            suggested = suggest_match_from_catalog(root, item, str(provider_id))
            if suggested:
                item["match_proveedor"] = suggested
            else:
                item.pop("match_proveedor", None)
    return payload


def supported_providers(providers_config: dict) -> list[dict]:
    providers = []
    for provider in providers_config.get("proveedores", []):
        if not isinstance(provider, dict):
            continue
        if str(provider.get("estado") or "").strip().lower() not in {"", "activo"}:
            continue
        if str(provider.get("channel") or provider.get("modalidad") or "").strip().lower() != "web":
            continue
        if not str(provider.get("id") or "").strip():
            continue
        providers.append(provider)
    return providers


def build_item_from_central_product(product: dict) -> dict:
    return {
        "sku_interno": str(product.get("codigo") or "").strip(),
        "producto_interno": str(product.get("producto") or "").strip(),
    }


def load_central_catalog_products(root: Path) -> list[dict]:
    central_catalog_path = root / "datos" / "catalogo_buena_vida.json"
    if not central_catalog_path.exists():
        raise ValueError("Falta la base central de Buena Vida. Actualiza Dux primero.")

    central_payload = json.loads(central_catalog_path.read_text(encoding="utf-8"))
    central_products = [
        product
        for product in central_payload.get("productos", [])
        if isinstance(product, dict) and str(product.get("producto") or "").strip()
    ]
    if not central_products:
        raise ValueError("La base central de Buena Vida esta vacia.")
    return central_products


def product_catalog_key(product_code: str, product_name: str) -> str:
    code = str(product_code or "").strip()
    if code:
        return f"codigo:{normalize_text(code)}"
    return f"producto:{normalize_product_key(product_name)}"


def build_match_status_summary(records: list[dict]) -> dict:
    summary = {
        "confirmado": 0,
        "sugerido_alto": 0,
        "sugerido_medio": 0,
        "pendiente": 0,
        "descartado": 0,
    }
    for record in records:
        status = str(record.get("estado") or "pendiente").strip().lower()
        if status not in summary:
            status = "pendiente"
        summary[status] += 1
    return summary


def build_global_match_catalog(root: Path, providers_config: dict, query: str = "", limit: int | None = None, offset: int = 0) -> dict:
    central_products = load_central_catalog_products(root)
    db = load_equivalences_db(root)
    query_key = normalize_text(query) if query else ""

    grouped_records: dict[str, list[dict]] = {}
    for record in db.get("equivalencias", []):
        if not isinstance(record, dict) or not str(record.get("producto_buena_vida") or "").strip():
            continue
        grouped_records.setdefault(comparison_group_key(record), []).append(record)

    rows = []
    totals = {
        "total_productos": len(central_products),
        "con_match": 0,
        "confirmados": 0,
        "sugeridos_altos": 0,
        "sugeridos_medios": 0,
        "pendientes": 0,
        "sin_match": 0,
    }

    for product in central_products:
        item = build_item_from_central_product(product)
        group_keys = [
            product_catalog_key(item["sku_interno"], item["producto_interno"]),
            product_catalog_key("", item["producto_interno"]),
        ]
        records = []
        seen_record_keys = set()
        for group_key in group_keys:
            for record in grouped_records.get(group_key, []):
                record_key = equivalence_record_key(
                    record.get("proveedor", ""),
                    str(record.get("codigo_buena_vida", "") or ""),
                    record.get("producto_buena_vida", ""),
                )
                if record_key in seen_record_keys:
                    continue
                seen_record_keys.add(record_key)
                records.append(record)
        comparable_records = [record for record in records if record_is_comparable(record)]
        options_by_provider: dict[str, dict] = {}
        for record in comparable_records:
            option = build_price_option(record)
            if not option:
                continue
            provider_dedup_key = option["proveedor_key"] or provider_slug(option["proveedor"])
            current = options_by_provider.get(provider_dedup_key)
            if current is None or option["precio_por_base"] < current["precio_por_base"]:
                options_by_provider[provider_dedup_key] = option

        options = sorted(
            options_by_provider.values(),
            key=lambda item: (item["precio_por_base"], item["precio_referencia"], item["proveedor"]),
        )
        status_counts = build_match_status_summary(records)
        if query_key:
            haystack = normalize_text(
                " ".join(
                    [
                        item["sku_interno"],
                        item["producto_interno"],
                        " ".join(option["proveedor"] for option in options),
                        " ".join(option["producto_proveedor"] for option in options),
                    ]
                )
            )
            if query_key not in haystack:
                continue

        if options:
            totals["con_match"] += 1
        else:
            totals["sin_match"] += 1
        totals["confirmados"] += status_counts["confirmado"]
        totals["sugeridos_altos"] += status_counts["sugerido_alto"]
        totals["sugeridos_medios"] += status_counts["sugerido_medio"]
        totals["pendientes"] += status_counts["pendiente"]

        best = options[0] if options else None
        second = options[1] if len(options) > 1 else None
        if status_counts["confirmado"]:
            estado_general = "confirmado"
        elif status_counts["sugerido_alto"]:
            estado_general = "sugerido_alto"
        elif status_counts["sugerido_medio"]:
            estado_general = "sugerido_medio"
        elif status_counts["pendiente"]:
            estado_general = "pendiente"
        else:
            estado_general = "sin_match"

        rows.append(
            {
                "clave": group_keys[0],
                "codigo_buena_vida": item["sku_interno"],
                "producto_buena_vida": item["producto_interno"],
                "estado_general": estado_general,
                "cantidad_opciones": len(options),
                "cantidad_confirmadas": status_counts["confirmado"],
                "cantidad_sugeridas": status_counts["sugerido_alto"] + status_counts["sugerido_medio"],
                "cantidad_pendientes": status_counts["pendiente"],
                "proveedores": [option["proveedor"] for option in options[:4]],
                "mejor_opcion": best,
                "segunda_opcion": second,
                "opciones": options[:4],
            }
        )

    rows.sort(
        key=lambda item: (
            0 if item["cantidad_opciones"] else 1,
            -item["cantidad_opciones"],
            normalize_product_key(item["producto_buena_vida"]),
        )
    )
    if offset:
        rows = rows[offset:]
    if limit is not None:
        rows = rows[:limit]

    return {
        "actualizado_en": iso_now(),
        "total_productos": totals["total_productos"],
        "productos_con_match": totals["con_match"],
        "productos_sin_match": totals["sin_match"],
        "confirmados": totals["confirmados"],
        "sugeridos_altos": totals["sugeridos_altos"],
        "sugeridos_medios": totals["sugeridos_medios"],
        "pendientes": totals["pendientes"],
        "rows": rows,
    }


@_with_equivalences_lock
def mass_match_supported_providers(root: Path, providers_config: dict) -> dict:
    central_catalog_path = root / "datos" / "catalogo_buena_vida.json"
    if not central_catalog_path.exists():
        raise ValueError("Falta la base central de Buena Vida. ActualizÃ¡ Dux primero.")

    central_payload = json.loads(central_catalog_path.read_text(encoding="utf-8"))
    central_products = [
        product
        for product in central_payload.get("productos", [])
        if isinstance(product, dict) and str(product.get("producto") or "").strip()
    ]
    if not central_products:
        raise ValueError("La base central de Buena Vida estÃ¡ vacÃ­a.")

    db = load_equivalences_db(root)
    records_by_key = {
        equivalence_record_key(
            item.get("proveedor", ""),
            str(item.get("codigo_buena_vida", "") or ""),
            item.get("producto_buena_vida", ""),
        ): item
        for item in db.get("equivalencias", [])
        if isinstance(item, dict)
    }

    provider_reports = []
    for provider in supported_providers(providers_config):
        provider_id = str(provider.get("id") or "").strip()
        provider_name = str(provider.get("nombre") or provider_id).strip()
        catalog_payload = load_catalog_payload(root, provider_id)
        catalog_products = [
            item for item in catalog_payload.get("productos", []) if isinstance(item, dict) and item.get("nombre")
        ]
        report = {
            "proveedor_id": provider_id,
            "proveedor": provider_name,
            "engine": provider.get("engine", ""),
            "catalogo_productos": len(catalog_products),
            "productos_buena_vida": len(central_products),
            "confirmados": 0,
            "sugeridos_altos": 0,
            "sugeridos_medios": 0,
            "pendientes": 0,
            "sin_match": 0,
        }
        if not catalog_products:
            provider_reports.append(report)
            continue

        for product in central_products:
            item = build_item_from_central_product(product)
            key = equivalence_record_key(provider_id, item["sku_interno"], item["producto_interno"])
            current = records_by_key.get(key)
            if current and current.get("estado") == "confirmado":
                report["confirmados"] += 1
                continue

            candidates = catalog_candidates_from_products(item["producto_interno"], catalog_products, limit=1)
            if not candidates:
                report["sin_match"] += 1
                continue

            best = candidates[0]
            suggested_match = match_from_catalog_candidate(item, best, provider_id)
            record = build_suggested_equivalence_record(provider_id, item, suggested_match)
            records_by_key[key] = record

            if record["estado"] == "sugerido_alto":
                report["sugeridos_altos"] += 1
            elif record["estado"] == "sugerido_medio":
                report["sugeridos_medios"] += 1
            else:
                report["pendientes"] += 1

        provider_reports.append(report)

    db["equivalencias"] = sort_equivalence_records(records_by_key.values())
    db["actualizado_en"] = iso_now()
    save_equivalences_db(root, db)
    return {
        "actualizado_en": db["actualizado_en"],
        "productos_buena_vida": len(central_products),
        "proveedores": provider_reports,
    }


def comparison_group_key(record: dict) -> str:
    code = str(record.get("codigo_buena_vida") or "").strip()
    if code:
        return f"codigo:{normalize_text(code)}"
    return f"producto:{normalize_product_key(record.get('producto_buena_vida', ''))}"


def record_is_comparable(record: dict) -> bool:
    estado = str(record.get("estado") or "").strip().lower()
    if estado == "confirmado":
        return True
    if estado == "sugerido_alto" and not record.get("requiere_revision"):
        return True
    return bool(record.get("usable_directo")) and not record.get("requiere_revision")


def build_price_option(record: dict) -> dict | None:
    price = parse_price(record.get("precio_referencia", ""))
    if price is None:
        return None
    package_size = record.get("package_size") if isinstance(record.get("package_size"), dict) else None
    if not package_size:
        package_size = package_size_from_title(str(record.get("producto_proveedor") or ""))
    if not package_size:
        return None
    family = str(package_size.get("family") or "").strip()
    package_value = float(package_size.get("value") or 0)
    if not family or package_value <= 0:
        return None
    return {
        "proveedor": str(record.get("proveedor") or "").strip().upper(),
        "proveedor_key": str(record.get("proveedor_key") or provider_key(record.get("proveedor", ""))).strip(),
        "producto_proveedor": str(record.get("producto_proveedor") or "").strip(),
        "sku_proveedor": str(record.get("sku_proveedor") or "").strip(),
        "product_id_proveedor": str(record.get("product_id_proveedor") or "").strip(),
        "url_proveedor": str(record.get("url_proveedor") or "").strip(),
        "precio_referencia": round(price, 2),
        "estado_match": str(record.get("estado") or "").strip(),
        "confianza": float(record.get("confianza", 0) or 0),
        "familia": family,
        "tamano_base": round(package_value, 4),
        "precio_por_base": round(price / package_value, 4),
        "presentacion": package_size,
    }


def build_matcher_state(root: Path, providers_config: dict) -> dict:
    db = load_equivalences_db(root)
    grouped: dict[str, dict] = {}

    for record in db.get("equivalencias", []):
        if not isinstance(record, dict) or not record_is_comparable(record):
            continue
        option = build_price_option(record)
        if not option:
            continue
        group_key = comparison_group_key(record)
        group = grouped.setdefault(
            group_key,
            {
                "clave": group_key,
                "codigo_buena_vida": str(record.get("codigo_buena_vida") or "").strip(),
                "producto_buena_vida": str(record.get("producto_buena_vida") or "").strip(),
                "opciones": [],
            },
        )
        group["opciones"].append(option)

    comparisons = []
    for group in grouped.values():
        options = group["opciones"]
        family = {item["familia"] for item in options}
        if len(family) != 1:
            continue
        deduped = {}
        for option in options:
            dedupe_key = option["proveedor_key"] or provider_slug(option["proveedor"])
            current = deduped.get(dedupe_key)
            if current is None or option["precio_por_base"] < current["precio_por_base"]:
                deduped[dedupe_key] = option
        sorted_options = sorted(
            deduped.values(),
            key=lambda item: (item["precio_por_base"], item["precio_referencia"], item["proveedor"]),
        )
        if not sorted_options:
            continue
        best = sorted_options[0]
        second = sorted_options[1] if len(sorted_options) > 1 else None
        comparisons.append(
            {
                "clave": group["clave"],
                "codigo_buena_vida": group["codigo_buena_vida"],
                "producto_buena_vida": group["producto_buena_vida"],
                "familia": sorted_options[0]["familia"],
                "cantidad_opciones": len(sorted_options),
                "mejor_opcion": best,
                "segunda_opcion": second,
                "diferencia_mejor_vs_segunda": (
                    round(second["precio_por_base"] - best["precio_por_base"], 4) if second else 0
                ),
                "opciones": sorted_options,
            }
        )

    providers_summary = []
    for provider in supported_providers(providers_config):
        provider_id = str(provider.get("id") or "").strip()
        provider_lookup = resolve_provider_key(provider_id)
        provider_records = [
            item
            for item in db.get("equivalencias", [])
            if isinstance(item, dict) and resolve_provider_key(item.get("proveedor_key") or item.get("proveedor", "")) == provider_lookup
        ]
        providers_summary.append(
            {
                "proveedor_id": provider_id,
                "proveedor": str(provider.get("nombre") or provider_id).strip(),
                "engine": provider.get("engine", ""),
                "catalogo_productos": len(load_catalog_payload(root, provider_id).get("productos", [])),
                "equivalencias_confirmadas": sum(1 for item in provider_records if item.get("estado") == "confirmado"),
                "equivalencias_sugeridas": sum(1 for item in provider_records if item.get("estado") == "sugerido_alto"),
                "equivalencias_pendientes": sum(
                    1
                    for item in provider_records
                    if item.get("estado") not in {"confirmado", "sugerido_alto"}
                ),
            }
        )

    state = {
        "schema_version": "matcheador_productos.v1",
        "fuente_buena_vida": "dux_api",
        "actualizado_en": iso_now(),
        "productos_comparables": len(comparisons),
        "proveedores_analizados": providers_summary,
        "comparaciones": sorted(
            comparisons,
            key=lambda item: (
                -item["cantidad_opciones"],
                item["mejor_opcion"]["precio_por_base"],
                normalize_product_key(item["producto_buena_vida"]),
            ),
        ),
    }
    write_json_atomic(matcher_state_path(root), state)
    return state


def load_matcher_state(root: Path) -> dict:
    path = matcher_state_path(root)
    if path.exists():
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(payload, dict):
                payload.setdefault("schema_version", "matcheador_productos.v1")
                payload.setdefault("proveedores_analizados", [])
                payload.setdefault("comparaciones", [])
                payload.setdefault("productos_comparables", len(payload.get("comparaciones", [])))
                return payload
        except json.JSONDecodeError:
            pass
    return {
        "schema_version": "matcheador_productos.v1",
        "fuente_buena_vida": "dux_api",
        "actualizado_en": "",
        "productos_comparables": 0,
        "proveedores_analizados": [],
        "comparaciones": [],
    }


def refresh_matcher(root: Path, providers_config: dict) -> dict:
    matching_report = mass_match_supported_providers(root, providers_config)
    state = build_matcher_state(root, providers_config)
    return {
        "ok": True,
        "matching": matching_report,
        "matcher": matcher_summary(state),
    }


def equivalence_detail_rows(root: Path, provider_filter: str = "", status_filter: str = "", query: str = "") -> list[dict]:
    payload = load_equivalences_db(root)
    provider_filter_key = resolve_provider_key(provider_filter) if provider_filter else ""
    status_filter = str(status_filter or "").strip().lower()
    query_key = normalize_text(query) if query else ""
    rows = []

    for item in payload.get("equivalencias", []):
        if not isinstance(item, dict):
            continue
        if provider_filter_key and resolve_provider_key(item.get("proveedor_key") or item.get("proveedor", "")) != provider_filter_key:
            continue
        if status_filter and str(item.get("estado") or "").strip().lower() != status_filter:
            continue
        haystack = normalize_text(
            " ".join(
                [
                    str(item.get("codigo_buena_vida") or ""),
                    str(item.get("producto_buena_vida") or ""),
                    str(item.get("proveedor") or ""),
                    str(item.get("sku_proveedor") or ""),
                    str(item.get("producto_proveedor") or ""),
                    str(item.get("busqueda_usable") or ""),
                ]
            )
        )
        if query_key and query_key not in haystack:
            continue
        rows.append(item)

    return sort_equivalence_records(rows)


def matcher_summary(state: dict) -> dict:
    comparisons = state.get("comparaciones", [])
    opportunities = [item for item in comparisons if item.get("cantidad_opciones", 0) >= 2][:30]
    return {
        "schema_version": state.get("schema_version", "matcheador_productos.v1"),
        "fuente_buena_vida": state.get("fuente_buena_vida", "dux_api"),
        "actualizado_en": state.get("actualizado_en", ""),
        "productos_comparables": state.get("productos_comparables", len(comparisons)),
        "proveedores_analizados": state.get("proveedores_analizados", []),
        "oportunidades": opportunities,
    }


def matcher_summary_for_order(state: dict, order_items: list[dict]) -> dict:
    wanted_keys = set()
    for item in order_items:
        if not isinstance(item, dict):
            continue
        wanted_keys.add(comparison_group_key({
            "codigo_buena_vida": str(item.get("sku_interno") or "").strip(),
            "producto_buena_vida": str(item.get("producto_interno") or "").strip(),
        }))
    comparisons = [
        item
        for item in state.get("comparaciones", [])
        if item.get("clave") in wanted_keys
    ]
    return {
        "actualizado_en": state.get("actualizado_en", ""),
        "productos_comparables": len(comparisons),
        "comparaciones": comparisons[:120],
    }
