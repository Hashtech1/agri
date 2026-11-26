"""Farmer portal API (/api/farmer/*). Every route needs a signed-in farmer and only touches that farmer's data."""
from __future__ import annotations

import csv
import io
import re
from datetime import date, timedelta

from flask import Blueprint, Response, current_app, g, jsonify, request

from backend.auth import AuthError, current_user_id, role_required
from backend.services.catalog_store import norm_key
from backend.services.i18n import norm, tr
from backend.services.timeutil import local_today, nice_date

bp = Blueprint("farmer", __name__, url_prefix="/api/farmer")

SOILS = ["clay", "loam", "sandy", "silt", "peat", "other"]
WATER = ["rain-fed", "irrigated", "river or stream", "borehole or well", "other"]
STATUSES = ["planned", "growing", "harvested", "failed"]
ACTIVITY_TYPES = ["watering", "fertilising", "weeding", "spraying", "pruning", "planting", "harvesting", "other"]
STAGES = ["germination", "seedling", "vegetative", "flowering", "fruiting", "maturity"]
HEALTH = ["good", "fair", "poor"]
QUALITY = ["good", "average", "poor"]
LANGUAGES = ["en", "rw"]
PHONE_RE = re.compile(r"^\+?[0-9 ()\-]{7,20}$")

# Field rules per table: type, limits, required. Unknown fields sent by the client are ignored.
SPEC = {
    "farms": {
        "name": {"t": "str", "max": 80, "req": True}, "district": {"t": "str", "max": 80},
        "sector": {"t": "str", "max": 80}, "size_ha": {"t": "float", "min": 0, "max": 100000},
        "soil_type": {"t": "choice", "opts": SOILS}, "water_source": {"t": "choice", "opts": WATER},
        "notes": {"t": "str", "max": 500},
    },
    "plantings": {
        "farm_id": {"t": "ref", "table": "farms", "req": True}, "crop": {"t": "str", "max": 60, "req": True},
        "variety": {"t": "str", "max": 60}, "area_ha": {"t": "float", "min": 0, "max": 100000},
        "planting_date": {"t": "date", "req": True}, "expected_harvest_date": {"t": "date"},
        "status": {"t": "choice", "opts": STATUSES, "default": "growing"}, "notes": {"t": "str", "max": 500},
    },
    "activities": {
        "farm_id": {"t": "ref", "table": "farms", "req": True}, "planting_id": {"t": "ref", "table": "plantings"},
        "type": {"t": "choice", "opts": ACTIVITY_TYPES, "req": True}, "title": {"t": "str", "max": 120, "req": True},
        "due_date": {"t": "date", "req": True}, "notes": {"t": "str", "max": 500},
    },
    "growth_records": {
        "planting_id": {"t": "ref", "table": "plantings", "req": True}, "recorded_on": {"t": "date", "req": True},
        "stage": {"t": "choice", "opts": STAGES, "req": True}, "height_cm": {"t": "float", "min": 0, "max": 5000},
        "health": {"t": "choice", "opts": HEALTH}, "notes": {"t": "str", "max": 500},
    },
    "harvests": {
        "planting_id": {"t": "ref", "table": "plantings", "req": True}, "harvested_on": {"t": "date", "req": True},
        "quantity_kg": {"t": "float", "min": 0, "max": 100000000, "req": True},
        "quality": {"t": "choice", "opts": QUALITY}, "price_per_kg": {"t": "float", "min": 0, "max": 1000000},
        "notes": {"t": "str", "max": 500},
    },
}


# ---------------------------------------------------------------------- helpers
def _store():
    return current_app.extensions["farmer"]


def _agri():
    return current_app.extensions["agri"]


def _cfg():
    return current_app.extensions["auth"]["config"]


def _layer():
    return current_app.extensions["layer"]


def _today() -> date:
    return local_today(_cfg().TIMEZONE)


def _lang() -> str:
    """Language of the page (X-Lang header), else the farmer's saved choice."""
    header = request.headers.get("X-Lang")
    if header in ("en", "rw"):
        return header
    uid = current_user_id()
    return norm(_store().get_profile(uid).get("language")) if uid else "en"


def farmer_required(fn):
    """The farmer portal always needs a real account, even if the main app runs with AUTH_REQUIRED=0."""
    return role_required("farmer")(fn)


def _json() -> dict:
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise AuthError("Send the form values as JSON.")
    return data


def _parse_date(raw, field: str) -> str:
    try:
        d = date.fromisoformat(str(raw))
    except ValueError:
        raise ValueError("Enter a valid date.")
    if not (date(2000, 1, 1) <= d <= _today() + timedelta(days=366 * 5)):
        raise ValueError("That date looks wrong. Check the year.")
    return d.isoformat()


