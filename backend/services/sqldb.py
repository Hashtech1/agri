"""A tiny database adapter so one store class can run on SQLite or Postgres (Supabase).

Write SQL with ? placeholders. Inserts append RETURNING id (supported by SQLite 3.35+ and Postgres).
"""
from __future__ import annotations

import threading

from backend.services.database import connect


class SqliteDb:
    dialect = "sqlite"

    def __init__(self, path):
        self.path = path
        self._lock = threading.Lock()

    def script(self, ddl: str) -> None:
        with connect(self.path) as c:
            c.executescript(ddl)

    def query(self, sql: str, params=()) -> list[dict]:
        with connect(self.path) as c:
            return [dict(r) for r in c.execute(sql, params).fetchall()]

    def execute(self, sql: str, params=()) -> int:
        with self._lock, connect(self.path) as c:
            return c.execute(sql, params).rowcount

    def insert(self, sql: str, params=()) -> int:
        with self._lock, connect(self.path) as c:
            return c.execute(sql + " RETURNING id", params).fetchone()["id"]


class PgDb:
    dialect = "postgres"

    def __init__(self, pool):
        self.pool = pool

    @staticmethod
    def _sql(sql: str) -> str:
        return sql.replace("%", "%%").replace("?", "%s")  # a literal % in the SQL must be escaped for psycopg

    def query(self, sql: str, params=()) -> list[dict]:
        from backend.services.pg_database import _clean
        with self.pool.connection() as c:
            return [_clean(r) for r in c.execute(self._sql(sql), params).fetchall()]

    def execute(self, sql: str, params=()) -> int:
        with self.pool.connection() as c:
            return c.execute(self._sql(sql), params).rowcount

    def insert(self, sql: str, params=()) -> int:
        with self.pool.connection() as c:
            return c.execute(self._sql(sql) + " RETURNING id", params).fetchone()["id"]
