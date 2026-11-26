"""Builds every database-backed store once. Used by the web app and by scripts that need no AI models."""
from __future__ import annotations

import json
import logging
from types import SimpleNamespace

from backend.services.admin_store import AuditStore, SettingsStore
from backend.services.catalog_store import CatalogStore
from backend.services.database import HistoryStore
from backend.services.farmer_store import FarmerStore
from backend.services.schema_ext import apply_sqlite_extensions
from backend.services.sqldb import PgDb, SqliteDb
from backend.services.users import UserStore

log = logging.getLogger("agri")

# Every table the system needs. database/schema.sql and supabase/migrations/*.sql create exactly these.
REQUIRED_TABLES = [
    "users", "reset_tokens", "farmer_profiles", "farms", "plantings", "activities", "growth_records", "harvests",
    "analyses", "notifications", "audit_logs", "system_settings", "disease_catalog", "crop_catalog",
    "knowledge_articles", "recommendations", "ai_models", "knowledge_sources", "diagnosis_knowledge",
    "disease_treatments", "disease_preventions", "knowledge_revisions",
]


def missing_tables(db) -> list[str]:
    have = {r["table_name"] for r in db.query("SELECT table_name FROM information_schema.tables WHERE table_schema = 'public'")}
    return [t for t in REQUIRED_TABLES if t not in have]


def build_db_layer(config) -> SimpleNamespace:
    if config.DATABASE_URL:  # Supabase / Postgres: the tables come from supabase/migrations/*.sql
        from backend.services.pg_database import PgHistoryStore, PgUserStore, make_pool
        pool = make_pool(config.DATABASE_URL, config.DB_POOL_SIZE)
        history, users, db = PgHistoryStore(pool), PgUserStore(pool), PgDb(pool)
        missing = missing_tables(db)
        if missing:
            pool.close()
            raise RuntimeError(
                "Connected to PostgreSQL, but these tables are missing: " + ", ".join(missing) + ". "
                "Create them first: in pgAdmin open database/schema.sql in the Query Tool of your database and run it "
                "(or run: python scripts/db_apply_schema.py --plain). See docs/DATABASE.md.")
        log.info("Database: PostgreSQL")
    else:  # local SQLite file
        pool = None
        history, users, db = HistoryStore(config.DB_PATH), UserStore(config.DB_PATH), SqliteDb(config.DB_PATH)
        log.info("Database: SQLite (%s)", config.DB_PATH)
    farmer = FarmerStore(db)
    if not config.DATABASE_URL:
        disease_classes = json.loads(config.DISEASE_CLASSES_PATH.read_text(encoding="utf-8"))
        apply_sqlite_extensions(db, disease_classes)
    catalog = CatalogStore(db)
    catalog.seed_defaults()
    return SimpleNamespace(db=db, pool=pool, history=history, users=users, farmer=farmer, catalog=catalog,
                           settings=SettingsStore(db), audit=AuditStore(db))
