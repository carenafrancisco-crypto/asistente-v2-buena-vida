import threading
from datetime import datetime

from app.services.dux_sync_service import run_dux_sync


_lock = threading.Lock()
_state = {
    "running": False,
    "last_started_at": None,
    "last_finished_at": None,
    "last_error": "",
    "last_summary": None,
}


def get_sync_runtime_status() -> dict:
    with _lock:
        return dict(_state)


def start_dux_sync_in_background() -> bool:
    with _lock:
        if _state["running"]:
            return False
        _state["running"] = True
        _state["last_started_at"] = datetime.now().strftime("%Y-%m-%d %H:%M")
        _state["last_finished_at"] = None
        _state["last_error"] = ""
        _state["last_summary"] = None

    thread = threading.Thread(target=_run_sync_job, daemon=True)
    thread.start()
    return True


def _run_sync_job() -> None:
    try:
        summary = run_dux_sync()
        with _lock:
            _state["last_summary"] = summary
            _state["last_error"] = ""
    except Exception as exc:
        with _lock:
            _state["last_error"] = str(exc)
            _state["last_summary"] = None
    finally:
        with _lock:
            _state["running"] = False
            _state["last_finished_at"] = datetime.now().strftime("%Y-%m-%d %H:%M")
