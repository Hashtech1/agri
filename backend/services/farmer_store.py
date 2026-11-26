"""Farmer portal data: profile, farms, crops (plantings), activities, growth records, harvests, notifications.

Every query is scoped by user_id, so one farmer can never read or change another farmer's records.
Works on SQLite and Postgres through the adapter in sqldb.py. For Postgres the tables are created by
supabase/migrations/20260102000000_farmer_portal.sql; for SQLite they are created here.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

from backend.services.catalog_store import norm_key
from backend.services.i18n import tr

SQLITE_DDL = """
CREATE TABLE IF NOT EXISTS farmer_profiles (
    user_id INTEGER PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
    phone TEXT, district TEXT, sector TEXT,
    language TEXT NOT NULL DEFAULT 'en',
    created_at TEXT NOT NULL, updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS farms (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    name TEXT NOT NULL, district TEXT, sector TEXT, size_ha REAL,
    soil_type TEXT, water_source TEXT, notes TEXT, created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_farms_user ON farms(user_id);
CREATE TABLE IF NOT EXISTS plantings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    farm_id INTEGER NOT NULL REFERENCES farms(id) ON DELETE CASCADE,
    crop TEXT NOT NULL, variety TEXT, area_ha REAL,
    planting_date TEXT NOT NULL, expected_harvest_date TEXT,
    status TEXT NOT NULL DEFAULT 'growing' CHECK (status IN ('planned','growing','harvested','failed')),
    notes TEXT, created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_plantings_user ON plantings(user_id, farm_id);
CREATE TABLE IF NOT EXISTS activities (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    farm_id INTEGER NOT NULL REFERENCES farms(id) ON DELETE CASCADE,
    planting_id INTEGER REFERENCES plantings(id) ON DELETE SET NULL,
    type TEXT NOT NULL, title TEXT NOT NULL, due_date TEXT NOT NULL,
    done_at TEXT, notes TEXT, created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_activities_user ON activities(user_id, due_date);
CREATE TABLE IF NOT EXISTS growth_records (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    planting_id INTEGER NOT NULL REFERENCES plantings(id) ON DELETE CASCADE,
    recorded_on TEXT NOT NULL, stage TEXT NOT NULL, height_cm REAL, health TEXT,
    notes TEXT, created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_growth_planting ON growth_records(planting_id, recorded_on);
CREATE TABLE IF NOT EXISTS harvests (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    planting_id INTEGER NOT NULL REFERENCES plantings(id) ON DELETE CASCADE,
    harvested_on TEXT NOT NULL, quantity_kg REAL NOT NULL, quality TEXT, price_per_kg REAL,
    notes TEXT, created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_harvests_user ON harvests(user_id, harvested_on);
CREATE TABLE IF NOT EXISTS notifications (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    kind TEXT NOT NULL, title TEXT NOT NULL, body TEXT, link TEXT,
    dedupe_key TEXT NOT NULL, read_at TEXT, created_at TEXT NOT NULL,
    UNIQUE (user_id, dedupe_key)
);
CREATE INDEX IF NOT EXISTS idx_notifications_user ON notifications(user_id, read_at);
"""

# Columns a farmer may write, per table. user_id and created_at are always set by the server.
COLUMNS = {
    "farms": ["name", "district", "sector", "size_ha", "soil_type", "water_source", "notes"],
    "plantings": ["farm_id", "crop", "variety", "area_ha", "planting_date", "expected_harvest_date", "status", "notes"],
    "activities": ["farm_id", "planting_id", "type", "title", "due_date", "notes"],
    "growth_records": ["planting_id", "recorded_on", "stage", "height_cm", "health", "notes"],
    "harvests": ["planting_id", "harvested_on", "quantity_kg", "quality", "price_per_kg", "notes"],
}

_ALIAS = {"farms": "f", "plantings": "p", "activities": "a", "growth_records": "g", "harvests": "h"}
_LIST_SQL = {
    "farms": ("SELECT f.*, (SELECT COUNT(*) FROM plantings p WHERE p.farm_id = f.id) AS crop_count "
              "FROM farms f WHERE f.user_id = ?", "ORDER BY f.name"),
    "plantings": ("SELECT p.*, f.name AS farm_name, "
                  "(SELECT COUNT(*) FROM analyses x WHERE x.planting_id = p.id AND x.kind = 'disease') AS check_count, "
                  "(SELECT x.title FROM analyses x WHERE x.planting_id = p.id AND x.kind = 'disease' ORDER BY x.id DESC LIMIT 1) AS last_check, "
                  "(SELECT x.status FROM analyses x WHERE x.planting_id = p.id AND x.kind = 'disease' ORDER BY x.id DESC LIMIT 1) AS last_check_status, "
                  "(SELECT x.created_at FROM analyses x WHERE x.planting_id = p.id AND x.kind = 'disease' ORDER BY x.id DESC LIMIT 1) AS last_check_at "
                  "FROM plantings p JOIN farms f ON f.id = p.farm_id "
                  "WHERE p.user_id = ?", "ORDER BY p.planting_date DESC, p.id DESC"),
    "activities": ("SELECT a.*, f.name AS farm_name, p.crop AS crop FROM activities a "
                   "JOIN farms f ON f.id = a.farm_id LEFT JOIN plantings p ON p.id = a.planting_id "
                   "WHERE a.user_id = ?", "ORDER BY (a.done_at IS NOT NULL), a.due_date, a.id"),
    "growth_records": ("SELECT g.*, p.crop AS crop, f.name AS farm_name FROM growth_records g "
                       "JOIN plantings p ON p.id = g.planting_id JOIN farms f ON f.id = p.farm_id "
                       "WHERE g.user_id = ?", "ORDER BY g.recorded_on DESC, g.id DESC"),
    "harvests": ("SELECT h.*, p.crop AS crop, f.name AS farm_name, "
                 "(h.quantity_kg * COALESCE(h.price_per_kg, 0)) AS revenue FROM harvests h "
                 "JOIN plantings p ON p.id = h.planting_id JOIN farms f ON f.id = p.farm_id "
                 "WHERE h.user_id = ?", "ORDER BY h.harvested_on DESC, h.id DESC"),
}
# Filters a caller may use: name -> SQL column (the alias is filled in per table)
_FILTERS = {
    "plantings": {"farm_id": "p.farm_id", "status": "p.status"},
    "activities": {"farm_id": "a.farm_id", "planting_id": "a.planting_id"},
    "growth_records": {"planting_id": "g.planting_id", "farm_id": "p.farm_id"},
    "harvests": {"planting_id": "h.planting_id", "farm_id": "p.farm_id"},
}


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class FarmerStore:
    def __init__(self, db):
        self.db = db
        if db.dialect == "sqlite":
            db.script(SQLITE_DDL)

    # ------------------------------------------------------------------ profile
    def get_profile(self, uid: int) -> dict:
        rows = self.db.query("SELECT phone, district, sector, language, notify_email, notify_sms "
                             "FROM farmer_profiles WHERE user_id = ?", (uid,))
        if not rows:
            return {"phone": None, "district": None, "sector": None, "language": "en", "notify_email": True, "notify_sms": False}
        row = rows[0]
        row["notify_email"], row["notify_sms"] = bool(row["notify_email"]), bool(row["notify_sms"])
        return row

    def save_profile(self, uid: int, data: dict) -> None:
        now = _now()
        self.db.execute(
            "INSERT INTO farmer_profiles (user_id, phone, district, sector, language, notify_email, notify_sms, created_at, updated_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?) ON CONFLICT (user_id) DO UPDATE SET phone = excluded.phone, "
            "district = excluded.district, sector = excluded.sector, language = excluded.language, "
            "notify_email = excluded.notify_email, notify_sms = excluded.notify_sms, updated_at = excluded.updated_at",
            (uid, data.get("phone"), data.get("district"), data.get("sector"), data.get("language") or "en",
             bool(data.get("notify_email", True)), bool(data.get("notify_sms", False)), now, now))

    # ------------------------------------------------------------------ generic CRUD
    def list(self, table: str, uid: int, **filters) -> list[dict]:
        sql, order = _LIST_SQL[table]
        params: list = [uid]
        for key, value in filters.items():
            if value in (None, ""):
                continue
            if table == "activities" and key == "state":
                sql += " AND a.done_at IS NOT NULL" if value == "done" else " AND a.done_at IS NULL"
            elif key in _FILTERS.get(table, {}):
                sql += f" AND {_FILTERS[table][key]} = ?"
                params.append(value)
        return self.db.query(f"{sql} {order}", tuple(params))

    def get(self, table: str, item_id: int, uid: int) -> dict | None:
        sql, _ = _LIST_SQL[table]
        rows = self.db.query(f"{sql} AND {_ALIAS[table]}.id = ?", (uid, item_id))
        return rows[0] if rows else None

    def owns(self, table: str, item_id, uid: int) -> bool:
        if item_id in (None, ""):
            return False
        return bool(self.db.query(f"SELECT 1 AS ok FROM {table} WHERE id = ? AND user_id = ?", (item_id, uid)))

    def create(self, table: str, uid: int, data: dict) -> int:
        cols = [c for c in COLUMNS[table] if c in data]
        names = ", ".join(["user_id", *cols, "created_at"])
        marks = ", ".join("?" for _ in range(len(cols) + 2))
        return self.db.insert(f"INSERT INTO {table} ({names}) VALUES ({marks})",
                              (uid, *[data[c] for c in cols], _now()))

    def update(self, table: str, item_id: int, uid: int, data: dict) -> bool:
        cols = [c for c in COLUMNS[table] if c in data]
        if not cols:
            return self.owns(table, item_id, uid)
        sets = ", ".join(f"{c} = ?" for c in cols)
        return self.db.execute(f"UPDATE {table} SET {sets} WHERE id = ? AND user_id = ?",
                               (*[data[c] for c in cols], item_id, uid)) > 0

    def delete(self, table: str, item_id: int, uid: int) -> bool:
        if table == "plantings":  # keep the plant checks, only drop the link
            self.db.execute("UPDATE analyses SET planting_id = NULL WHERE planting_id = ? AND user_id = ?", (item_id, uid))
        elif table == "farms":
            self.db.execute("UPDATE analyses SET planting_id = NULL WHERE user_id = ? AND planting_id IN "
                            "(SELECT id FROM plantings WHERE farm_id = ?)", (uid, item_id))
        return self.db.execute(f"DELETE FROM {table} WHERE id = ? AND user_id = ?", (item_id, uid)) > 0

    # ------------------------------------------------------------------ small actions
    def set_done(self, item_id: int, uid: int, done: bool) -> bool:
        return self.db.execute("UPDATE activities SET done_at = ? WHERE id = ? AND user_id = ?",
                               (_now() if done else None, item_id, uid)) > 0

    def mark_harvested(self, planting_id: int, uid: int) -> None:
        self.db.execute("UPDATE plantings SET status = 'harvested' WHERE id = ? AND user_id = ?", (planting_id, uid))

    # ------------------------------------------------------------------ dashboard
    def dashboard(self, uid: int, today: date) -> dict:
        t, week, month, two_weeks = today.isoformat(), (today + timedelta(days=7)).isoformat(), \
            (today + timedelta(days=30)).isoformat(), (today - timedelta(days=14)).isoformat()
        one = lambda sql, p=(): self.db.query(sql, p)[0]["n"]  # noqa: E731
        stats = {
            "farms": one("SELECT COUNT(*) AS n FROM farms WHERE user_id = ?", (uid,)),
            "area_ha": self.db.query("SELECT COALESCE(SUM(size_ha), 0) AS n FROM farms WHERE user_id = ?", (uid,))[0]["n"],
            "active_crops": one("SELECT COUNT(*) AS n FROM plantings WHERE user_id = ? AND status = 'growing'", (uid,)),
            "open_tasks": one("SELECT COUNT(*) AS n FROM activities WHERE user_id = ? AND done_at IS NULL", (uid,)),
            "overdue_tasks": one("SELECT COUNT(*) AS n FROM activities WHERE user_id = ? AND done_at IS NULL AND due_date < ?", (uid, t)),
            "harvest_kg_year": self.db.query(
                "SELECT COALESCE(SUM(quantity_kg), 0) AS n FROM harvests WHERE user_id = ? AND harvested_on >= ?",
                (uid, f"{today.year}-01-01"))[0]["n"],
            "unread": one("SELECT COUNT(*) AS n FROM notifications WHERE user_id = ? AND read_at IS NULL", (uid,)),
        }
        upcoming = self.db.query(
            "SELECT a.*, f.name AS farm_name, p.crop AS crop FROM activities a JOIN farms f ON f.id = a.farm_id "
            "LEFT JOIN plantings p ON p.id = a.planting_id "
            "WHERE a.user_id = ? AND a.done_at IS NULL AND a.due_date <= ? ORDER BY a.due_date, a.id LIMIT 8", (uid, week))
        harvest_soon = self.db.query(
            "SELECT p.*, f.name AS farm_name FROM plantings p JOIN farms f ON f.id = p.farm_id "
            "WHERE p.user_id = ? AND p.status = 'growing' AND p.expected_harvest_date IS NOT NULL "
            "AND p.expected_harvest_date <= ? ORDER BY p.expected_harvest_date LIMIT 5", (uid, month))
        needs_growth = self.db.query(
            "SELECT p.id, p.crop, f.name AS farm_name FROM plantings p JOIN farms f ON f.id = p.farm_id "
            "WHERE p.user_id = ? AND p.status = 'growing' AND p.planting_date <= ? "
            "AND NOT EXISTS (SELECT 1 FROM growth_records g WHERE g.planting_id = p.id AND g.recorded_on >= ?) "
            "ORDER BY p.planting_date LIMIT 5", (uid, two_weeks, two_weeks))
        return {"stats": stats, "upcoming": upcoming, "harvest_soon": harvest_soon, "needs_growth": needs_growth}

    # ------------------------------------------------------------------ notifications
    def refresh_reminders(self, uid: int, today: date, lang: str = "en", lead_days: int = 2, crop_names: dict | None = None) -> int:
        """Create reminders for tasks and harvests that are close. Safe to call often: duplicates are ignored.
        Returns how many new reminders were created."""
        before = self.db.query("SELECT COUNT(*) AS n FROM notifications WHERE user_id = ?", (uid,))[0]["n"]
        soon = (today + timedelta(days=lead_days)).isoformat()
        for a in self.db.query(
                "SELECT a.id, a.title, a.due_date, f.name AS farm_name FROM activities a JOIN farms f ON f.id = a.farm_id "
                "WHERE a.user_id = ? AND a.done_at IS NULL AND a.due_date <= ?", (uid, soon)):
            overdue = a["due_date"] < today.isoformat()
            self._notify(uid, "overdue" if overdue else "reminder",
                         tr(lang, "Overdue: {title}" if overdue else "Coming up: {title}", title=a["title"]),
                         tr(lang, "{farm}. Due {date}.", farm=a["farm_name"], date=a["due_date"]), "#/activities",
                         f"task:{a['id']}:{'late' if overdue else 'soon'}")
        for p in self.db.query(
                "SELECT p.id, p.crop, p.expected_harvest_date, f.name AS farm_name FROM plantings p "
                "JOIN farms f ON f.id = p.farm_id WHERE p.user_id = ? AND p.status = 'growing' "
                "AND p.expected_harvest_date IS NOT NULL AND p.expected_harvest_date <= ?",
                (uid, (today + timedelta(days=7)).isoformat())):
            self._notify(uid, "harvest", tr(lang, "Harvest time for {crop}", crop=(crop_names or {}).get(norm_key(p["crop"]), p["crop"])),
                         tr(lang, "{farm}. Expected {date}.", farm=p["farm_name"], date=p["expected_harvest_date"]),
                         "#/harvests", f"harvest:{p['id']}")
        after = self.db.query("SELECT COUNT(*) AS n FROM notifications WHERE user_id = ?", (uid,))[0]["n"]
        return after - before

    def _notify(self, uid, kind, title, body, link, key) -> None:
        self.db.execute(
            "INSERT INTO notifications (user_id, kind, title, body, link, dedupe_key, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?) ON CONFLICT DO NOTHING", (uid, kind, title, body, link, key, _now()))

    def notifications(self, uid: int, limit: int = 50) -> list[dict]:
        return self.db.query(
            "SELECT id, kind, title, body, link, read_at, created_at FROM notifications "
            "WHERE user_id = ? ORDER BY id DESC LIMIT ?", (uid, limit))

    def mark_read(self, uid: int, item_id: int | None = None) -> None:
        if item_id is None:
            self.db.execute("UPDATE notifications SET read_at = ? WHERE user_id = ? AND read_at IS NULL", (_now(), uid))
        else:
            self.db.execute("UPDATE notifications SET read_at = ? WHERE id = ? AND user_id = ?", (_now(), item_id, uid))

    # ------------------------------------------------------------------ plant checks linked to a crop
    def checks_for(self, uid: int, planting_id: int, limit: int = 20) -> list[dict]:
        return self.db.query(
            "SELECT id, created_at, crop, title, confidence, status FROM analyses "
            "WHERE user_id = ? AND planting_id = ? AND kind = 'disease' ORDER BY id DESC LIMIT ?", (uid, planting_id, limit))

    # ------------------------------------------------------------------ admin-written recommendations
    def matching_recommendations(self, uid: int, today: date, lang: str) -> list[dict]:
        rows = self.db.query(
            "SELECT id, text_en, text_rw, crop_key, district FROM recommendations WHERE active = ? "
            "AND (starts_on IS NULL OR starts_on <= ?) AND (ends_on IS NULL OR ends_on >= ?) ORDER BY id DESC LIMIT 50",
            (True, today.isoformat(), today.isoformat()))
        if not rows:
            return []
        crops = {norm_key(r["crop"]) for r in self.db.query(
            "SELECT crop FROM plantings WHERE user_id = ? AND status IN ('growing', 'planned')", (uid,))}
        places = {(r["district"] or "").strip().lower() for r in self.db.query("SELECT district FROM farms WHERE user_id = ?", (uid,))}
        places.add((self.get_profile(uid).get("district") or "").strip().lower())
        out = []
        for r in rows:
            if r["crop_key"] and norm_key(r["crop_key"]) not in crops:
                continue
            if r["district"] and r["district"].strip().lower() not in places:
                continue
            out.append({"id": r["id"], "text": (r["text_rw"] if lang == "rw" and r["text_rw"] else r["text_en"])})
        return out[:5]

    # ------------------------------------------------------------------ reports
    def report(self, uid: int, year: int, farm_id: int | None) -> dict:
        start, end = f"{year}-01-01", f"{year + 1}-01-01"
        farm_sql, farm_p = ("AND p.farm_id = ?", (farm_id,)) if farm_id else ("", ())
        crops = self.db.query(
            f"SELECT p.crop AS crop, COUNT(*) AS plantings, COALESCE(SUM(p.area_ha), 0) AS area_ha FROM plantings p "
            f"WHERE p.user_id = ? AND p.planting_date >= ? AND p.planting_date < ? {farm_sql} "
            f"GROUP BY p.crop ORDER BY p.crop", (uid, start, end, *farm_p))
        harvests = self.db.query(
            f"SELECT p.crop AS crop, COUNT(*) AS harvests, SUM(h.quantity_kg) AS quantity_kg, "
            f"SUM(h.quantity_kg * COALESCE(h.price_per_kg, 0)) AS revenue FROM harvests h "
            f"JOIN plantings p ON p.id = h.planting_id WHERE h.user_id = ? AND h.harvested_on >= ? "
            f"AND h.harvested_on < ? {farm_sql} GROUP BY p.crop ORDER BY p.crop", (uid, start, end, *farm_p))
        act_sql = "AND a.farm_id = ?" if farm_id else ""
        act_p = (farm_id,) if farm_id else ()
        activities = self.db.query(
            f"SELECT a.type AS type, COUNT(*) AS total, "
            f"SUM(CASE WHEN a.done_at IS NOT NULL THEN 1 ELSE 0 END) AS done FROM activities a "
            f"WHERE a.user_id = ? AND a.due_date >= ? AND a.due_date < ? {act_sql} GROUP BY a.type ORDER BY a.type",
            (uid, start, end, *act_p))
        growth = self.db.query(
            f"SELECT COUNT(*) AS n FROM growth_records g JOIN plantings p ON p.id = g.planting_id "
            f"WHERE g.user_id = ? AND g.recorded_on >= ? AND g.recorded_on < ? {farm_sql}", (uid, start, end, *farm_p))[0]["n"]
        return {"year": year, "crops": crops, "harvests": harvests, "activities": activities, "growth_records": growth,
                "totals": {"quantity_kg": sum(h["quantity_kg"] or 0 for h in harvests),
                           "revenue": sum(h["revenue"] or 0 for h in harvests)}}
