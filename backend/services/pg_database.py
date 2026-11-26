"""Postgres (Supabase) stores. Same public methods as the SQLite stores in database.py / users.py.

The schema is created by supabase/migrations/*.sql, not by this module.
"""
from __future__ import annotations

import logging
from datetime import date, datetime

import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb
from psycopg_pool import ConnectionPool

from backend.services.users import DuplicateEmail

log = logging.getLogger("agri.db")


def _normalise_url(url: str) -> str:
    """Supabase requires TLS. Add sslmode=require when the URL does not say otherwise."""
    if "sslmode=" in url:
        return url
    return url + ("&" if "?" in url else "?") + "sslmode=require"


def _clean(row: dict | None) -> dict | None:
    """Turn datetimes into ISO strings so API output matches the old SQLite version."""
    if row is None:
        return None
    out = {}
    for k, v in row.items():
        if isinstance(v, datetime):
            v = v.isoformat(timespec="seconds")
        elif isinstance(v, date):
            v = v.isoformat()
        out[k] = v
    return out


def make_pool(database_url: str, max_size: int = 5) -> ConnectionPool:
    # prepare_threshold=None: works with Supabase's transaction pooler (port 6543) as well as
    # the session pooler and direct connections.
    pool = ConnectionPool(
        _normalise_url(database_url),
        min_size=1,
        max_size=max_size,
        open=False,
        kwargs={"row_factory": dict_row, "prepare_threshold": None},
        check=ConnectionPool.check_connection,   # drop dead connections the pooler closed
    )
    pool.open(wait=True, timeout=20)
    return pool


class PgHistoryStore:
    def __init__(self, pool: ConnectionPool):
        self.pool = pool

    def add(self, kind: str, title: str, crop: str | None, confidence: float | None,
            status: str | None, payload: dict, user_id: int | None = None, planting_id: int | None = None) -> int:
        with self.pool.connection() as c:
            row = c.execute(
                "INSERT INTO analyses (kind, crop, title, confidence, status, payload, user_id, planting_id) "
                "VALUES (%s, %s, %s, %s, %s, %s, %s, %s) RETURNING id",
                (kind, crop, title, confidence, status, Jsonb(payload), user_id, planting_id),
            ).fetchone()
        return row["id"]

    def list(self, limit: int = 30, user_id: int | None = None) -> list[dict]:
        with self.pool.connection() as c:
            rows = c.execute(
                "SELECT id, created_at, kind, crop, title, confidence, status, planting_id FROM analyses "
                "WHERE user_id IS NOT DISTINCT FROM %s ORDER BY id DESC LIMIT %s",
                (user_id, limit),
            ).fetchall()
        return [_clean(r) for r in rows]

    def get(self, item_id: int, user_id: int | None = None) -> dict | None:
        with self.pool.connection() as c:
            row = c.execute(
                "SELECT * FROM analyses WHERE id = %s AND user_id IS NOT DISTINCT FROM %s",
                (item_id, user_id),
            ).fetchone()
        return _clean(row)

    def clear(self, user_id: int | None = None) -> None:
        with self.pool.connection() as c:
            c.execute("DELETE FROM analyses WHERE user_id IS NOT DISTINCT FROM %s", (user_id,))


class PgUserStore:
    def __init__(self, pool: ConnectionPool):
        self.pool = pool

    def create(self, email: str, name: str, password_hash: str) -> dict:
        try:
            with self.pool.connection() as c:
                row = c.execute(
                    "INSERT INTO users (email, name, password_hash) VALUES (%s, %s, %s) RETURNING *",
                    (email, name, password_hash),
                ).fetchone()
        except psycopg.errors.UniqueViolation:
            raise DuplicateEmail(email)
        return _clean(row)

    def get(self, user_id: int) -> dict | None:
        with self.pool.connection() as c:
            return _clean(c.execute("SELECT * FROM users WHERE id = %s", (user_id,)).fetchone())

    def get_by_email(self, email: str) -> dict | None:
        with self.pool.connection() as c:
            return _clean(c.execute("SELECT * FROM users WHERE lower(email) = lower(%s)", (email,)).fetchone())

    def touch_login(self, user_id: int) -> None:
        with self.pool.connection() as c:
            c.execute("UPDATE users SET last_login_at = now() WHERE id = %s", (user_id,))

    def set_password(self, user_id: int, password_hash: str) -> None:
        with self.pool.connection() as c:
            c.execute("UPDATE users SET password_hash = %s, token_version = token_version + 1 WHERE id = %s",
                      (password_hash, user_id))

    def create_reset_token(self, user_id: int, token_hash: str, expires_at: str) -> None:
        with self.pool.connection() as c:  # one transaction: retire old tokens, add the new one
            c.execute("UPDATE reset_tokens SET used_at = now() WHERE user_id = %s AND used_at IS NULL", (user_id,))
            c.execute("INSERT INTO reset_tokens (user_id, token_hash, expires_at) VALUES (%s, %s, %s)",
                      (user_id, token_hash, expires_at))

    def find_valid_reset(self, token_hash: str) -> dict | None:
        with self.pool.connection() as c:
            return _clean(c.execute(
                "SELECT * FROM reset_tokens WHERE token_hash = %s AND used_at IS NULL AND expires_at > now()",
                (token_hash,)).fetchone())

    def finish_reset(self, user_id: int, password_hash: str) -> None:
        with self.pool.connection() as c:
            c.execute("UPDATE users SET password_hash = %s, token_version = token_version + 1 WHERE id = %s",
                      (password_hash, user_id))
            c.execute("UPDATE reset_tokens SET used_at = now() WHERE user_id = %s AND used_at IS NULL", (user_id,))
