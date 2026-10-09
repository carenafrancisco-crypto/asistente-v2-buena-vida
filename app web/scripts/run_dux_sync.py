import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from app.services.dux_sync_service import run_dux_sync  # noqa: E402


def main() -> None:
    if "--yes" not in sys.argv:
        respuesta = input(
            "Esto ESCRIBE la Google Sheet que usa la desktop. Continuar? (escribi SI): "
        )
        if respuesta.strip().upper() != "SI":
            print("Cancelado.")
            return
    summary = run_dux_sync(log=print)
    print("Sync Dux completada.")
    for key, value in summary.items():
        print(f"{key}: {value}")


if __name__ == "__main__":
    main()