def clean(table: str, data: dict, uid: int) -> dict:
    """Validate and normalise a record. Raises AuthError(400) with per-field messages."""
    out: dict = {}
    errors: dict[str, str] = {}
    for name, rule in SPEC[table].items():
        raw = data.get(name)
        blank = raw is None or (isinstance(raw, str) and not raw.strip())
        if blank:
            if rule.get("req"):
                errors[name] = "This field is required."
            else:
                out[name] = rule.get("default")
            continue
        try:
            t = rule["t"]
            if t == "str":
                value = " ".join(str(raw).split())
                if len(value) > rule["max"]:
                    raise ValueError(f"Keep this under {rule['max']} characters.")
            elif t == "float":
                value = float(raw)
                if value != value or not (rule["min"] <= value <= rule["max"]):
                    raise ValueError(f"Enter a number between {rule['min']:g} and {rule['max']:g}.")
            elif t == "choice":
                value = str(raw).strip()
                if value not in rule["opts"]:
                    raise ValueError("Choose one of the listed options.")
            elif t == "date":
                value = _parse_date(raw, name)
            elif t == "ref":
                try:
                    value = int(raw)
                except (TypeError, ValueError):
                    raise ValueError("Choose an item from the list.")
                if not _store().owns(rule["table"], value, uid):
                    raise ValueError("Choose an item from your own list.")
            else:  # pragma: no cover
                raise ValueError("Invalid.")
            out[name] = value
        except (ValueError, TypeError) as exc:
            errors[name] = str(exc) if str(exc) and "could not convert" not in str(exc) else "Enter a valid number."
    if table == "plantings" and not errors:
        planted, expected = out.get("planting_date"), out.get("expected_harvest_date")
        if planted and expected and expected < planted:
            errors["expected_harvest_date"] = "Harvest cannot be before planting."
    if table == "activities" and not errors and out.get("planting_id") and out.get("farm_id"):
        planting = _store().get("plantings", out["planting_id"], uid)
        if planting and planting["farm_id"] != out["farm_id"]:
            errors["planting_id"] = "That crop is not on the selected farm."
    if errors:
        raise AuthError("Fix the highlighted fields.", 400, errors)
    return out


# ---------------------------------------------------------------------- profile
@bp.get("/profile")
@farmer_required
def profile_get():
    return jsonify(ok=True, profile=_store().get_profile(current_user_id()), user=g.user["name"])


@bp.put("/profile")
@farmer_required
def profile_save():
    data = _json()
    out, errors = {}, {}
    for key in ("district", "sector"):
        value = " ".join(str(data.get(key) or "").split())
        if len(value) > 80:
            errors[key] = "Keep this under 80 characters."
        out[key] = value or None
    phone = " ".join(str(data.get("phone") or "").split())
    if phone and not PHONE_RE.match(phone):
        errors["phone"] = "Enter a phone number like +250 788 123 456."
    out["phone"] = phone or None
    language = str(data.get("language") or "en")
    if language not in LANGUAGES:
        errors["language"] = "Choose a language from the list."
    out["language"] = language
    out["notify_email"] = bool(data.get("notify_email", True))
    out["notify_sms"] = bool(data.get("notify_sms", False))
    if out["notify_sms"] and not out["phone"] and "phone" not in errors:
        errors["phone"] = "Add a phone number to get SMS reminders."
    if errors:
        raise AuthError("Fix the highlighted fields.", 400, errors)
    _store().save_profile(current_user_id(), out)
    return jsonify(ok=True, profile=out)


# ---------------------------------------------------------------------- CRUD for farms, crops, activities, growth, harvests
def _register_crud(url: str, table: str, filters: tuple[str, ...] = ()):
    def list_items():
        uid = current_user_id()
        args = {k: request.args.get(k) for k in filters}
        return jsonify(ok=True, items=_store().list(table, uid, **args))

    def create_item():
        uid = current_user_id()
        data = clean(table, _json(), uid)
        item_id = _store().create(table, uid, data)
        if table == "harvests" and _json().get("mark_harvested"):
            _store().mark_harvested(data["planting_id"], uid)
        return jsonify(ok=True, item=_store().get(table, item_id, uid)), 201

    def update_item(item_id: int):
        uid = current_user_id()
        if not _store().owns(table, item_id, uid):
            return jsonify(ok=False, error="That record was not found."), 404
        merged = {**{k: v for k, v in (_store().get(table, item_id, uid) or {}).items() if k in SPEC[table]}, **_json()}
        _store().update(table, item_id, uid, clean(table, merged, uid))
        return jsonify(ok=True, item=_store().get(table, item_id, uid))

    def delete_item(item_id: int):
        if not _store().delete(table, item_id, current_user_id()):
            return jsonify(ok=False, error="That record was not found."), 404
        return jsonify(ok=True)

    for fn, rule, methods in ((list_items, f"/{url}", ["GET"]), (create_item, f"/{url}", ["POST"]),
                              (update_item, f"/{url}/<int:item_id>", ["PUT"]),
                              (delete_item, f"/{url}/<int:item_id>", ["DELETE"])):
        bp.add_url_rule(rule, endpoint=f"{url}_{fn.__name__}", view_func=farmer_required(fn), methods=methods)


