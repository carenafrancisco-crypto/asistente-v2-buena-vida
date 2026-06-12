import argparse
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from app.core.db import get_platform_status  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description="Bootstrap simple de V5.")
    parser.add_argument("--skip-migrations", action="store_true")
    parser.add_argument("--commit-import", action="store_true")
    args = parser.parse_args()

    status = get_platform_status()
    print("Buena Vida V5 - Bootstrap")
    print("=========================")
    print(f"Data backend: {status['data_backend']}")
    print(f"Supabase admin: {'OK' if status['supabase_admin_ready'] else 'PENDIENTE'}")
    print(f"Database URL: {'OK' if status['database_url_ready'] else 'PENDIENTE'}")

    if not args.skip_migrations:
        print()
        print("Paso 1 sugerido: aplicar la migracion inicial.")
        print(
            '& "C:\\Users\\Usuario\\AppData\\Local\\Programs\\Python\\Python313\\python.exe" '
            'scripts\\apply_migrations.py'
        )

    print()
    print("Paso 2: preview de importacion desde el Google Sheet real.")
    print(
        '& "C:\\Users\\Usuario\\AppData\\Local\\Programs\\Python\\Python313\\python.exe" '
        'scripts\\import_from_v413.py'
    )

    if args.commit_import:
        print()
        print("Paso 3: importacion real a Supabase.")
        print(
            '& "C:\\Users\\Usuario\\AppData\\Local\\Programs\\Python\\Python313\\python.exe" '
            'scripts\\import_from_v413.py --commit'
        )


if __name__ == "__main__":
    main()
