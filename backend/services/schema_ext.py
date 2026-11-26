"""SQLite side of the 20260103 migration. On Postgres/Supabase the same changes come from
supabase/migrations/20260103000000_admin_reminders_links.sql."""
from __future__ import annotations

from datetime import datetime, timezone

SQLITE_EXT_DDL = """
CREATE TABLE IF NOT EXISTS audit_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT, created_at TEXT NOT NULL, actor_id INTEGER, actor_email TEXT,
    action TEXT NOT NULL, target_type TEXT, target_id TEXT, detail TEXT, ip TEXT
);
CREATE INDEX IF NOT EXISTS idx_audit_created ON audit_logs(created_at);
CREATE TABLE IF NOT EXISTS system_settings (
    key TEXT PRIMARY KEY, value TEXT NOT NULL, updated_at TEXT NOT NULL, updated_by INTEGER
);
CREATE TABLE IF NOT EXISTS disease_catalog (
    class_key TEXT PRIMARY KEY, data_en TEXT, data_rw TEXT, updated_at TEXT NOT NULL, updated_by INTEGER
);
CREATE TABLE IF NOT EXISTS crop_catalog (
    id INTEGER PRIMARY KEY AUTOINCREMENT, key TEXT NOT NULL UNIQUE, name_en TEXT NOT NULL, name_rw TEXT, category TEXT,
    days_to_maturity INTEGER CHECK (days_to_maturity IS NULL OR days_to_maturity BETWEEN 1 AND 1500),
    notes_en TEXT, notes_rw TEXT, requirements TEXT, active INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL, updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS knowledge_articles (
    id INTEGER PRIMARY KEY AUTOINCREMENT, title_en TEXT NOT NULL, title_rw TEXT, body_en TEXT NOT NULL, body_rw TEXT,
    category TEXT, published INTEGER NOT NULL DEFAULT 0, created_at TEXT NOT NULL, updated_at TEXT NOT NULL, created_by INTEGER
);
CREATE TABLE IF NOT EXISTS recommendations (
    id INTEGER PRIMARY KEY AUTOINCREMENT, text_en TEXT NOT NULL, text_rw TEXT, crop_key TEXT, district TEXT,
    starts_on TEXT, ends_on TEXT, active INTEGER NOT NULL DEFAULT 1, created_at TEXT NOT NULL, updated_at TEXT NOT NULL,
    created_by INTEGER
);
CREATE TABLE IF NOT EXISTS ai_models (
    file_name TEXT PRIMARY KEY, kind TEXT NOT NULL, version TEXT, notes TEXT, updated_at TEXT NOT NULL, updated_by INTEGER
);
CREATE TABLE IF NOT EXISTS knowledge_sources (
    id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT NOT NULL, organization TEXT, url TEXT, published_on TEXT, notes TEXT,
    created_by INTEGER REFERENCES users(id) ON DELETE SET NULL,
    updated_by INTEGER REFERENCES users(id) ON DELETE SET NULL,
    created_at TEXT NOT NULL, updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS diagnosis_knowledge (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    disease_key TEXT NOT NULL REFERENCES disease_catalog(class_key) ON DELETE RESTRICT,
    crop_id INTEGER REFERENCES crop_catalog(id) ON DELETE SET NULL, scientific_name TEXT, description TEXT NOT NULL,
    affected_parts TEXT NOT NULL DEFAULT '[]', symptoms TEXT NOT NULL DEFAULT '[]',
    diagnostic_signs TEXT NOT NULL DEFAULT '[]', disease_patterns TEXT NOT NULL DEFAULT '[]',
    similar_diseases TEXT NOT NULL DEFAULT '[]', differential_guidance TEXT, identification_guidance TEXT,
    difficult_conditions TEXT, source_id INTEGER REFERENCES knowledge_sources(id) ON DELETE SET NULL,
    active INTEGER NOT NULL DEFAULT 1,
    created_by INTEGER REFERENCES users(id) ON DELETE SET NULL,
    updated_by INTEGER REFERENCES users(id) ON DELETE SET NULL,
    created_at TEXT NOT NULL, updated_at TEXT NOT NULL, UNIQUE (disease_key, crop_id)
);
CREATE INDEX IF NOT EXISTS diagnosis_knowledge_lookup_idx ON diagnosis_knowledge(disease_key, crop_id, active);
CREATE TABLE IF NOT EXISTS disease_treatments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    disease_key TEXT NOT NULL REFERENCES disease_catalog(class_key) ON DELETE RESTRICT,
    crop_id INTEGER REFERENCES crop_catalog(id) ON DELETE SET NULL,
    treatment_name TEXT NOT NULL,
    treatment_type TEXT NOT NULL CHECK (treatment_type IN ('cultural', 'biological', 'chemical', 'other')),
    description TEXT NOT NULL, methods TEXT NOT NULL DEFAULT '[]', application_instructions TEXT, precautions TEXT,
    when_to_apply TEXT, safety_information TEXT,
    source_id INTEGER REFERENCES knowledge_sources(id) ON DELETE SET NULL,
    active INTEGER NOT NULL DEFAULT 1,
    created_by INTEGER REFERENCES users(id) ON DELETE SET NULL,
    updated_by INTEGER REFERENCES users(id) ON DELETE SET NULL,
    created_at TEXT NOT NULL, updated_at TEXT NOT NULL,
    CHECK (treatment_type <> 'chemical' OR
           (length(trim(coalesce(safety_information, ''))) > 0 AND source_id IS NOT NULL))
);
CREATE INDEX IF NOT EXISTS disease_treatments_lookup_idx ON disease_treatments(disease_key, crop_id, active);
CREATE TABLE IF NOT EXISTS disease_preventions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    disease_key TEXT NOT NULL REFERENCES disease_catalog(class_key) ON DELETE RESTRICT,
    crop_id INTEGER REFERENCES crop_catalog(id) ON DELETE SET NULL,
    category TEXT NOT NULL CHECK (category IN (
        'field_sanitation', 'healthy_planting_material', 'crop_rotation', 'monitoring', 'spacing',
        'farm_hygiene', 'transmission_prevention', 'resistant_varieties', 'other'
    )),
    title TEXT NOT NULL, guidance TEXT NOT NULL, growth_stage TEXT, conditions TEXT NOT NULL DEFAULT '{}',
    source_id INTEGER REFERENCES knowledge_sources(id) ON DELETE SET NULL,
    active INTEGER NOT NULL DEFAULT 1,
    created_by INTEGER REFERENCES users(id) ON DELETE SET NULL,
    updated_by INTEGER REFERENCES users(id) ON DELETE SET NULL,
    created_at TEXT NOT NULL, updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS disease_preventions_lookup_idx ON disease_preventions(disease_key, crop_id, active);
CREATE TABLE IF NOT EXISTS knowledge_revisions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    entity_type TEXT NOT NULL CHECK (entity_type IN (
        'knowledge_sources', 'diagnosis_knowledge', 'disease_treatments', 'disease_preventions', 'recommendations'
    )),
    entity_id INTEGER NOT NULL,
    action TEXT NOT NULL CHECK (action IN ('created', 'updated', 'deactivated')),
    snapshot TEXT NOT NULL,
    actor_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS knowledge_revisions_entity_idx
    ON knowledge_revisions(entity_type, entity_id, id DESC);
"""

