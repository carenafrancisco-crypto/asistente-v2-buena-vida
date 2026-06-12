import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from app.core.db import get_platform_status


def main() -> None:
    status = get_platform_status()
    print("Buena Vida V5 - Setup")
    print("=====================")
    print(f"Data backend: {status['data_backend']}")
    print(f"Supabase public client: {'OK' if status['supabase_public_ready'] else 'PENDIENTE'}")
    print(f"Supabase admin client: {'OK' if status['supabase_admin_ready'] else 'PENDIENTE'}")
    print(f"Database URL: {'OK' if status['database_url_ready'] else 'PENDIENTE'}")
    print(f"Dux token: {'OK' if status['dux_ready'] else 'PENDIENTE'}")
    print(f"Storage bucket: {status['storage_bucket']}")


if __name__ == "__main__":
    main()
