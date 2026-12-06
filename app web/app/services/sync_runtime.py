import json
import threading
from datetime import datetime
from pathlib import Path

from app.core.config import get_settings
from app.services.dux_sync_service import SyncCancelled, run_dux_sync


_lock = threading.Lock()
_cancel_flag = threading.Event()
_state = {
    "running": False,
    "last_started_at": None,
    "last_finished_at": None,
    "last_error": "",
    "last_summary": None,
    "log": [],
}


# Despues de este tiempo el stock se considera viejo y la app pide actualizarlo.
HORAS_STOCK_VIEJO = 12


def _ultima_path() -> Path:
    s = get_settings()
    base = Path(s.data_dir) if s.data_dir else Path(__file__).resolve().parents[2]
    return base / "ultima_sync.json"


def get_last_sync() -> dict:
    """Ultima actualizacion que salio bien: {"fin": "AAAA-MM-DD HH:MM", "resumen": "..."} o {}."""
    try:
        return json.loads(_ultima_path().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def stock_freshness() -> dict:
    """Para el cartel del pedido: si el stock esta viejo, cuando fue y si se esta actualizando ahora."""
    ultima = get_last_sync()
    horas = None
    if ultima.get("fin"):
        horas = (datetime.now() - datetime.strptime(ultima["fin"], "%Y-%m-%d %H:%M")).total_seconds() / 3600
    return {
        "enabled": get_settings().sync_enabled,
        "running": get_sync_runtime_status()["running"],
        "last": ultima.get("fin", ""),
        "last_text": _cuando(ultima.get("fin", "")),
        "old": horas is None or horas > HORAS_STOCK_VIEJO,
    }


def _cuando(fin: str) -> str:
    if not fin:
        return ""
    d = datetime.strptime(fin, "%Y-%m-%d %H:%M")
    dias = (datetime.now().date() - d.date()).days
    dia = "hoy" if dias == 0 else "ayer" if dias == 1 else f"el {d:%d/%m}"
    return f"{dia} a las {d:%H:%M}"


def get_sync_runtime_status() -> dict:
    with _lock:
        status = dict(_state)
        status["log"] = list(_state["log"])
        return status


def cancel_dux_sync() -> bool:
    with _lock:
        if not _state["running"]:
            return False
    _cancel_flag.set()
    _append_log("Cancelando...")
    return True


def _append_log(text: str) -> None:
    with _lock:
        _state["log"].append(text)


def start_dux_sync_in_background() -> bool:
    if not get_settings().sync_enabled:
        raise RuntimeError("La actualizacion con Dux esta apagada en esta instalacion (SYNC_ENABLED=false).")
    with _lock:
        if _state["running"]:
            return False
        _state["running"] = True
        _state["last_started_at"] = datetime.now().strftime("%Y-%m-%d %H:%M")
        _state["last_finished_at"] = None
        _state["last_error"] = ""
        _state["last_summary"] = None
        _state["log"] = [
            "---- Importacion desde Dux ----",
            f"Fecha: {datetime.now().strftime('%Y-%m-%d %H:%M')}",
        ]
    _cancel_flag.clear()

    thread = threading.Thread(target=_run_sync_job, daemon=True)
    thread.start()
    return True


def _run_sync_job() -> None:
    try:
        summary = run_dux_sync(log=_append_log, cancel_flag=_cancel_flag)
        with _lock:
            _state["last_summary"] = (
                f"OK  {summary['productos']} productos  |  "
                f"+{summary['nuevos']} nuevos  |  -{summary['eliminados']} eliminados"
            )
            _state["last_error"] = ""
        resumen = f"{summary['productos']} productos, {summary['nuevos']} nuevos, {summary['eliminados']} que ya no estan en Dux"
        try:
            p = _ultima_path()
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(json.dumps({"fin": datetime.now().strftime("%Y-%m-%d %H:%M"), "resumen": resumen}), encoding="utf-8")
        except OSError as exc:
            _append_log(f"No se pudo guardar la hora de la actualizacion: {exc}")
    except SyncCancelled:
        _append_log("\nImportacion cancelada por el usuario.")
        with _lock:
            _state["last_error"] = "Cancelada por el usuario"
    except Exception as exc:
        _append_log(f"\nERROR: {exc}")
        with _lock:
            _state["last_error"] = str(exc)
            _state["last_summary"] = None
    finally:
        with _lock:
            _state["running"] = False
            _state["last_finished_at"] = datetime.now().strftime("%Y-%m-%d %H:%M")
