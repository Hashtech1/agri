"""System settings and the audit log (shared by the admin portal, reminders and sign-up)."""
from __future__ import annotations

import json
from datetime import datetime, timezone


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


# key -> rules. Only these keys can be stored, so a typo can never create a stray setting.
SETTINGS = {
    "registration_open": {"type": "bool", "default": True, "label": "Allow new farmers to register"},
    "default_language": {"type": "choice", "options": ["en", "rw"], "default": "en", "label": "Default language"},
    "announcement_en": {"type": "text", "max": 300, "default": "", "label": "Announcement banner (English)"},
    "announcement_rw": {"type": "text", "max": 300, "default": "", "label": "Announcement banner (Kinyarwanda)"},
    "reminders_enabled": {"type": "bool", "default": True, "label": "Send reminders"},
    "email_reminders": {"type": "bool", "default": True, "label": "Allow email reminders"},
    "sms_reminders": {"type": "bool", "default": False, "label": "Allow SMS reminders"},
    "sms_daily_limit": {"type": "int", "min": 0, "max": 10, "default": 2, "label": "Most SMS per farmer per day"},
    "reminder_lead_days": {"type": "int", "min": 1, "max": 7, "default": 2, "label": "Remind this many days before a task"},
}


def _parse(key: str, raw):
    rule = SETTINGS[key]
    t = rule["type"]
    if t == "bool":
        if isinstance(raw, bool):
            return raw
        if str(raw).strip().lower() in ("1", "true", "yes", "on"):
            return True
        if str(raw).strip().lower() in ("0", "false", "no", "off"):
            return False
        raise ValueError("Choose on or off.")
    if t == "int":
        try:
            value = int(raw)
        except (TypeError, ValueError):
            raise ValueError("Enter a whole number.")
        if not rule["min"] <= value <= rule["max"]:
            raise ValueError(f"Enter a number from {rule['min']} to {rule['max']}.")
        return value
    if t == "choice":
        if str(raw) not in rule["options"]:
            raise ValueError("Choose one of the listed options.")
        return str(raw)
    value = " ".join(str(raw or "").split())
    if len(value) > rule["max"]:
        raise ValueError(f"Keep this under {rule['max']} characters.")
    return value


def _store(value) -> str:
    return "1" if value is True else "0" if value is False else str(value)


class SettingsStore:
    def __init__(self, db):
        self.db = db
        self._cache: dict | None = None
        self._loaded = 0.0

    def all(self) -> dict:
        import time
        if self._cache is None or time.monotonic() - self._loaded > 3:
            stored = {r["key"]: r["value"] for r in self.db.query("SELECT key, value FROM system_settings")}
            out = {}
            for key, rule in SETTINGS.items():
                try:
                    out[key] = _parse(key, stored[key]) if key in stored else rule["default"]
                except ValueError:
                    out[key] = rule["default"]
            self._cache, self._loaded = out, time.monotonic()
        return dict(self._cache)

    def get(self, key: str):
        return self.all()[key]

    def save(self, values: dict, actor_id: int | None) -> dict:
        """Validate every value first, then save. Returns {key: error} if anything is wrong (nothing saved)."""
        clean, errors = {}, {}
        for key, raw in values.items():
            if key not in SETTINGS:
                errors[key] = "Unknown setting."
                continue
            try:
                clean[key] = _parse(key, raw)
            except ValueError as exc:
                errors[key] = str(exc)
        if errors:
            return errors
        now = _now()
        for key, value in clean.items():
            self.db.execute(
                "INSERT INTO system_settings (key, value, updated_at, updated_by) VALUES (?, ?, ?, ?) "
                "ON CONFLICT (key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at, "
                "updated_by = excluded.updated_by", (key, _store(value), now, actor_id))
        self._cache = None
        return {}

    def claim_daily(self, key: str, today: str) -> bool:
        """True for exactly one caller per day, even across processes (used so only one worker sends reminders)."""
        self.db.execute("INSERT INTO system_settings (key, value, updated_at) VALUES (?, ?, ?) ON CONFLICT DO NOTHING",
                        (key, "1970-01-01", _now()))
        return self.db.execute("UPDATE system_settings SET value = ?, updated_at = ? WHERE key = ? AND value < ?",
                               (today, _now(), key, today)) > 0


class AuditStore:
    def __init__(self, db):
        self.db = db

    def log(self, actor: dict | None, action: str, target_type: str | None = None, target_id=None,
            detail: dict | str | None = None, ip: str | None = None) -> None:
        if isinstance(detail, dict):
            detail = json.dumps(detail, ensure_ascii=False, default=str)[:2000]
        self.db.execute(
            "INSERT INTO audit_logs (created_at, actor_id, actor_email, action, target_type, target_id, detail, ip) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (_now(), actor["id"] if actor else None, actor["email"] if actor else None, action, target_type,
             None if target_id is None else str(target_id), detail, ip))

    def list(self, q: str = "", action: str = "", limit: int = 50, offset: int = 0) -> tuple[list[dict], int]:
        where, params = "WHERE 1 = 1", []
        if action:
            where += " AND action = ?"
            params.append(action)
        if q:
            like = f"%{q.lower()}%"
            where += " AND (LOWER(COALESCE(actor_email, '')) LIKE ? OR LOWER(COALESCE(target_id, '')) LIKE ? OR LOWER(COALESCE(detail, '')) LIKE ?)"
            params += [like, like, like]
        total = self.db.query(f"SELECT COUNT(*) AS n FROM audit_logs {where}", tuple(params))[0]["n"]
        rows = self.db.query(f"SELECT * FROM audit_logs {where} ORDER BY id DESC LIMIT ? OFFSET ?",
                             (*params, limit, offset))
        return rows, total

    def actions(self) -> list[str]:
        return [r["action"] for r in self.db.query("SELECT DISTINCT action FROM audit_logs ORDER BY action")]