# Columns added to tables that already exist in older SQLite databases.
SQLITE_NEW_COLUMNS = {
    "users": {"role": "TEXT NOT NULL DEFAULT 'farmer'", "is_active": "INTEGER NOT NULL DEFAULT 1"},
    "farmer_profiles": {"notify_email": "INTEGER NOT NULL DEFAULT 1", "notify_sms": "INTEGER NOT NULL DEFAULT 0"},
    "notifications": {"emailed_at": "TEXT", "sms_at": "TEXT"},
    "analyses": {"planting_id": "INTEGER"},
    "recommendations": {
        "category": "TEXT CHECK (category IS NULL OR category IN ('irrigation', 'fertilizer', 'crop_management'))",
        "crop_id": "INTEGER REFERENCES crop_catalog(id) ON DELETE SET NULL",
        "growth_stage": "TEXT",
        "environmental_conditions": "TEXT NOT NULL DEFAULT '{}'",
        "source_id": "INTEGER REFERENCES knowledge_sources(id) ON DELETE SET NULL",
        "updated_by": "INTEGER REFERENCES users(id) ON DELETE SET NULL",
    },
}


def apply_sqlite_extensions(db, disease_classes: list[str]) -> None:
    db.script(SQLITE_EXT_DDL)
    for table, columns in SQLITE_NEW_COLUMNS.items():
        have = {r["name"] for r in db.query(f"PRAGMA table_info({table})")}
        for name, ddl in columns.items():
            if name not in have:
                db.script(f"ALTER TABLE {table} ADD COLUMN {name} {ddl};")
    db.script("CREATE INDEX IF NOT EXISTS idx_analyses_planting ON analyses(planting_id);")
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    legacy_admins = db.query("SELECT id FROM users WHERE role = 'admin'")
    for user in legacy_admins:
        updated = db.execute(
            "UPDATE users SET role = ? WHERE id = ? AND role = 'admin'",
            ("super_admin", user["id"]),
        )
        if updated:
            db.execute(
                "INSERT INTO audit_logs (created_at, actor_email, action, target_type, target_id, detail) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (now, "system", "admin.role_migrated", "user", str(user["id"]),
                 '{"from":"admin","to":"super_admin"}'),
            )
    for class_key in disease_classes:
        db.execute(
            "INSERT INTO disease_catalog (class_key, updated_at) VALUES (?, ?) ON CONFLICT (class_key) DO NOTHING",
            (class_key, now),
        )
