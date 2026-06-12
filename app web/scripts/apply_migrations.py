import sys
from pathlib import Path

import psycopg

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from app.core.config import get_settings  # noqa: E402


def main() -> None:
    settings = get_settings()
    if not settings.supabase_db_url:
        raise RuntimeError("Falta SUPABASE_DB_URL en el .env.")

    migrations_dir = ROOT_DIR / "supabase" / "migrations"
    migration_files = sorted(migrations_dir.glob("*.sql"))
    if not migration_files:
        raise RuntimeError("No encontré migraciones SQL para aplicar.")

    with psycopg.connect(settings.supabase_db_url) as conn:
        with conn.cursor() as cur:
            for migration_path in migration_files:
                sql = migration_path.read_text(encoding="utf-8")
                cur.execute(sql)
                print(f"Aplicada: {migration_path.name}")
        conn.commit()

    print("Migraciones aplicadas correctamente.")


if __name__ == "__main__":
    main()
