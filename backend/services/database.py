"""SQLite access shared by the history and user stores. Images are never saved."""
from __future__ import annotations

import json
import sqlite3
import threading
from contextlib import contextmanager
from datetime import datetime, timezone


def utcnow() -> str:
    """ISO-8601 UTC timestamp with a fixed format, so strings compare correctly."""
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


@contextmanager
def connect(path):
    conn = sqlite3.connect(str(path), timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


class HistoryStore:
    """Analysis history. Every row belongs to a user (user_id), or to nobody when sign-in is switched off."""

    def __init__(self, path):
        self.path = path
        self._lock = threading.Lock()
        with connect(self.path) as c:
            c.execute(
                """CREATE TABLE IF NOT EXISTS analyses (
                       id INTEGER PRIMARY KEY AUTOINCREMENT,
                       created_at TEXT NOT NULL,
                       kind TEXT NOT NULL,
                       crop TEXT,
                       title TEXT NOT NULL,
                       confidence REAL,
                       status TEXT,
                       payload TEXT NOT NULL,
                       user_id INTEGER,
                       planting_id INTEGER
                   )"""
            )
            # Migration: databases created before accounts existed have no user_id column.
            cols = [r["name"] for r in c.execute("PRAGMA table_info(analyses)")]
            if "user_id" not in cols:
                c.execute("ALTER TABLE analyses ADD COLUMN user_id INTEGER")
            if "planting_id" not in cols:
                c.execute("ALTER TABLE analyses ADD COLUMN planting_id INTEGER")
            c.execute("CREATE INDEX IF NOT EXISTS idx_analyses_user ON analyses(user_id, id)")

    def add(self, kind: str, title: str, crop: str | None, confidence: float | None,
            status: str | None, payload: dict, user_id: int | None = None, planting_id: int | None = None) -> int:
        with self._lock, connect(self.path) as c:
            cur = c.execute(
                "INSERT INTO analyses (created_at, kind, crop, title, confidence, status, payload, user_id, planting_id) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (utcnow(), kind, crop, title, confidence, status, json.dumps(payload), user_id, planting_id),
            )
            return cur.lastrowid

    def list(self, limit: int = 30, user_id: int | None = None) -> list[dict]:
        with connect(self.path) as c:
            rows = c.execute(
                "SELECT id, created_at, kind, crop, title, confidence, status, planting_id "
                "FROM analyses WHERE user_id IS ? ORDER BY id DESC LIMIT ?", (user_id, limit)
            ).fetchall()
        return [dict(r) for r in rows]

    def get(self, item_id: int, user_id: int | None = None) -> dict | None:
        with connect(self.path) as c:
            row = c.execute("SELECT * FROM analyses WHERE id = ? AND user_id IS ?", (item_id, user_id)).fetchone()
        if not row:
            return None
        item = dict(row)
        item["payload"] = json.loads(item["payload"])
        return item

    def clear(self, user_id: int | None = None) -> None:
        with self._lock, connect(self.path) as c:
            c.execute("DELETE FROM analyses WHERE user_id IS ?", (user_id,))
