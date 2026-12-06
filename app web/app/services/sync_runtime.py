import threading
from datetime import datetime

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
        raise RuntimeError("El sync con Dux esta apagado en esta instalacion (SYNC_ENABLED=false).")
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
