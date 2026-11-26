"""Admin portal API (/api/admin/*). Super administrators manage the full system."""
from __future__ import annotations

import csv
import hashlib
import io
import json
import re
from datetime import date, datetime, timedelta, timezone
from functools import wraps

from flask import Blueprint, Response, current_app, g, jsonify, request
from werkzeug.security import generate_password_hash

from backend.auth import ADMIN_ROLES, EMAIL_RE, AuthError, _client_ip
from backend.config import BASE_DIR
from backend.farmer import _safe_cell
from backend.services.admin_store import SETTINGS
from backend.services.catalog_store import CATEGORIES, MODEL_CROPS
from backend.services.knowledge import EDITABLE, EDITABLE_LISTS, EDITABLE_TEXT
from backend.services.password_policy import check_password, describe_problems
from backend.services.users import DuplicateEmail

bp = Blueprint("admin", __name__, url_prefix="/api/admin")
ROLES = ("farmer", "super_admin", "expert")
FEATURE_BOUNDS = {"N": (0, 200), "P": (0, 200), "K": (0, 250), "temperature": (0, 50), "humidity": (0, 100),
                  "ph": (3, 10), "rainfall": (0, 400)}


# ---------------------------------------------------------------------- helpers
def _layer():
    return current_app.extensions["layer"]


def _db():
    return _layer().db


def _cfg():
    return current_app.extensions["auth"]["config"]


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _is_admin(user) -> bool:
    return bool(user) and (user.get("role") or "farmer") in ADMIN_ROLES


def admin_required(fn):
    @wraps(fn)
    def wrapper(*a, **kw):
        if g.get("user") is None:
            raise AuthError("Sign in to continue.", 401)
        if not _is_admin(g.user):
            raise AuthError("Administrator access is required.", 403)
        return fn(*a, **kw)
    return wrapper


def super_required(fn):
    @wraps(fn)
    def wrapper(*a, **kw):
        if g.get("user") is None:
            raise AuthError("Sign in to continue.", 401)
        if g.user.get("role") != "super_admin":
            raise AuthError("Only a super administrator can do this.", 403)
        return fn(*a, **kw)
    return wrapper


def audit(action: str, target_type: str | None = None, target_id=None, detail=None) -> None:
    _layer().audit.log(g.user, action, target_type, target_id, detail, _client_ip())


def _json() -> dict:
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise AuthError("Send the form values as JSON.")
    return data


def _page(default_per: int = 25) -> tuple[int, int, int]:
    try:
        page = max(1, int(request.args.get("page", 1)))
        per = min(100, max(1, int(request.args.get("per", default_per))))
    except ValueError:
        raise AuthError("Choose a valid page.")
    return page, per, (page - 1) * per


def _like(q: str) -> str:
    return "%" + q.strip().lower().replace("%", "").replace("_", "") + "%"


def _b(v) -> bool:
    return bool(v)


