"""Dates for farm work follow the farmer's local day (Rwanda is UTC+2), not the server's."""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone


def local_now(tzname: str = "Africa/Kigali") -> datetime:
    try:
        from zoneinfo import ZoneInfo
        return datetime.now(ZoneInfo(tzname))
    except Exception:  # no tz database on this machine: fall back to a fixed UTC+2
        return datetime.now(timezone(timedelta(hours=2)))


def local_today(tzname: str = "Africa/Kigali") -> date:
    return local_now(tzname).date()


RW_MONTHS = ["Mutarama", "Gashyantare", "Werurwe", "Mata", "Gicurasi", "Kamena", "Nyakanga", "Kanama", "Nzeri",
             "Ukwakira", "Ugushyingo", "Ukuboza"]


def nice_date(iso, lang: str = "en") -> str:
    d = date.fromisoformat(str(iso)[:10])
    return f"{d.day} {RW_MONTHS[d.month - 1]} {d.year}" if lang == "rw" else f"{d.day} {d.strftime('%b %Y')}"
