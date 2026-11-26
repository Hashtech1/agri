"""Copy all data from a SQLite database (data/history.db) into Supabase / Postgres. Safe to re-run.

    python scripts/migrate_sqlite_to_supabase.py [--sqlite data/history.db] [--skip-anonymous]

Run scripts/db_apply_schema.py (or the SQL migrations) first. IDs are preserved, so everything stays linked to the
right farmer, and the ID counters are advanced afterwards. Rows whose parent is missing are skipped and reported.
"""
import argparse
import json
import sqlite3
import sys
from datetime import date, datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import psycopg  # noqa: E402
from psycopg.types.json import Jsonb  # noqa: E402

from backend.config import Config  # noqa: E402
from backend.services.pg_database import _normalise_url  # noqa: E402

# parents first. (table, {column: parent table it points to})
ORDER = [
    ("users", {}), ("reset_tokens", {"user_id": "users"}), ("farmer_profiles", {"user_id": "users"}),
    ("farms", {"user_id": "users"}), ("plantings", {"user_id": "users", "farm_id": "farms"}),
    ("activities", {"user_id": "users", "farm_id": "farms", "planting_id": "plantings"}),
    ("growth_records", {"user_id": "users", "planting_id": "plantings"}), ("harvests", {"user_id": "users", "planting_id": "plantings"}),
    ("analyses", {"user_id": "users", "planting_id": "plantings"}), ("notifications", {"user_id": "users"}),
    ("audit_logs", {}), ("system_settings", {}), ("disease_catalog", {}), ("crop_catalog", {}),
    ("knowledge_articles", {}), ("recommendations", {}), ("ai_models", {}),
]
PK = {"farmer_profiles": "user_id", "system_settings": "key", "disease_catalog": "class_key", "ai_models": "file_name"}


def convert(value, pg_type: str):
    if value is None:
        return None
    if pg_type == "boolean":
        return bool(value)
    if pg_type in ("timestamp with time zone", "timestamp without time zone"):
        dt = datetime.fromisoformat(str(value))
        return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    if pg_type == "date":
        return date.fromisoformat(str(value)[:10])
    if pg_type in ("jsonb", "json"):
        return Jsonb(json.loads(value) if isinstance(value, str) else value)
    return value


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--sqlite", default=str(Config.DB_PATH))
    ap.add_argument("--skip-anonymous", action="store_true", help="skip history saved before accounts existed")
    args = ap.parse_args()
    if not Config.DATABASE_URL:
        print("DATABASE_URL is not set. Put it in .env first.")
        return 1
    if not Path(args.sqlite).exists():
        print(f"SQLite file not found: {args.sqlite}")
        return 1
    src = sqlite3.connect(args.sqlite)
    src.row_factory = sqlite3.Row
    have = {r[0] for r in src.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
    report = {}
    with psycopg.connect(_normalise_url(Config.DATABASE_URL), prepare_threshold=None) as pg:  # one transaction
        ids: dict[str, set] = {}
        for table, parents in ORDER:
            if table not in have:
                continue
            types = {r[0]: r[1] for r in pg.execute(
                "SELECT column_name, data_type FROM information_schema.columns WHERE table_schema = 'public' AND table_name = %s", (table,))}
            cols = [r[1] for r in src.execute(f"PRAGMA table_info({table})") if r[1] in types]
            pk = PK.get(table, "id")
            ids[table] = set()
            copied = skipped = 0
            for row in src.execute(f"SELECT {', '.join(cols)} FROM {table}"):
                r = dict(row)
                if any(r.get(col) is not None and r[col] not in ids.get(parent, set()) for col, parent in parents.items() if parent in ids):
                    if table == "analyses" and r.get("planting_id") is not None and r.get("user_id") in ids["users"]:
                        r["planting_id"] = None  # the crop record is gone but the plant check is still worth keeping
                    else:
                        skipped += 1
                        continue
                if table == "analyses" and r.get("user_id") is None and args.skip_anonymous:
                    skipped += 1
                    continue
                names = ", ".join(cols)
                marks = ", ".join("%s" for _ in cols)
                over = "OVERRIDING SYSTEM VALUE " if "id" in cols else ""
                cur = pg.execute(f"INSERT INTO {table} ({names}) {over}VALUES ({marks}) ON CONFLICT DO NOTHING",
                                 [convert(r[c], types[c]) for c in cols])
                copied += cur.rowcount
                ids[table].add(r[pk])
            report[table] = (copied, skipped)
            if "id" in cols:  # move the ID counter past the copied rows
                pg.execute(f"SELECT setval(pg_get_serial_sequence('public.{table}', 'id'), COALESCE((SELECT MAX(id) FROM public.{table}), 0) + 1, false)")
    for table, (copied, skipped) in report.items():
        print(f"{table:20} copied {copied:5}" + (f"  skipped {skipped}" if skipped else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
