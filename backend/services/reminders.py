"""Sends reminders by email and SMS: one short digest per farmer per run, each reminder at most once per channel."""
from __future__ import annotations

import logging
import threading
import time
from datetime import datetime, timedelta, timezone

from backend.services.catalog_store import norm_key
from backend.services.i18n import norm, tr
from backend.services.sms import normalize_phone
from backend.services.timeutil import local_now, local_today

log = logging.getLogger(__name__)
KINDS = ("reminder", "overdue", "harvest")


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class ReminderService:
    def __init__(self, config, layer, mailer, sms):
        self.cfg, self.layer, self.mailer, self.sms = config, layer, mailer, sms

    def _link(self) -> str:
        return (self.cfg.APP_BASE_URL.rstrip("/") + "/farmer") if self.cfg.APP_BASE_URL else ""

    def run(self) -> dict:
        st = self.layer.settings.all()
        stats = {"enabled": st["reminders_enabled"], "farmers": 0, "created": 0, "emails": 0, "sms": 0,
                 "email_failed": 0, "sms_failed": 0, "sms_skipped_limit": 0}
        if not st["reminders_enabled"]:
            return stats
        db, today = self.layer.db, local_today(self.cfg.TIMEZONE)
        cutoff = (datetime.now(timezone.utc) - timedelta(days=2)).isoformat(timespec="seconds")
        farmers = db.query(
            "SELECT u.id, u.email, u.name, p.phone AS phone, COALESCE(p.language, 'en') AS language, "
            "COALESCE(p.notify_email, ?) AS notify_email, COALESCE(p.notify_sms, ?) AS notify_sms "
            "FROM users u LEFT JOIN farmer_profiles p ON p.user_id = u.id WHERE u.is_active = ? AND u.role = 'farmer'",
            (True, False, True))
        names: dict = {}
        for f in farmers:
            stats["farmers"] += 1
            lang = norm(f["language"])
            if lang not in names:
                names[lang] = {}
                for c in self.layer.catalog.crops(lang):
                    names[lang][norm_key(c["name_en"])] = names[lang][norm_key(c["key"])] = c["name"]
            stats["created"] += self.layer.farmer.refresh_reminders(f["id"], today, lang, st["reminder_lead_days"], names[lang])
            pending = db.query(
                "SELECT id, kind, title, body, emailed_at, sms_at FROM notifications WHERE user_id = ? AND read_at IS NULL "
                "AND created_at >= ? AND kind IN ('reminder', 'overdue', 'harvest') ORDER BY id", (f["id"], cutoff))
            if bool(f["notify_email"]) and st["email_reminders"]:
                self._email(f, lang, [n for n in pending if not n["emailed_at"]], stats)
            if bool(f["notify_sms"]) and st["sms_reminders"]:
                self._sms(f, lang, [n for n in pending if not n["sms_at"]], st["sms_daily_limit"], today, stats)
        log.info("Reminders: %s", stats)
        return stats

    # ------------------------------------------------------------------ channels
    def _email(self, f: dict, lang: str, items: list[dict], stats: dict) -> None:
        if not items:
            return
        lines = "\n".join(f"- {n['title']}" + (f" ({n['body']})" if n["body"] else "") for n in items)
        body = tr(lang, "Hello {name},\n\nHere is what needs your attention on your farm:\n\n{items}\n\nOpen the Farmer Portal: {url}\n\nYou can turn these reminders off in My profile.\n",
                  name=f["name"], items=lines, url=self._link() or "")
        result = self.mailer.send_text(f["email"], tr(lang, "Farm reminders: {n}", n=len(items)), body)
        if result == "sent":
            self._mark(f["id"], items, "emailed_at")
            stats["emails"] += 1
        elif result == "failed":
            stats["email_failed"] += 1

    def _sms(self, f: dict, lang: str, items: list[dict], limit: int, today, stats: dict) -> None:
        phone = normalize_phone(f["phone"])
        if not items or not phone or not self.sms.enabled:
            return
        sent_today = self.layer.db.query(
            "SELECT COUNT(DISTINCT sms_at) AS n FROM notifications WHERE user_id = ? AND sms_at >= ?",
            (f["id"], today.isoformat()))[0]["n"]
        if sent_today >= limit:
            stats["sms_skipped_limit"] += 1
            return
        counts = {k: sum(1 for n in items if n["kind"] == k) for k in KINDS}
        parts = []
        if counts["overdue"]:
            parts.append(tr(lang, "{n} overdue", n=counts["overdue"]))
        if counts["reminder"]:
            parts.append(tr(lang, "{n} due soon", n=counts["reminder"]))
        if counts["harvest"]:
            parts.append(tr(lang, "{n} harvest", n=counts["harvest"]))
        text = " ".join(tr(lang, "Farmer Portal: {summary} {url}", summary=", ".join(parts) + ".", url=self._link()).split())
        result = self.sms.send(phone, text[:300])
        if result == "sent":
            self._mark(f["id"], items, "sms_at")
            stats["sms"] += 1
        elif result == "failed":
            stats["sms_failed"] += 1

    def _mark(self, uid: int, items: list[dict], column: str) -> None:
        now = _now()
        for n in items:  # one timestamp per send, so the daily SMS limit can count sends
            self.layer.db.execute(f"UPDATE notifications SET {column} = ? WHERE id = ? AND user_id = ?", (now, n["id"], uid))

    # ------------------------------------------------------------------ scheduling
    def run_if_due(self) -> dict | None:
        """Run once per local day after REMINDER_HOUR. The claim is stored in the database, so several workers
        or servers never send the same day's reminders twice."""
        now = local_now(self.cfg.TIMEZONE)
        if now.hour < self.cfg.REMINDER_HOUR:
            return None
        if not self.layer.settings.claim_daily("reminders_last_run", now.date().isoformat()):
            return None
        return self.run()

    def start_scheduler(self) -> threading.Thread:
        def loop():
            while True:
                try:
                    self.run_if_due()
                except Exception:
                    log.exception("Reminder run failed")
                time.sleep(600)
        t = threading.Thread(target=loop, name="reminders", daemon=True)
        t.start()
        return t
