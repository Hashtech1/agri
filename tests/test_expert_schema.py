import json
import sqlite3
from types import SimpleNamespace

import pytest

from backend.config import Config
from backend.services.dblayer import REQUIRED_TABLES, build_db_layer
from backend.services.database import utcnow


def test_sqlite_expert_schema_uses_existing_disease_and_crop_keys(tmp_path):
    config = SimpleNamespace(
        DATABASE_URL="",
        DB_PATH=tmp_path / "expert-schema.db",
        DISEASE_CLASSES_PATH=Config.DISEASE_CLASSES_PATH,
    )
    layer = build_db_layer(config)

    tables = {row["table_name"] for row in layer.db.query(
        "SELECT name AS table_name FROM sqlite_master WHERE type = 'table'"
    )}
    assert set(REQUIRED_TABLES) <= tables

    class_keys = {row["class_key"] for row in layer.db.query("SELECT class_key FROM disease_catalog")}
    model_keys = set(json.loads(Config.DISEASE_CLASSES_PATH.read_text(encoding="utf-8")))
    assert class_keys == model_keys

    maize = next(c for c in layer.catalog.crops() if c["key"] == "maize")
    now = utcnow()
    diagnosis_id = layer.db.insert(
        "INSERT INTO diagnosis_knowledge "
        "(disease_key, crop_id, description, created_at, updated_at) VALUES (?, ?, ?, ?, ?)",
        ("Fall_Armyworm", maize["id"], "Feeding signs on maize leaves.", now, now),
    )
    assert diagnosis_id > 0

    with pytest.raises(sqlite3.IntegrityError):
        layer.db.execute(
            "INSERT INTO diagnosis_knowledge "
            "(disease_key, description, created_at, updated_at) VALUES (?, ?, ?, ?)",
            ("Invented_Disease", "Should not be accepted.", now, now),
        )


def test_sqlite_expert_chemical_treatment_requires_source_and_safety(tmp_path):
    config = SimpleNamespace(
        DATABASE_URL="",
        DB_PATH=tmp_path / "expert-treatment.db",
        DISEASE_CLASSES_PATH=Config.DISEASE_CLASSES_PATH,
    )
    layer = build_db_layer(config)
    now = utcnow()

    with pytest.raises(sqlite3.IntegrityError):
        layer.db.execute(
            "INSERT INTO disease_treatments "
            "(disease_key, treatment_name, treatment_type, description, created_at, updated_at) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            ("Fall_Armyworm", "Unreferenced chemical advice", "chemical", "Unsafe without a source.", now, now),
        )
