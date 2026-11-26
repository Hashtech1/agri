"""User accounts and password-reset tokens."""
from __future__ import annotations

import sqlite3
import threading

from backend.services.database import connect, utcnow


class DuplicateEmail(Exception):
    pass


class UserStore:
    def __init__(self, path):
        self.path = path
        self._lock = threading.Lock()
        with connect(self.path) as c:
            c.execute(
                """CREATE TABLE IF NOT EXISTS users (
                       id INTEGER PRIMARY KEY AUTOINCREMENT,
                       email TEXT NOT NULL UNIQUE COLLATE NOCASE,
                       name TEXT NOT NULL,
                       password_hash TEXT NOT NULL,
                       token_version INTEGER NOT NULL DEFAULT 0,
                       created_at TEXT NOT NULL,
                       last_login_at TEXT
                   )"""
            )
            c.execute(
                """CREATE TABLE IF NOT EXISTS reset_tokens (
                       id INTEGER PRIMARY KEY AUTOINCREMENT,
                       user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                       token_hash TEXT NOT NULL UNIQUE,
                       created_at TEXT NOT NULL,
                       expires_at TEXT NOT NULL,
                       used_at TEXT
                   )"""
            )

    # ------------------------------------------------------------------ accounts
    def create(self, email: str, name: str, password_hash: str) -> dict:
        try:
            with self._lock, connect(self.path) as c:
                cur = c.execute(
                    "INSERT INTO users (email, name, password_hash, created_at) VALUES (?, ?, ?, ?)",
                    (email, name, password_hash, utcnow()),
                )
                uid = cur.lastrowid
        except sqlite3.IntegrityError:
            raise DuplicateEmail(email)
        return self.get(uid)

    def get(self, user_id: int) -> dict | None:
        with connect(self.path) as c:
            row = c.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
        return dict(row) if row else None

    def get_by_email(self, email: str) -> dict | None:
        with connect(self.path) as c:
            row = c.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
        return dict(row) if row else None

    def touch_login(self, user_id: int) -> None:
        with self._lock, connect(self.path) as c:
            c.execute("UPDATE users SET last_login_at = ? WHERE id = ?", (utcnow(), user_id))

    def set_password(self, user_id: int, password_hash: str) -> None:
        """Change the password and bump token_version, which signs out every existing session."""
        with self._lock, connect(self.path) as c:
            c.execute(
                "UPDATE users SET password_hash = ?, token_version = token_version + 1 WHERE id = ?",
                (password_hash, user_id),
            )

    # ------------------------------------------------------------------ reset tokens
    def create_reset_token(self, user_id: int, token_hash: str, expires_at: str) -> None:
        """Store a new token and retire any earlier unused ones for the same user."""
        with self._lock, connect(self.path) as c:
            now = utcnow()
            c.execute("UPDATE reset_tokens SET used_at = ? WHERE user_id = ? AND used_at IS NULL", (now, user_id))
            c.execute(
                "INSERT INTO reset_tokens (user_id, token_hash, created_at, expires_at) VALUES (?, ?, ?, ?)",
                (user_id, token_hash, now, expires_at),
            )

    def find_valid_reset(self, token_hash: str) -> dict | None:
        with connect(self.path) as c:
            row = c.execute(
                "SELECT * FROM reset_tokens WHERE token_hash = ? AND used_at IS NULL AND expires_at > ?",
                (token_hash, utcnow()),
            ).fetchone()
        return dict(row) if row else None

    def finish_reset(self, user_id: int, password_hash: str) -> None:
        """Set the new password and retire all of the user's reset tokens in one step."""
        with self._lock, connect(self.path) as c:
            c.execute(
                "UPDATE users SET password_hash = ?, token_version = token_version + 1 WHERE id = ?",
                (password_hash, user_id),
            )
            c.execute("UPDATE reset_tokens SET used_at = ? WHERE user_id = ? AND used_at IS NULL", (utcnow(), user_id))