_register_crud("farms", "farms")
_register_crud("crops", "plantings", ("farm_id", "status"))
_register_crud("activities", "activities", ("farm_id", "planting_id", "state"))
_register_crud("growth", "growth_records", ("planting_id", "farm_id"))
_register_crud("harvests", "harvests", ("planting_id", "farm_id"))


@bp.post("/activities/<int:item_id>/done")
@farmer_required
def activity_done(item_id: int):
    done = bool(_json().get("done", True))
    if not _store().set_done(item_id, current_user_id(), done):
        return jsonify(ok=False, error="That task was not found."), 404
    return jsonify(ok=True, item=_store().get("activities", item_id, current_user_id()))


# ---------------------------------------------------------------------- dashboard + tips
def _nice(iso: str) -> str:
    d = date.fromisoformat(str(iso)[:10])
    return f"{d.day} {d.strftime('%b %Y')}"


def _crop_names(lang: str) -> dict:
    """normalised crop name -> name in the farmer's language (from the crop catalog)."""
    out = {}
    for c in _layer().catalog.crops(lang):
        out[norm_key(c["name_en"])] = out[norm_key(c["key"])] = c["name"]
    return out


def _localized_title(title: str, lang: str) -> str:
    """History titles are saved in English; show the disease name in the farmer's language."""
    if lang != "rw":
        return title
    provider = current_app.extensions["provider"]
    for label in provider.labels:
        if provider.entry(label, "en")["display_name"] == title:
            return provider.entry(label, "rw")["display_name"]
    return title


def _tips(uid: int, dash: dict, lang: str) -> list[dict]:
    stats, tips, names = dash["stats"], [], _crop_names(lang)
    label = lambda c: names.get(norm_key(c), str(c).title())  # noqa: E731
    if stats["farms"] == 0:
        tips.append({"level": "info", "text": tr(lang, "Start by registering your farm. Everything else in the portal hangs off it."), "link": "#/farms"})
    elif stats["active_crops"] == 0:
        tips.append({"level": "info", "text": tr(lang, "Add the crops you are growing so the portal can track growth and remind you of harvest dates."), "link": "#/crops"})
    if stats["overdue_tasks"]:
        n = stats["overdue_tasks"]
        tips.append({"level": "warn", "text": tr(lang, "{n} farm tasks are overdue. Finish or reschedule them." if n > 1
                                                  else "{n} farm task is overdue. Finish or reschedule it.", n=n), "link": "#/activities"})
    for p in dash["harvest_soon"][:2]:
        tips.append({"level": "info", "text": tr(lang, "{crop} on {farm} is due for harvest around {date}.", crop=label(p["crop"]),
                                                  farm=p["farm_name"], date=nice_date(p["expected_harvest_date"], lang)), "link": "#/harvests"})
    for p in dash["needs_growth"][:2]:
        tips.append({"level": "info", "text": tr(lang, "No growth record for {crop} on {farm} in the last 2 weeks. A quick note helps you spot problems early.",
                                                  crop=label(p["crop"]), farm=p["farm_name"]), "link": "#/growth"})
    # Recent confident disease results, from the existing history
    cutoff = (_today() - timedelta(days=10)).isoformat()
    for item in _agri()["history"].list(15, user_id=uid):
        if item["kind"] == "disease" and item["status"] == "confident" and item["created_at"][:10] >= cutoff \
                and item["title"].lower() not in ("healthy plant", "healthy"):
            name = _localized_title(item["title"], lang)
            if item["crop"]:
                text = tr(lang, "{disease} on {crop} was found recently. Check the plants again 5 to 7 days after treatment.", disease=name, crop=label(item["crop"]))
            else:
                text = tr(lang, "{disease} was found recently. Check the plants again 5 to 7 days after treatment.", disease=name)
            tips.append({"level": "warn", "text": text, "link": "#/history"})
            break
    return tips


@bp.get("/dashboard")
@farmer_required
def dashboard():
    uid, lang = current_user_id(), _lang()
    settings = _layer().settings.all()
    _store().refresh_reminders(uid, _today(), lang, settings["reminder_lead_days"], _crop_names(lang))
    dash = _store().dashboard(uid, _today())
    recent = [i for i in _agri()["history"].list(10, user_id=uid) if i["kind"] == "disease"][:4]
    banner = (settings["announcement_rw"] or settings["announcement_en"]) if lang == "rw" else settings["announcement_en"]
    return jsonify(ok=True, name=g.user["name"], today=_today().isoformat(), **dash, tips=_tips(uid, dash, lang),
                   recent_diagnoses=recent, recommendations=_store().matching_recommendations(uid, _today(), lang),
                   announcement=banner)