def _paged(rows, total, page, per):
    return jsonify(ok=True, items=rows, total=total, page=page, per=per, pages=max(1, -(-total // per)))


def validate(spec: dict, data: dict, multiline=()) -> dict:
    """spec: field -> (type, limit/options, required). Raises AuthError(400) with a message per field."""
    out, errors = {}, {}
    for name, (kind, limit, required) in spec.items():
        raw = data.get(name)
        blank = raw is None or (isinstance(raw, str) and not raw.strip())
        if blank:
            if required:
                errors[name] = "This field is required."
            else:
                out[name] = None if kind != "bool" else False
            continue
        try:
            if kind == "str":
                text = str(raw).strip() if name in multiline else " ".join(str(raw).split())
                if len(text) > limit:
                    raise ValueError(f"Keep this under {limit} characters.")
                out[name] = text
            elif kind == "int":
                value = int(raw)
                if not limit[0] <= value <= limit[1]:
                    raise ValueError(f"Enter a number from {limit[0]} to {limit[1]}.")
                out[name] = value
            elif kind == "bool":
                out[name] = raw if isinstance(raw, bool) else str(raw).lower() in ("1", "true", "yes", "on")
            elif kind == "date":
                out[name] = date.fromisoformat(str(raw)).isoformat()
            elif kind == "choice":
                if str(raw) not in limit:
                    raise ValueError("Choose one of the listed options.")
                out[name] = str(raw)
        except (TypeError, ValueError) as exc:
            msg = str(exc)
            errors[name] = msg if msg and "invalid literal" not in msg and "Invalid isoformat" not in msg else "Enter a valid value."
    if errors:
        raise AuthError("Fix the highlighted fields.", 400, errors)
    return out


def _csv(rows: list[dict], cols: list[str], filename: str) -> Response:
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(cols)
    for r in rows:
        w.writerow([_safe_cell(r.get(c)) for c in cols])
    return Response("\ufeff" + buf.getvalue(), mimetype="text/csv",
                    headers={"Content-Disposition": f"attachment; filename={filename}-{date.today().isoformat()}.csv"})


# ---------------------------------------------------------------------- session + dashboard
@bp.get("/me")
@admin_required
def me():
    return jsonify(ok=True, user={"id": g.user["id"], "name": g.user["name"], "email": g.user["email"], "role": g.user["role"]},
                   super=g.user["role"] == "super_admin")


@bp.get("/dashboard")
@admin_required
def dashboard():
    db, now = _db(), datetime.now(timezone.utc)
    iso = lambda days: (now - timedelta(days=days)).isoformat(timespec="seconds")  # noqa: E731
    one = lambda sql, p=(): db.query(sql, p)[0]["n"]  # noqa: E731
    d7, d30, year = iso(7), iso(30), f"{now.year}-01-01"
    stats = {
        "farmers": one("SELECT COUNT(*) AS n FROM users WHERE role = 'farmer'"),
        "active_farmers": one("SELECT COUNT(*) AS n FROM users WHERE role = 'farmer' AND is_active = ?", (True,)),
        "new_farmers_7d": one("SELECT COUNT(*) AS n FROM users WHERE role = 'farmer' AND created_at >= ?", (d7,)),
        "farms": one("SELECT COUNT(*) AS n FROM farms"),
        "area_ha": db.query("SELECT COALESCE(SUM(size_ha), 0) AS n FROM farms")[0]["n"],
        "crops_growing": one("SELECT COUNT(*) AS n FROM plantings WHERE status = 'growing'"),
        "checks_total": one("SELECT COUNT(*) AS n FROM analyses WHERE kind = 'disease'"),
        "checks_30d": one("SELECT COUNT(*) AS n FROM analyses WHERE kind = 'disease' AND created_at >= ?", (d30,)),
        "unrecognised_30d": one("SELECT COUNT(*) AS n FROM analyses WHERE kind = 'disease' AND status = 'unrecognised' AND created_at >= ?", (d30,)),
        "harvest_kg_year": db.query("SELECT COALESCE(SUM(quantity_kg), 0) AS n FROM harvests WHERE harvested_on >= ?", (year,))[0]["n"],
        "open_tasks": one("SELECT COUNT(*) AS n FROM activities WHERE done_at IS NULL"),
    }
    # series are bucketed here, so the same code runs on SQLite and Postgres
    days = [(now - timedelta(days=i)).date().isoformat() for i in range(29, -1, -1)]
    per_day = dict.fromkeys(days, 0)
    for r in db.query("SELECT created_at FROM analyses WHERE kind = 'disease' AND created_at >= ?", (d30,)):
        key = str(r["created_at"])[:10]
        if key in per_day:
            per_day[key] += 1
    weeks = [0] * 8
    for r in db.query("SELECT created_at FROM users WHERE role = 'farmer' AND created_at >= ?", (iso(56),)):
        try:
            age = (now.date() - date.fromisoformat(str(r["created_at"])[:10])).days
        except ValueError:
            continue
        if 0 <= age < 56:
            weeks[7 - age // 7] += 1
    return jsonify(
        ok=True, stats=stats,
        checks_per_day=[{"date": k, "count": v} for k, v in per_day.items()],
        signups_per_week=weeks,
        top_diseases=db.query("SELECT title, COUNT(*) AS n FROM analyses WHERE kind = 'disease' AND status <> 'unrecognised' AND created_at >= ? "
                              "GROUP BY title ORDER BY n DESC LIMIT 8", (d30,)),
        top_crops=db.query("SELECT LOWER(crop) AS crop, COUNT(*) AS n FROM plantings GROUP BY LOWER(crop) ORDER BY n DESC LIMIT 8"),
        recent_audit=_layer().audit.list(limit=6)[0])


# ---------------------------------------------------------------------- farmers
@bp.get("/farmers")
@admin_required
def farmers():
    page, per, offset = _page()
    q, status = request.args.get("q", "").strip(), request.args.get("status", "")
    where, params = "WHERE u.role = 'farmer'", []
    if q:
        where += " AND (LOWER(u.name) LIKE ? OR LOWER(u.email) LIKE ? OR COALESCE(p.phone, '') LIKE ?)"
        params += [_like(q), _like(q), "%" + q.strip() + "%"]
    if status in ("active", "disabled"):
        where += " AND u.is_active = ?"
        params.append(status == "active")
    base = f"FROM users u LEFT JOIN farmer_profiles p ON p.user_id = u.id {where}"
    total = _db().query(f"SELECT COUNT(*) AS n {base}", tuple(params))[0]["n"]
    rows = _db().query(
        f"SELECT u.id, u.name, u.email, u.created_at, u.last_login_at, u.is_active, p.phone, p.district, "
        f"(SELECT COUNT(*) FROM farms f WHERE f.user_id = u.id) AS farms, "
        f"(SELECT COUNT(*) FROM analyses a WHERE a.user_id = u.id AND a.kind = 'disease') AS checks "
        f"{base} ORDER BY u.id DESC LIMIT ? OFFSET ?", (*params, per, offset))
    for r in rows:
        r["is_active"] = _b(r["is_active"])
    return _paged(rows, total, page, per)


def _farmer_or_404(uid: int) -> dict:
    rows = _db().query("SELECT id, name, email, role, is_active, created_at, last_login_at FROM users WHERE id = ?", (uid,))
    if not rows:
        raise AuthError("That account was not found.", 404)
    rows[0]["is_active"] = _b(rows[0]["is_active"])
    return rows[0]


@bp.get("/farmers/<int:uid>")
@admin_required
def farmer_detail(uid: int):
    user = _farmer_or_404(uid)
    db = _db()
    profile = _layer().farmer.get_profile(uid)
    return jsonify(
        ok=True, user=user, profile=profile,
        farms=db.query("SELECT id, name, district, sector, size_ha, soil_type FROM farms WHERE user_id = ? ORDER BY id", (uid,)),
        crops=db.query("SELECT p.id, p.crop, p.status, p.planting_date, f.name AS farm_name FROM plantings p "
                       "JOIN farms f ON f.id = p.farm_id WHERE p.user_id = ? ORDER BY p.id DESC LIMIT 20", (uid,)),
        checks=db.query("SELECT id, created_at, crop, title, confidence, status FROM analyses WHERE user_id = ? AND kind = 'disease' "
                        "ORDER BY id DESC LIMIT 10", (uid,)))


@bp.post("/farmers/<int:uid>/active")
@admin_required
def farmer_active(uid: int):
    user = _farmer_or_404(uid)
    if user["role"] != "farmer":
        raise AuthError("Manage administrators on the Administrators page.", 403)
    active = bool(_json().get("active"))
    _db().execute("UPDATE users SET is_active = ? WHERE id = ?", (active, uid))
    audit("farmer.enable" if active else "farmer.disable", "user", uid, {"email": user["email"]})
    return jsonify(ok=True, active=active)


@bp.delete("/farmers/<int:uid>")
@super_required
def farmer_delete(uid: int):
    user = _farmer_or_404(uid)
    if user["role"] != "farmer":
        raise AuthError("Only farmer accounts can be deleted here.", 403)
    db = _db()
    db.execute("DELETE FROM analyses WHERE user_id = ?", (uid,))  # SQLite has no foreign key on history
    db.execute("DELETE FROM users WHERE id = ?", (uid,))  # farms, crops, tasks, notes, harvests follow by cascade
    audit("farmer.delete", "user", uid, {"email": user["email"], "name": user["name"]})
    return jsonify(ok=True)


# ---------------------------------------------------------------------- farms
@bp.get("/farms")
@admin_required
def farms():
    page, per, offset = _page()
    q = request.args.get("q", "").strip()
    where, params = "WHERE 1 = 1", []
    if q:
        where += " AND (LOWER(f.name) LIKE ? OR LOWER(COALESCE(f.district, '')) LIKE ? OR LOWER(u.name) LIKE ? OR LOWER(u.email) LIKE ?)"
        params += [_like(q)] * 4
    base = f"FROM farms f JOIN users u ON u.id = f.user_id {where}"
    total = _db().query(f"SELECT COUNT(*) AS n {base}", tuple(params))[0]["n"]
    rows = _db().query(
        f"SELECT f.id, f.name, f.district, f.sector, f.size_ha, f.soil_type, f.water_source, f.created_at, u.id AS owner_id, "
        f"u.name AS owner_name, u.email AS owner_email, (SELECT COUNT(*) FROM plantings p WHERE p.farm_id = f.id) AS crops "
        f"{base} ORDER BY f.id DESC LIMIT ? OFFSET ?", (*params, per, offset))
    return _paged(rows, total, page, per)


@bp.get("/farms/<int:fid>")
@admin_required
def farm_detail(fid: int):
    rows = _db().query("SELECT f.*, u.name AS owner_name, u.email AS owner_email FROM farms f JOIN users u ON u.id = f.user_id WHERE f.id = ?", (fid,))
    if not rows:
        raise AuthError("That farm was not found.", 404)
    crops = _db().query("SELECT id, crop, variety, area_ha, planting_date, expected_harvest_date, status FROM plantings WHERE farm_id = ? ORDER BY id DESC", (fid,))
    return jsonify(ok=True, farm=rows[0], crops=crops)


@bp.delete("/farms/<int:fid>")
@super_required
def farm_delete(fid: int):
    rows = _db().query("SELECT name, user_id FROM farms WHERE id = ?", (fid,))
    if not rows:
        raise AuthError("That farm was not found.", 404)
    _db().execute("UPDATE analyses SET planting_id = NULL WHERE planting_id IN (SELECT id FROM plantings WHERE farm_id = ?)", (fid,))
    _db().execute("DELETE FROM farms WHERE id = ?", (fid,))
    audit("farm.delete", "farm", fid, rows[0])
    return jsonify(ok=True)


# ---------------------------------------------------------------------- crop catalog
CROP_SPEC = {"name_en": ("str", 60, True), "name_rw": ("str", 60, False), "category": ("choice", CATEGORIES, False),
             "days_to_maturity": ("int", (1, 1500), False), "notes_en": ("str", 500, False), "notes_rw": ("str", 500, False),
             "active": ("bool", None, False)}


def _clean_requirements(raw, key: str):
    """Ideal ranges can only be edited for crops the AI model knows (they feed the crop advisor)."""
    if raw in (None, "", {}):
        return None
    if key not in current_app.extensions["agri"]["crops"]._req_file:
        raise AuthError("Fix the highlighted fields.", 400, {"requirements": "Ideal ranges can only be set for crops the AI model was trained on."})
    if not isinstance(raw, dict):
        raise AuthError("Fix the highlighted fields.", 400, {"requirements": "Send the ranges as an object."})
    out = {}
    for feature, rng in raw.items():
        if feature not in FEATURE_BOUNDS or not isinstance(rng, dict):
            raise AuthError("Fix the highlighted fields.", 400, {"requirements": f"Unknown measure: {feature}."})
        try:
            low, high = float(rng.get("low")), float(rng.get("high"))
        except (TypeError, ValueError):
            raise AuthError("Fix the highlighted fields.", 400, {"requirements": f"{feature}: enter numbers for low and high."})
        lo, hi = FEATURE_BOUNDS[feature]
        if not (lo <= low < high <= hi):
            raise AuthError("Fix the highlighted fields.", 400, {"requirements": f"{feature}: low must be below high, between {lo} and {hi}."})
        out[feature] = {"low": low, "high": high}
    return json.dumps(out) if out else None


def _crop_row(row: dict) -> dict:
    row["active"] = _b(row["active"])
    row["is_model_crop"] = row["key"] in current_app.extensions["agri"]["crops"]._req_file
    row["requirements"] = json.loads(row["requirements"]) if row.get("requirements") else None
    if row["is_model_crop"]:
        row["defaults"] = {f: {"low": v["low"], "high": v["high"]}
                           for f, v in current_app.extensions["agri"]["crops"]._req_file[row["key"]].items()}
    return row


@bp.get("/catalog/crops")
@admin_required
def catalog_crops():
    rows = _db().query("SELECT * FROM crop_catalog ORDER BY name_en")
    return jsonify(ok=True, items=[_crop_row(r) for r in rows], categories=CATEGORIES)


@bp.post("/catalog/crops")
@admin_required
def catalog_crop_add():
    data = _json()
    out = validate(CROP_SPEC, data)
    key = out["name_en"].strip().lower()
    if _db().query("SELECT 1 AS ok FROM crop_catalog WHERE key = ?", (key,)):
        raise AuthError("Fix the highlighted fields.", 400, {"name_en": "A crop with this name already exists."})
    now = _now()
    cid = _db().insert(
        "INSERT INTO crop_catalog (key, name_en, name_rw, category, days_to_maturity, notes_en, notes_rw, active, created_at, updated_at) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (key, out["name_en"], out["name_rw"], out["category"], out["days_to_maturity"], out["notes_en"], out["notes_rw"],
         out["active"] if "active" in data else True, now, now))
    audit("catalog.crop.create", "crop", cid, {"name": out["name_en"]})
    return jsonify(ok=True, id=cid), 201


@bp.put("/catalog/crops/<int:cid>")
@admin_required
def catalog_crop_edit(cid: int):
    rows = _db().query("SELECT * FROM crop_catalog WHERE id = ?", (cid,))
    if not rows:
        raise AuthError("That crop was not found.", 404)
    data = _json()
    out = validate(CROP_SPEC, {**{k: rows[0][k] for k in CROP_SPEC}, **data})
    requirements = _clean_requirements(data["requirements"], rows[0]["key"]) if "requirements" in data else rows[0]["requirements"]
    _db().execute(
        "UPDATE crop_catalog SET name_en = ?, name_rw = ?, category = ?, days_to_maturity = ?, notes_en = ?, notes_rw = ?, "
        "requirements = ?, active = ?, updated_at = ? WHERE id = ?",
        (out["name_en"], out["name_rw"], out["category"], out["days_to_maturity"], out["notes_en"], out["notes_rw"],
         requirements, out["active"], _now(), cid))
    current_app.extensions["agri"]["crops"].invalidate()
    audit("catalog.crop.update", "crop", cid, {"name": out["name_en"], "changed": sorted(data)})
    return jsonify(ok=True)


@bp.delete("/catalog/crops/<int:cid>")
@admin_required
def catalog_crop_delete(cid: int):
    rows = _db().query("SELECT key, name_en FROM crop_catalog WHERE id = ?", (cid,))
    if not rows:
        raise AuthError("That crop was not found.", 404)
    if rows[0]["key"] in MODEL_CROPS:
        raise AuthError("This crop belongs to the AI model. Switch it off instead of deleting it.", 400)
    _db().execute("DELETE FROM crop_catalog WHERE id = ?", (cid,))
    audit("catalog.crop.delete", "crop", cid, {"name": rows[0]["name_en"]})
    return jsonify(ok=True)


# ---------------------------------------------------------------------- disease catalog (advice text)
def _clean_disease(data: dict, lang: str) -> dict:
    out, errors = {}, {}
    fields = [f for f in EDITABLE if not (lang == "en" and f == "display_name")]  # English names stay stable for reports
    for name in fields:
        if name not in data:
            continue
        raw = data[name]
        if name in EDITABLE_LISTS:
            items = raw if isinstance(raw, list) else str(raw or "").splitlines()
            items = [" ".join(str(i).split()) for i in items if str(i).strip()]
            if len(items) > 10 or any(len(i) > 400 for i in items):
                errors[name] = "Use at most 10 lines of 400 characters each."
            out[name] = items
        else:
            text = " ".join(str(raw or "").split())
            if len(text) > 600:
                errors[name] = "Keep this under 600 characters."
            if name in ("summary", "display_name") and not text:
                errors[name] = "This field is required."
            out[name] = text or None
    if errors:
        raise AuthError("Fix the highlighted fields.", 400, errors)
    return out


@bp.get("/catalog/diseases")
@admin_required
def catalog_diseases():
    provider = current_app.extensions["provider"]
    custom = {r["class_key"]: r for r in _db().query("SELECT class_key, data_en, data_rw, updated_at FROM disease_catalog")}
    items = []
    for label in provider.labels:
        row = custom.get(label) or {}
        entry = {"key": label, "category": provider.base[label]["category"], "updated_at": row.get("updated_at"),
                 "custom_en": bool(row.get("data_en")), "custom_rw": bool(row.get("data_rw"))}
        for lang in ("en", "rw"):
            e = provider.entry(label, lang)
            entry[lang] = {f: (e.get("risk_conditions") or {}).get("note") if f == "risk_note" else e.get(f) for f in EDITABLE}
            entry["default_" + lang] = provider.defaults(label, lang)
        items.append(entry)
    return jsonify(ok=True, items=items, text_fields=EDITABLE_TEXT, list_fields=EDITABLE_LISTS)


@bp.put("/catalog/diseases/<key>")
@admin_required
def catalog_disease_edit(key: str):
    provider = current_app.extensions["provider"]
    if key not in provider.base:
        raise AuthError("That disease is not in the catalog.", 404)
    body = _json()
    lang = body.get("lang")
    if lang not in ("en", "rw"):
        raise AuthError("Choose English or Kinyarwanda.")
    data = _clean_disease(body.get("data") or {}, lang)
    column = "data_" + lang
    now = _now()
    _db().execute(
        f"INSERT INTO disease_catalog (class_key, {column}, updated_at, updated_by) VALUES (?, ?, ?, ?) "
        f"ON CONFLICT (class_key) DO UPDATE SET {column} = excluded.{column}, updated_at = excluded.updated_at, updated_by = excluded.updated_by",
        (key, json.dumps(data, ensure_ascii=False), now, g.user["id"]))
    provider.invalidate()
    audit("catalog.disease.update", "disease", key, {"lang": lang, "fields": sorted(data)})
    return jsonify(ok=True)


@bp.delete("/catalog/diseases/<key>")
@admin_required
def catalog_disease_reset(key: str):
    provider = current_app.extensions["provider"]
    lang = request.args.get("lang")
    if key not in provider.base or lang not in ("en", "rw"):
        raise AuthError("That disease is not in the catalog.", 404)
    _db().execute(f"UPDATE disease_catalog SET data_{lang} = NULL, updated_at = ?, updated_by = ? WHERE class_key = ?", (_now(), g.user["id"], key))
    _db().execute("DELETE FROM disease_catalog WHERE class_key = ? AND data_en IS NULL AND data_rw IS NULL", (key,))
    provider.invalidate()
    audit("catalog.disease.reset", "disease", key, {"lang": lang})
    return jsonify(ok=True)


# ---------------------------------------------------------------------- knowledge articles and recommendations
ARTICLE_SPEC = {"title_en": ("str", 120, True), "title_rw": ("str", 120, False), "body_en": ("str", 5000, True),
                "body_rw": ("str", 5000, False), "category": ("str", 40, False), "published": ("bool", None, False)}


@bp.get("/knowledge")
@admin_required
def knowledge_list():
    rows = _layer().catalog.articles("en", published_only=False)
    return jsonify(ok=True, items=[{k: r[k] for k in ("id", "title_en", "title_rw", "body_en", "body_rw", "category", "published", "updated_at")} for r in rows])


@bp.post("/knowledge")
@admin_required
def knowledge_add():
    out = validate(ARTICLE_SPEC, _json(), multiline=("body_en", "body_rw"))
    now = _now()
    aid = _db().insert("INSERT INTO knowledge_articles (title_en, title_rw, body_en, body_rw, category, published, created_at, updated_at, created_by) "
                       "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                       (out["title_en"], out["title_rw"], out["body_en"], out["body_rw"], out["category"], out["published"], now, now, g.user["id"]))
    audit("knowledge.create", "article", aid, {"title": out["title_en"], "published": out["published"]})
    return jsonify(ok=True, id=aid), 201


@bp.put("/knowledge/<int:aid>")
@admin_required
def knowledge_edit(aid: int):
    rows = _db().query("SELECT * FROM knowledge_articles WHERE id = ?", (aid,))
    if not rows:
        raise AuthError("That article was not found.", 404)
    out = validate(ARTICLE_SPEC, {**{k: rows[0][k] for k in ARTICLE_SPEC}, **_json()}, multiline=("body_en", "body_rw"))
    _db().execute("UPDATE knowledge_articles SET title_en = ?, title_rw = ?, body_en = ?, body_rw = ?, category = ?, published = ?, updated_at = ? WHERE id = ?",
                  (out["title_en"], out["title_rw"], out["body_en"], out["body_rw"], out["category"], out["published"], _now(), aid))
    audit("knowledge.update", "article", aid, {"title": out["title_en"], "published": out["published"]})
    return jsonify(ok=True)


@bp.delete("/knowledge/<int:aid>")
@admin_required
def knowledge_delete(aid: int):
    rows = _db().query("SELECT title_en FROM knowledge_articles WHERE id = ?", (aid,))
    if not rows:
        raise AuthError("That article was not found.", 404)
    _db().execute("DELETE FROM knowledge_articles WHERE id = ?", (aid,))
    audit("knowledge.delete", "article", aid, {"title": rows[0]["title_en"]})
    return jsonify(ok=True)


REC_SPEC = {"text_en": ("str", 300, True), "text_rw": ("str", 300, False), "crop_key": ("str", 60, False), "district": ("str", 80, False),
            "starts_on": ("date", None, False), "ends_on": ("date", None, False), "active": ("bool", None, False)}


def _clean_rec(data: dict) -> dict:
    out = validate(REC_SPEC, data)
    if out["crop_key"] and not _db().query("SELECT 1 AS ok FROM crop_catalog WHERE key = ?", (out["crop_key"].strip().lower(),)):
        raise AuthError("Fix the highlighted fields.", 400, {"crop_key": "Choose a crop from the catalog."})
    out["crop_key"] = out["crop_key"].strip().lower() if out["crop_key"] else None
    if out["starts_on"] and out["ends_on"] and out["ends_on"] < out["starts_on"]:
        raise AuthError("Fix the highlighted fields.", 400, {"ends_on": "The end date cannot be before the start date."})
    return out


@bp.get("/recommendations")
@admin_required
def recommendations_list():
    rows = _db().query("SELECT * FROM recommendations ORDER BY id DESC")
    for r in rows:
        r["active"] = _b(r["active"])
    return jsonify(ok=True, items=rows)


@bp.post("/recommendations")
@admin_required
def recommendation_add():
    data = _json()
    out = _clean_rec(data)
    now = _now()
    rid = _db().insert("INSERT INTO recommendations (text_en, text_rw, crop_key, district, starts_on, ends_on, active, created_at, updated_at, created_by) "
                       "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                       (out["text_en"], out["text_rw"], out["crop_key"], out["district"], out["starts_on"], out["ends_on"],
                        out["active"] if "active" in data else True, now, now, g.user["id"]))
    audit("recommendation.create", "recommendation", rid, {"text": out["text_en"][:80]})
    return jsonify(ok=True, id=rid), 201


@bp.put("/recommendations/<int:rid>")
@admin_required
def recommendation_edit(rid: int):
    rows = _db().query("SELECT * FROM recommendations WHERE id = ?", (rid,))
    if not rows:
        raise AuthError("That recommendation was not found.", 404)
    out = _clean_rec({**{k: rows[0][k] for k in REC_SPEC}, **_json()})
    _db().execute("UPDATE recommendations SET text_en = ?, text_rw = ?, crop_key = ?, district = ?, starts_on = ?, ends_on = ?, active = ?, updated_at = ? WHERE id = ?",
                  (out["text_en"], out["text_rw"], out["crop_key"], out["district"], out["starts_on"], out["ends_on"], out["active"], _now(), rid))
    audit("recommendation.update", "recommendation", rid, {"text": out["text_en"][:80]})
    return jsonify(ok=True)


@bp.delete("/recommendations/<int:rid>")
@admin_required
def recommendation_delete(rid: int):
    if not _db().execute("DELETE FROM recommendations WHERE id = ?", (rid,)):
        raise AuthError("That recommendation was not found.", 404)
    audit("recommendation.delete", "recommendation", rid)
    return jsonify(ok=True)


# ---------------------------------------------------------------------- AI models (registry and monitoring, read-mostly)
_hash_cache: dict = {}


def _sha256(path) -> str:
    stat = path.stat()
    key = (str(path), stat.st_mtime_ns, stat.st_size)
    if key not in _hash_cache:
        h = hashlib.sha256()
        with open(path, "rb") as f:
            for chunk in iter(lambda: f.read(1 << 20), b""):
                h.update(chunk)
        _hash_cache[key] = h.hexdigest()
    return _hash_cache[key]


def _model_files():
    return sorted(p for p in _cfg().MODELS_DIR.iterdir() if p.is_file()) if _cfg().MODELS_DIR.exists() else []


@bp.get("/models")
@admin_required
def models():
    notes = {r["file_name"]: r for r in _db().query("SELECT file_name, version, notes, updated_at FROM ai_models")}
    items = []
    for p in _model_files():
        stat = p.stat()
        kind = "disease" if p.name.startswith("disease") else "crop" if p.name.startswith(("crop", "features")) else "other"
        n = notes.get(p.name, {})
        items.append({"file_name": p.name, "kind": kind, "size_kb": round(stat.st_size / 1024, 1),
                      "modified": datetime.fromtimestamp(stat.st_mtime, timezone.utc).isoformat(timespec="seconds"),
                      "sha256": _sha256(p), "version": n.get("version"), "notes": n.get("notes"), "updated_at": n.get("updated_at")})
    metrics = None
    mp = BASE_DIR / "reports" / "crop_metrics.json"
    if mp.exists():
        metrics = json.loads(mp.read_text(encoding="utf-8"))
    db, d30 = _db(), (datetime.now(timezone.utc) - timedelta(days=30)).isoformat(timespec="seconds")
    usage = {
        "disease_checks_30d": db.query("SELECT COUNT(*) AS n FROM analyses WHERE kind = 'disease' AND created_at >= ?", (d30,))[0]["n"],
        "by_status_30d": db.query("SELECT status, COUNT(*) AS n FROM analyses WHERE kind = 'disease' AND created_at >= ? GROUP BY status", (d30,)),
        "avg_confidence_30d": db.query("SELECT AVG(confidence) AS n FROM analyses WHERE kind = 'disease' AND created_at >= ?", (d30,))[0]["n"],
        "crop_advice_30d": db.query("SELECT COUNT(*) AS n FROM analyses WHERE kind = 'crop' AND created_at >= ?", (d30,))[0]["n"],
    }
    classes = current_app.extensions["provider"].labels
    return jsonify(ok=True, items=items, crop_metrics=metrics, usage=usage, disease_classes=classes,
                   thresholds={"confident": _cfg().CONFIDENT_THRESHOLD, "uncertain": _cfg().UNCERTAIN_THRESHOLD})


@bp.put("/models/<file_name>")
@admin_required
def model_notes(file_name: str):
    if file_name not in {p.name for p in _model_files()}:
        raise AuthError("That model file was not found.", 404)
    out = validate({"version": ("str", 40, False), "notes": ("str", 1000, False)}, _json(), multiline=("notes",))
    kind = "disease" if file_name.startswith("disease") else "crop" if file_name.startswith(("crop", "features")) else "other"
    _db().execute("INSERT INTO ai_models (file_name, kind, version, notes, updated_at, updated_by) VALUES (?, ?, ?, ?, ?, ?) "
                  "ON CONFLICT (file_name) DO UPDATE SET version = excluded.version, notes = excluded.notes, "
                  "updated_at = excluded.updated_at, updated_by = excluded.updated_by",
                  (file_name, kind, out["version"], out["notes"], _now(), g.user["id"]))
    audit("model.notes", "model", file_name, out)
    return jsonify(ok=True)


# ---------------------------------------------------------------------- analytics and reports
def _days() -> int:
    try:
        return min(365, max(1, int(request.args.get("days", 30))))
    except ValueError:
        raise AuthError("Choose a valid number of days.")


@bp.get("/analytics")
@admin_required
def analytics():
    days, db = _days(), _db()
    since = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat(timespec="seconds")
    base = "FROM analyses a LEFT JOIN farmer_profiles p ON p.user_id = a.user_id WHERE a.kind = 'disease' AND a.created_at >= ?"
    total = db.query(f"SELECT COUNT(*) AS n {base}", (since,))[0]["n"]
    return jsonify(
        ok=True, days=days, total=total,
        by_disease=db.query(f"SELECT a.title AS name, COUNT(*) AS n, AVG(a.confidence) AS avg_confidence {base} AND a.status <> 'unrecognised' GROUP BY a.title ORDER BY n DESC", (since,)),
        by_status=db.query(f"SELECT a.status AS name, COUNT(*) AS n {base} GROUP BY a.status ORDER BY n DESC", (since,)),
        by_crop=db.query(f"SELECT COALESCE(LOWER(a.crop), 'not given') AS name, COUNT(*) AS n {base} GROUP BY COALESCE(LOWER(a.crop), 'not given') ORDER BY n DESC LIMIT 12", (since,)),
        by_district=db.query(f"SELECT COALESCE(p.district, 'Not given') AS name, COUNT(*) AS n {base} GROUP BY COALESCE(p.district, 'Not given') ORDER BY n DESC LIMIT 12", (since,)),
        confidence=db.query(
            f"SELECT CASE WHEN a.confidence < 0.5 THEN '0-50%' WHEN a.confidence < 0.7 THEN '50-70%' WHEN a.confidence < 0.85 THEN '70-85%' ELSE '85-100%' END AS name, "
            f"COUNT(*) AS n {base} GROUP BY 1", (since,)),
        linked=db.query(f"SELECT SUM(CASE WHEN a.planting_id IS NULL THEN 0 ELSE 1 END) AS linked {base}", (since,))[0]["linked"] or 0)


@bp.get("/analytics/export")
@admin_required
def analytics_export():
    days = _days()
    since = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat(timespec="seconds")
    rows = _db().query("SELECT a.created_at, a.title AS disease, a.status, a.confidence, a.crop, COALESCE(p.district, '') AS district "
                       "FROM analyses a LEFT JOIN farmer_profiles p ON p.user_id = a.user_id "
                       "WHERE a.kind = 'disease' AND a.created_at >= ? ORDER BY a.id DESC LIMIT 5000", (since,))
    for r in rows:
        r["created_at"] = str(r["created_at"])[:19]
    audit("export.analytics", detail={"days": days, "rows": len(rows)})
    return _csv(rows, ["created_at", "disease", "status", "confidence", "crop", "district"], "disease-checks")  # no names or emails


@bp.get("/reports/summary")
@admin_required
def report_summary():
    try:
        year = int(request.args.get("year") or date.today().year)
    except ValueError:
        raise AuthError("Choose a valid year.")
    if not 2000 <= year <= 2100:
        raise AuthError("Choose a valid year.")
    db, start, end = _db(), f"{year}-01-01", f"{year + 1}-01-01"
    return jsonify(
        ok=True, year=year,
        districts=db.query("SELECT COALESCE(f.district, 'Not given') AS district, COUNT(DISTINCT f.user_id) AS farmers, COUNT(*) AS farms, "
                           "COALESCE(SUM(f.size_ha), 0) AS area_ha FROM farms f GROUP BY COALESCE(f.district, 'Not given') ORDER BY farms DESC LIMIT 30"),
        crops=db.query("SELECT LOWER(p.crop) AS crop, COUNT(*) AS plantings, COALESCE(SUM(p.area_ha), 0) AS area_ha FROM plantings p "
                       "WHERE p.planting_date >= ? AND p.planting_date < ? GROUP BY LOWER(p.crop) ORDER BY plantings DESC LIMIT 30", (start, end)),
        harvests=db.query("SELECT LOWER(p.crop) AS crop, SUM(h.quantity_kg) AS quantity_kg, SUM(h.quantity_kg * COALESCE(h.price_per_kg, 0)) AS revenue "
                          "FROM harvests h JOIN plantings p ON p.id = h.planting_id WHERE h.harvested_on >= ? AND h.harvested_on < ? "
                          "GROUP BY LOWER(p.crop) ORDER BY quantity_kg DESC LIMIT 30", (start, end)),
        new_farmers=db.query("SELECT COUNT(*) AS n FROM users WHERE role = 'farmer' AND created_at >= ? AND created_at < ?", (start, end))[0]["n"])


_EXPORTS = {
    "farmers": ("SELECT u.id, u.name, u.email, p.phone, p.district, u.is_active, u.created_at, u.last_login_at FROM users u "
                "LEFT JOIN farmer_profiles p ON p.user_id = u.id WHERE u.role = 'farmer' ORDER BY u.id",
                ["id", "name", "email", "phone", "district", "is_active", "created_at", "last_login_at"]),
    "farms": ("SELECT f.id, f.name, f.district, f.sector, f.size_ha, f.soil_type, f.water_source, u.email AS owner_email FROM farms f "
              "JOIN users u ON u.id = f.user_id ORDER BY f.id", ["id", "name", "district", "sector", "size_ha", "soil_type", "water_source", "owner_email"]),
    "crops": ("SELECT p.id, p.crop, p.variety, p.area_ha, p.planting_date, p.expected_harvest_date, p.status, f.name AS farm FROM plantings p "
              "JOIN farms f ON f.id = p.farm_id ORDER BY p.id", ["id", "crop", "variety", "area_ha", "planting_date", "expected_harvest_date", "status", "farm"]),
    "harvests": ("SELECT h.id, p.crop, h.harvested_on, h.quantity_kg, h.quality, h.price_per_kg FROM harvests h "
                 "JOIN plantings p ON p.id = h.planting_id ORDER BY h.id", ["id", "crop", "harvested_on", "quantity_kg", "quality", "price_per_kg"]),
}


@bp.get("/reports/export")
@admin_required
def report_export():
    kind = request.args.get("type", "")
    if kind not in _EXPORTS:
        raise AuthError("Choose what to export.")
    sql, cols = _EXPORTS[kind]
    rows = _db().query(sql)
    for r in rows:
        for k in ("created_at", "last_login_at"):
            if r.get(k):
                r[k] = str(r[k])[:19]
        if "is_active" in r:
            r["is_active"] = "yes" if r["is_active"] else "no"
    audit("export.report", detail={"type": kind, "rows": len(rows)})  # farmers export contains personal data, so it is logged
    return _csv(rows, cols, f"system-{kind}")


# ---------------------------------------------------------------------- administrators
@bp.get("/admins")
@admin_required
def admins():
    rows = _db().query("SELECT id, name, email, role, is_active, created_at, last_login_at FROM users WHERE role = 'super_admin' ORDER BY id")
    for r in rows:
        r["is_active"] = _b(r["is_active"])
    return jsonify(ok=True, items=rows)


@bp.get("/experts")
@admin_required
def experts():
    rows = _db().query("SELECT id, name, email, role, is_active, created_at, last_login_at FROM users WHERE role = 'expert' ORDER BY id")
    for r in rows:
        r["is_active"] = _b(r["is_active"])
    return jsonify(ok=True, items=rows)


def _other_active_supers(uid: int) -> int:
    return _db().query("SELECT COUNT(*) AS n FROM users WHERE role = 'super_admin' AND is_active = ? AND id <> ?", (True, uid))[0]["n"]


def _create_staff_account(data: dict, role: str, action: str, additional_errors=None) -> dict:
    errors = {}
    name = " ".join(str(data.get("name") or "").split())
    email = str(data.get("email") or "").strip().lower()
    password = str(data.get("password") or "")
    if not 2 <= len(name) <= 80:
        errors["name"] = "Enter the full name (2 to 80 characters)."
    if len(email) > 254 or not EMAIL_RE.match(email):
        errors["email"] = "Enter a valid email address."
    result = check_password(password, _cfg().PASSWORD_MIN_LENGTH, email=email, name=name)
    if not result["valid"]:
        errors["password"] = describe_problems(result)
    errors.update(additional_errors or {})
    if errors:
        raise AuthError("Fix the highlighted fields.", 400, errors)
    try:
        user = _layer().users.create(email, name, generate_password_hash(password))
    except DuplicateEmail:
        raise AuthError("Fix the highlighted fields.", 409, {"email": "An account with this email already exists."})
    _db().execute("UPDATE users SET role = ? WHERE id = ?", (role, user["id"]))
    audit(action, "user", user["id"], {"email": email, "role": role})
    return user


@bp.post("/admins")
@super_required
def admin_create():
    data = _json()
    role = data.get("role", "super_admin")
    role_error = {} if role == "super_admin" else {"role": "Only Super administrators can be created."}
    user = _create_staff_account(data, "super_admin", "admin.create", role_error)
    return jsonify(ok=True, id=user["id"]), 201


@bp.post("/experts")
@super_required
def expert_create():
    user = _create_staff_account(_json(), "expert", "expert.create")
    return jsonify(ok=True, id=user["id"]), 201


@bp.put("/users/<int:uid>/role")
@super_required
def user_role(uid: int):
    role = _json().get("role")
    if role not in ROLES:
        raise AuthError("Choose Farmer, Super administrator or Expert.")
    user = _farmer_or_404(uid)
    if uid == g.user["id"]:
        raise AuthError("You cannot change your own role. Ask another super administrator.", 403)
    if user["role"] == "super_admin" and role != "super_admin" and _other_active_supers(uid) == 0:
        raise AuthError("There must always be at least one active super administrator.", 400)
    _db().execute("UPDATE users SET role = ? WHERE id = ?", (role, uid))
    audit("user.role", "user", uid, {"email": user["email"], "from": user["role"], "to": role})
    return jsonify(ok=True)


@bp.post("/experts/<int:uid>/active")
@super_required
def expert_active(uid: int):
    user = _farmer_or_404(uid)
    if user["role"] != "expert":
        raise AuthError("That account is not an expert.", 404)
    active = bool(_json().get("active"))
    _db().execute("UPDATE users SET is_active = ? WHERE id = ?", (active, uid))
    audit("expert.enable" if active else "expert.disable", "user", uid, {"email": user["email"]})
    return jsonify(ok=True, active=active)


@bp.post("/admins/<int:uid>/active")
@super_required
def admin_active(uid: int):
    user = _farmer_or_404(uid)
    if user["role"] != "super_admin":
        raise AuthError("That account is not a super administrator.", 404)
    active = bool(_json().get("active"))
    if not active and uid == g.user["id"]:
        raise AuthError("You cannot disable your own account.", 403)
    if not active and user["role"] == "super_admin" and _other_active_supers(uid) == 0:
        raise AuthError("There must always be at least one active super administrator.", 400)
    _db().execute("UPDATE users SET is_active = ? WHERE id = ?", (active, uid))
    audit("admin.enable" if active else "admin.disable", "user", uid, {"email": user["email"]})
    return jsonify(ok=True)


# ---------------------------------------------------------------------- audit log
@bp.get("/audit")
@admin_required
def audit_list():
    page, per, offset = _page(40)
    rows, total = _layer().audit.list(request.args.get("q", "").strip(), request.args.get("action", "").strip(), per, offset)
    for r in rows:
        r["created_at"] = str(r["created_at"])[:19]
    return jsonify(ok=True, items=rows, total=total, page=page, per=per, pages=max(1, -(-total // per)), actions=_layer().audit.actions())


# ---------------------------------------------------------------------- settings and reminders
@bp.get("/settings")
@admin_required
def settings_get():
    return jsonify(ok=True, values=_layer().settings.all(), definitions=SETTINGS)


@bp.put("/settings")
@super_required
def settings_save():
    data = _json()
    before = _layer().settings.all()
    errors = _layer().settings.save(data, g.user["id"])
    if errors:
        raise AuthError("Fix the highlighted fields.", 400, errors)
    after = _layer().settings.all()
    changed = {k: [before[k], after[k]] for k in after if before[k] != after[k]}
    audit("settings.update", "settings", None, changed)
    return jsonify(ok=True, values=after)


@bp.get("/reminders/status")
@admin_required
def reminders_status():
    cfg, sms = _cfg(), current_app.extensions["reminders"].sms
    last = _db().query("SELECT value FROM system_settings WHERE key = 'reminders_last_run'")
    return jsonify(ok=True, email_configured=bool(cfg.SMTP_HOST), sms_provider=cfg.SMS_PROVIDER or "off", sms_ready=sms.enabled,
                   scheduler=cfg.REMINDER_SCHEDULER, hour=cfg.REMINDER_HOUR, timezone=cfg.TIMEZONE,
                   last_run=last[0]["value"] if last and last[0]["value"] != "1970-01-01" else None)


@bp.post("/reminders/run")
@super_required
def reminders_run():
    stats = current_app.extensions["reminders"].run()
    audit("reminders.run", detail=stats)
    return jsonify(ok=True, stats=stats)
