"""Apply supabase/migrations/*.sql to the database in DATABASE_URL (alternative to the Supabase CLI).

    python scripts/db_apply_schema.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import psycopg  # noqa: E402

from backend.config import BASE_DIR, Config  # noqa: E402
from backend.services.pg_database import _normalise_url  # noqa: E402


def main() -> int:
    import argparse
    ap = argparse.ArgumentParser(description="Create the tables. Default: the Supabase migrations. --plain: database/schema.sql for ordinary PostgreSQL.")
    ap.add_argument("--plain", action="store_true", help="apply database/schema.sql (plain PostgreSQL, no Supabase)")
    ap.add_argument("--file", help="apply this SQL file instead")
    args = ap.parse_args()
    if not Config.DATABASE_URL:
        print("DATABASE_URL is not set. Put it in .env first.")
        return 1
    if args.file:
        files = [Path(args.file)]
    elif args.plain:
        files = [BASE_DIR / "database" / "schema.sql"]
    else:
        files = sorted((BASE_DIR / "supabase" / "migrations").glob("*.sql"))
    with psycopg.connect(_normalise_url(Config.DATABASE_URL), autocommit=True, prepare_threshold=None) as conn:
        for f in files:
            print(f"Applying {f.name} ...")
            conn.execute(f.read_text(encoding="utf-8"))
    print(f"Done. Applied {len(files)} migration file(s).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