# ---------------------------------------------------------------------- notifications
@bp.get("/notifications")
@farmer_required
def notifications():
    uid = current_user_id()
    lang = _lang()
    _store().refresh_reminders(uid, _today(), lang, _layer().settings.get("reminder_lead_days"), _crop_names(lang))
    items = _store().notifications(uid)
    return jsonify(ok=True, items=items, unread=sum(1 for i in items if not i["read_at"]))


@bp.post("/notifications/read-all")
@farmer_required
def notifications_read_all():
    _store().mark_read(current_user_id())
    return jsonify(ok=True)


@bp.post("/notifications/<int:item_id>/read")
@farmer_required
def notification_read(item_id: int):
    _store().mark_read(current_user_id(), item_id)
    return jsonify(ok=True)


# ---------------------------------------------------------------------- crop links, catalog, learning articles
@bp.get("/crops/<int:item_id>/checks")
@farmer_required
def crop_checks(item_id: int):
    uid = current_user_id()
    if not _store().owns("plantings", item_id, uid):
        return jsonify(ok=False, error="That record was not found."), 404
    return jsonify(ok=True, items=_store().checks_for(uid, item_id))


@bp.get("/catalog/crops")
@farmer_required
def catalog_crops():
    items = _layer().catalog.crops(_lang())
    return jsonify(ok=True, items=[{k: c[k] for k in ("key", "name", "name_en", "name_rw", "category", "days_to_maturity", "notes")} for c in items])


@bp.get("/learn")
@farmer_required
def learn():
    lang = _lang()
    items = _layer().catalog.articles(lang)
    return jsonify(ok=True, items=[{"id": a["id"], "title": a["title"], "body": a["body"], "category": a["category"],
                                    "updated_at": a["updated_at"]} for a in items])


# ---------------------------------------------------------------------- reports
def _year_farm():
    try:
        year = int(request.args.get("year") or _today().year)
        farm_id = int(request.args["farm_id"]) if request.args.get("farm_id") else None
    except ValueError:
        raise AuthError("Choose a valid year and farm.")
    if not 2000 <= year <= 2100:
        raise AuthError("Choose a valid year.")
    if farm_id and not _store().owns("farms", farm_id, current_user_id()):
        raise AuthError("That farm was not found.", 404)
    return year, farm_id


@bp.get("/reports/summary")
@farmer_required
def report_summary():
    uid = current_user_id()
    year, farm_id = _year_farm()
    report = _store().report(uid, year, farm_id)
    diseases: dict[str, int] = {}
    for item in _agri()["history"].list(100, user_id=uid):  # the 100 most recent results
        if item["kind"] == "disease" and item["created_at"][:4] == str(year) and item["status"] != "unrecognised":
            diseases[item["title"]] = diseases.get(item["title"], 0) + 1
    report["diagnoses"] = [{"disease": k, "count": v} for k, v in sorted(diseases.items(), key=lambda kv: -kv[1])]
    report["farm_id"] = farm_id
    return jsonify(ok=True, **report)


_EXPORTS = {
    "farms": ("farms", ["name", "district", "sector", "size_ha", "soil_type", "water_source", "notes"]),
    "crops": ("plantings", ["farm_name", "crop", "variety", "area_ha", "planting_date", "expected_harvest_date", "status", "notes"]),
    "activities": ("activities", ["farm_name", "crop", "type", "title", "due_date", "done_at", "notes"]),
    "growth": ("growth_records", ["farm_name", "crop", "recorded_on", "stage", "height_cm", "health", "notes"]),
    "harvests": ("harvests", ["farm_name", "crop", "harvested_on", "quantity_kg", "quality", "price_per_kg", "revenue", "notes"]),
}


def _safe_cell(value):
    """Stop spreadsheet formula injection: text that starts with = + - @ is shown as text in Excel."""
    if isinstance(value, str) and value[:1] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + value
    return "" if value is None else value


@bp.get("/reports/export")
@farmer_required
def report_export():
    kind = request.args.get("type", "")
    if kind not in _EXPORTS:
        raise AuthError("Choose what to export.")
    table, cols = _EXPORTS[kind]
    rows = _store().list(table, current_user_id())
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(cols)
    for row in rows:
        writer.writerow([_safe_cell(row.get(c)) for c in cols])
    return Response("\ufeff" + buf.getvalue(), mimetype="text/csv",
                    headers={"Content-Disposition": f"attachment; filename=farm-{kind}-{_today().isoformat()}.csv"})
