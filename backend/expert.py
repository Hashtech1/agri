"""Expert Portal API (/api/expert/*)."""
from __future__ import annotations

import json
import re
from datetime import date, datetime, timezone

from flask import Blueprint, current_app, g, jsonify, request

from backend.auth import AuthError, role_required

bp = Blueprint("expert", __name__, url_prefix="/api/expert")

DIAGNOSIS_LISTS = ("affected_parts", "symptoms", "diagnostic_signs", "disease_patterns", "similar_diseases")
TREATMENT_TYPES = ("cultural", "biological", "chemical", "other")
PREVENTION_CATEGORIES = (
    "field_sanitation", "healthy_planting_material", "crop_rotation", "monitoring", "spacing",
    "farm_hygiene", "transmission_prevention", "resistant_varieties", "other",
)
RECOMMENDATION_CATEGORIES = ("irrigation", "fertilizer", "crop_management")
_URL_RE = re.compile(r"^https?://", re.IGNORECASE)


def _db():
    return current_app.extensions["layer"].db


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _json() -> dict:
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise AuthError("Send the form values as JSON.")
    return data


def _clean(data: dict, spec: dict, *, lists=(), objects=()) -> dict:
    out, errors = {}, {}
    for name, rule in spec.items():
        kind, limit, required = rule
        if name not in data:
            continue
        raw = data[name]
        if kind == "str":
            value = " ".join(str(raw or "").split())
            if required and not value:
                errors[name] = "This field is required."
            elif len(value) > limit:
                errors[name] = f"Keep this under {limit} characters."
            out[name] = value or None
        elif kind == "int":
            if raw in (None, ""):
                value = None
            else:
                try:
                    if isinstance(raw, bool) or not (
                        isinstance(raw, int) or isinstance(raw, str) and raw.isdigit()
                    ):
                        raise ValueError
                    value = int(raw)
                    if value < 1:
                        raise ValueError
                except (TypeError, ValueError):
                    errors[name] = "Choose a valid item."
                    value = None
            out[name] = value
        elif kind == "date":
            if raw in (None, ""):
                out[name] = None
            else:
                try:
                    out[name] = date.fromisoformat(str(raw)).isoformat()
                except ValueError:
                    errors[name] = "Enter a valid date."
                    out[name] = None
        elif kind == "choice":
            value = str(raw or "")
            if value not in limit:
                errors[name] = "Choose one of the listed options."
            else:
                out[name] = value
        elif kind == "bool":
            if isinstance(raw, bool):
                out[name] = raw
            elif raw in (0, 1, "0", "1"):
                out[name] = bool(int(raw))
            else:
                errors[name] = "Choose yes or no."
        elif name in lists:
            if isinstance(raw, str):
                try:
                    parsed = json.loads(raw)
                except json.JSONDecodeError:
                    parsed = None
                values = parsed if isinstance(parsed, list) else raw.splitlines()
            else:
                values = raw
            values = values if isinstance(values, list) else []
            values = [" ".join(str(item).split()) for item in values if str(item).strip()]
            if len(values) > 20 or any(len(item) > 400 for item in values):
                errors[name] = "Use at most 20 lines of 400 characters each."
            else:
                out[name] = values
        elif name in objects:
            try:
                value = json.loads(raw) if isinstance(raw, str) else raw
            except json.JSONDecodeError:
                value = None
            if not isinstance(value, dict):
                errors[name] = "Enter a valid JSON object."
            else:
                out[name] = value
        if name in lists or name in objects:
            continue
    if errors:
        raise AuthError("Fix the highlighted fields.", 400, errors)
    return out


def _references(data: dict, *, crop=True, source=True) -> None:
    db = _db()
    if crop and data.get("crop_id") is not None and not db.query(
        "SELECT id FROM crop_catalog WHERE id = ?", (data["crop_id"],)
    ):
        raise AuthError("Fix the highlighted fields.", 400, {"crop_id": "Choose a crop from the catalog."})
    if source and data.get("source_id") is not None and not db.query(
        "SELECT id FROM knowledge_sources WHERE id = ?", (data["source_id"],)
    ):
        raise AuthError("Fix the highlighted fields.", 400, {"source_id": "Choose a source from the catalog."})
    if "disease_key" in data and data["disease_key"] not in current_app.extensions["agri"]["disease"].classes:
        raise AuthError("Fix the highlighted fields.", 400, {"disease_key": "Choose a disease label supported by the model."})


def _record_revision(entity: str, entity_id: int, action: str) -> None:
    rows = _db().query(f"SELECT * FROM {entity} WHERE id = ?", (entity_id,))
    if not rows:
        raise AuthError("Knowledge record not found.", 404)
    snapshot = json.dumps(rows[0], ensure_ascii=False, default=str)
    _db().insert(
        "INSERT INTO knowledge_revisions (entity_type, entity_id, action, snapshot, actor_id, created_at) "
        "VALUES (?, ?, ?, ?, ?, ?)",
        (entity, entity_id, action, snapshot, g.user["id"], _now()),
    )
    current_app.extensions["layer"].audit.log(
        g.user, f"expert.{action}", entity, entity_id, {"entity": entity}, request.remote_addr
    )


def _parse_rows(rows: list[dict], json_fields=()) -> list[dict]:
    for row in rows:
        if "active" in row:
            row["active"] = bool(row["active"])
        for field in json_fields:
            if row.get(field) is not None:
                row[field] = json.loads(row[field])
    return rows


def _save(entity: str, entity_id: int | None, data: dict, spec: dict, *, lists=(), objects=(),
          required_fields=(), json_fields=(), extra_validate=None):
    db = _db()
    existing = None
    if entity_id is not None:
        found = db.query(f"SELECT * FROM {entity} WHERE id = ?", (entity_id,))
        if not found:
            raise AuthError("Knowledge record not found.", 404)
        existing = found[0]
    merged = dict(existing or {})
    merged.update(data)
    missing = [field for field in required_fields if field not in merged or merged[field] in (None, "")]
    if missing:
        raise AuthError("Fix the highlighted fields.", 400, {field: "This field is required." for field in missing})
    cleaned = _clean(merged, spec, lists=lists, objects=objects)
    for field in lists:
        if field in merged:
            cleaned[field] = _clean({field: merged[field]}, {field: ("list", None, False)}, lists=lists)[field]
    for field in objects:
        if field in merged:
            cleaned[field] = _clean({field: merged[field]}, {field: ("object", None, False)}, objects=objects)[field]
    if extra_validate:
        extra_validate({**cleaned, "id": entity_id} if entity_id is not None else cleaned)
    persisted = {key: value for key, value in cleaned.items() if key != "id"}
    now = _now()
    for field in lists + objects:
        if field in persisted:
            persisted[field] = json.dumps(persisted[field], ensure_ascii=False)
    if entity_id is None:
        values = {**persisted, "created_by": g.user["id"], "updated_by": g.user["id"],
                  "created_at": now, "updated_at": now}
        columns = list(values)
        placeholders = ", ".join("?" for _ in columns)
        identifier = db.insert(
            f"INSERT INTO {entity} ({', '.join(columns)}) VALUES ({placeholders})",
            tuple(values[key] for key in columns),
        )
        action = "created"
    else:
        values = {**persisted, "updated_by": g.user["id"], "updated_at": now}
        assignments = ", ".join(f"{key} = ?" for key in values)
        db.execute(f"UPDATE {entity} SET {assignments} WHERE id = ?", (*values.values(), entity_id))
        identifier, action = entity_id, "updated"
    _record_revision(entity, identifier, action)
    return identifier


def _diagnosis_validate(data: dict) -> None:
    _references(data)
    params = [data["disease_key"]]
    crop_condition = "crop_id IS NULL"
    if data.get("crop_id") is not None:
        crop_condition = "crop_id = ?"
        params.append(data["crop_id"])
    params.append(data.get("id", -1))
    duplicate = _db().query(
        f"SELECT id FROM diagnosis_knowledge WHERE disease_key = ? AND {crop_condition} AND id <> ?",
        tuple(params),
    )
    if duplicate:
        raise AuthError("Fix the highlighted fields.", 400, {"disease_key": "A guide for this disease and crop already exists."})


@bp.get("/dashboard")
@role_required("expert")
def dashboard():
    layer = current_app.extensions["layer"]
    disease_classes = current_app.extensions["agri"]["disease"].classes
    counts = (
        ("sources", "knowledge_sources", False),
        ("diagnoses", "diagnosis_knowledge", True),
        ("treatments", "disease_treatments", True),
        ("preventions", "disease_preventions", True),
    )
    knowledge = {
        name: layer.db.query(
            f"SELECT COUNT(*) AS total FROM {table}" + (" WHERE active = ?" if has_active else ""),
            (True,) if has_active else (),
        )[0]["total"]
        for name, table, has_active in counts
    }
    return jsonify(ok=True, disease_keys=disease_classes, knowledge=knowledge)


@bp.get("/options")
@role_required("expert")
def options():
    db = _db()
    crops = db.query("SELECT id, name_en FROM crop_catalog WHERE active = ? ORDER BY name_en", (True,))
    sources = db.query("SELECT id, title FROM knowledge_sources ORDER BY title")
    return jsonify(ok=True, disease_keys=current_app.extensions["agri"]["disease"].classes, crops=crops,
                   sources=sources, treatment_types=TREATMENT_TYPES, prevention_categories=PREVENTION_CATEGORIES,
                   recommendation_categories=RECOMMENDATION_CATEGORIES)


SOURCE_SPEC = {
    "title": ("str", 180, True), "organization": ("str", 180, False), "url": ("str", 1000, False),
    "published_on": ("date", None, False), "notes": ("str", 3000, False),
}


@bp.get("/sources")
@role_required("expert")
def sources_list():
    return jsonify(ok=True, items=_db().query("SELECT * FROM knowledge_sources ORDER BY title, id"))


@bp.post("/sources")
@role_required("expert")
def sources_create():
    data = _json()
    out = _clean(data, SOURCE_SPEC)
    if out.get("url") and not _URL_RE.match(out["url"]):
        raise AuthError("Fix the highlighted fields.", 400, {"url": "Use a URL starting with http:// or https://."})
    source_id = _save("knowledge_sources", None, out, SOURCE_SPEC, required_fields=("title",))
    return jsonify(ok=True, id=source_id), 201


@bp.put("/sources/<int:item_id>")
@role_required("expert")
def sources_edit(item_id: int):
    data = _json()
    out = _clean(data, SOURCE_SPEC)
    if out.get("url") and not _URL_RE.match(out["url"]):
        raise AuthError("Fix the highlighted fields.", 400, {"url": "Use a URL starting with http:// or https://."})
    _save("knowledge_sources", item_id, out, SOURCE_SPEC, required_fields=("title",))
    return jsonify(ok=True)


DIAGNOSIS_SPEC = {
    "disease_key": ("str", 80, True), "crop_id": ("int", None, False),
    "scientific_name": ("str", 180, False), "description": ("str", 4000, True),
    "differential_guidance": ("str", 3000, False), "identification_guidance": ("str", 3000, False),
    "difficult_conditions": ("str", 2000, False), "source_id": ("int", None, False),
    "active": ("bool", None, False),
    **{field: ("list", None, False) for field in DIAGNOSIS_LISTS},
}


@bp.get("/diagnoses")
@role_required("expert")
def diagnoses_list():
    rows = _db().query(
        "SELECT d.*, c.name_en AS crop_name, s.title AS source_title FROM diagnosis_knowledge d "
        "LEFT JOIN crop_catalog c ON c.id = d.crop_id LEFT JOIN knowledge_sources s ON s.id = d.source_id "
        "ORDER BY d.disease_key, c.name_en"
    )
    return jsonify(ok=True, items=_parse_rows(rows, DIAGNOSIS_LISTS))


@bp.post("/diagnoses")
@role_required("expert")
def diagnoses_create():
    out = _clean(_json(), DIAGNOSIS_SPEC, lists=DIAGNOSIS_LISTS)
    _diagnosis_validate(out)
    item_id = _save("diagnosis_knowledge", None, out, DIAGNOSIS_SPEC, lists=DIAGNOSIS_LISTS,
                    required_fields=("disease_key", "description"), extra_validate=_diagnosis_validate)
    return jsonify(ok=True, id=item_id), 201


@bp.put("/diagnoses/<int:item_id>")
@role_required("expert")
def diagnoses_edit(item_id: int):
    out = _clean(_json(), DIAGNOSIS_SPEC, lists=DIAGNOSIS_LISTS)
    _save("diagnosis_knowledge", item_id, out, DIAGNOSIS_SPEC, lists=DIAGNOSIS_LISTS,
          required_fields=("disease_key", "description"), extra_validate=_diagnosis_validate)
    return jsonify(ok=True)


TREATMENT_SPEC = {
    "disease_key": ("str", 80, True), "crop_id": ("int", None, False), "treatment_name": ("str", 180, True),
    "treatment_type": ("choice", TREATMENT_TYPES, True), "description": ("str", 4000, True),
    "application_instructions": ("str", 3000, False), "precautions": ("str", 3000, False),
    "when_to_apply": ("str", 1000, False), "safety_information": ("str", 3000, False),
    "source_id": ("int", None, False), "active": ("bool", None, False),
    "methods": ("list", None, False),
}


def _treatment_validate(data: dict) -> None:
    _references(data)
    if data["treatment_type"] == "chemical":
        errors = {}
        if not data.get("safety_information"):
            errors["safety_information"] = "Safety information is required for chemical treatments."
        if not data.get("source_id"):
            errors["source_id"] = "A source is required for chemical treatments."
        if errors:
            raise AuthError("Fix the highlighted fields.", 400, errors)


@bp.get("/treatments")
@role_required("expert")
def treatments_list():
    rows = _db().query(
        "SELECT t.*, c.name_en AS crop_name, s.title AS source_title FROM disease_treatments t "
        "LEFT JOIN crop_catalog c ON c.id = t.crop_id LEFT JOIN knowledge_sources s ON s.id = t.source_id "
        "ORDER BY t.disease_key, t.treatment_name"
    )
    return jsonify(ok=True, items=_parse_rows(rows, ("methods",)))


@bp.post("/treatments")
@role_required("expert")
def treatments_create():
    out = _clean(_json(), TREATMENT_SPEC, lists=("methods",))
    _treatment_validate(out)
    item_id = _save("disease_treatments", None, out, TREATMENT_SPEC, lists=("methods",),
                    required_fields=("disease_key", "treatment_name", "treatment_type", "description"),
                    extra_validate=_treatment_validate)
    return jsonify(ok=True, id=item_id), 201


@bp.put("/treatments/<int:item_id>")
@role_required("expert")
def treatments_edit(item_id: int):
    out = _clean(_json(), TREATMENT_SPEC, lists=("methods",))
    _save("disease_treatments", item_id, out, TREATMENT_SPEC, lists=("methods",),
          required_fields=("disease_key", "treatment_name", "treatment_type", "description"),
          extra_validate=_treatment_validate)
    return jsonify(ok=True)


PREVENTION_SPEC = {
    "disease_key": ("str", 80, True), "crop_id": ("int", None, False),
    "category": ("choice", PREVENTION_CATEGORIES, True), "title": ("str", 180, True),
    "guidance": ("str", 4000, True), "growth_stage": ("str", 80, False),
    "conditions": ("object", None, False), "source_id": ("int", None, False), "active": ("bool", None, False),
}


def _prevention_validate(data: dict) -> None:
    _references(data)


@bp.get("/preventions")
@role_required("expert")
def preventions_list():
    rows = _db().query(
        "SELECT p.*, c.name_en AS crop_name, s.title AS source_title FROM disease_preventions p "
        "LEFT JOIN crop_catalog c ON c.id = p.crop_id LEFT JOIN knowledge_sources s ON s.id = p.source_id "
        "ORDER BY p.disease_key, p.category, p.title"
    )
    return jsonify(ok=True, items=_parse_rows(rows, ("conditions",)))


@bp.post("/preventions")
@role_required("expert")
def preventions_create():
    out = _clean(_json(), PREVENTION_SPEC, objects=("conditions",))
    _prevention_validate(out)
    item_id = _save("disease_preventions", None, out, PREVENTION_SPEC, objects=("conditions",),
                    required_fields=("disease_key", "category", "title", "guidance"), extra_validate=_prevention_validate)
    return jsonify(ok=True, id=item_id), 201


@bp.put("/preventions/<int:item_id>")
@role_required("expert")
def preventions_edit(item_id: int):
    out = _clean(_json(), PREVENTION_SPEC, objects=("conditions",))
    _save("disease_preventions", item_id, out, PREVENTION_SPEC, objects=("conditions",),
          required_fields=("disease_key", "category", "title", "guidance"), extra_validate=_prevention_validate)
    return jsonify(ok=True)


RECOMMENDATION_SPEC = {
    "text_en": ("str", 2000, True), "text_rw": ("str", 2000, False),
    "category": ("choice", RECOMMENDATION_CATEGORIES, True), "crop_id": ("int", None, False),
    "growth_stage": ("str", 80, False), "environmental_conditions": ("object", None, False),
    "source_id": ("int", None, False), "active": ("bool", None, False),
}


def _recommendation_validate(data: dict) -> None:
    _references(data)


@bp.get("/recommendations")
@role_required("expert")
def recommendations_list():
    rows = _db().query(
        "SELECT r.*, c.name_en AS crop_name, s.title AS source_title FROM recommendations r "
        "LEFT JOIN crop_catalog c ON c.id = r.crop_id LEFT JOIN knowledge_sources s ON s.id = r.source_id "
        "WHERE r.category IS NOT NULL ORDER BY r.updated_at DESC, r.id DESC"
    )
    return jsonify(ok=True, items=_parse_rows(rows, ("environmental_conditions",)))


@bp.post("/recommendations")
@role_required("expert")
def recommendations_create():
    out = _clean(_json(), RECOMMENDATION_SPEC, objects=("environmental_conditions",))
    _recommendation_validate(out)
    now = _now()
    values = {**out, "crop_key": None, "district": None, "starts_on": None, "ends_on": None,
              "created_by": g.user["id"], "updated_by": g.user["id"], "created_at": now, "updated_at": now}
    for field in ("environmental_conditions",):
        values[field] = json.dumps(values[field], ensure_ascii=False)
    columns = list(values)
    item_id = _db().insert(
        f"INSERT INTO recommendations ({', '.join(columns)}) VALUES ({', '.join('?' for _ in columns)})",
        tuple(values[key] for key in columns),
    )
    _record_revision("recommendations", item_id, "created")
    return jsonify(ok=True, id=item_id), 201


@bp.put("/recommendations/<int:item_id>")
@role_required("expert")
def recommendations_edit(item_id: int):
    existing = _db().query("SELECT * FROM recommendations WHERE id = ? AND category IS NOT NULL", (item_id,))
    if not existing:
        raise AuthError("Recommendation not found.", 404)
    data = _json()
    for key in ("environmental_conditions",):
        if key in data and isinstance(data[key], str):
            try:
                data[key] = json.loads(data[key])
            except json.JSONDecodeError:
                raise AuthError("Fix the highlighted fields.", 400, {key: "Enter a valid JSON object."})
    merged = {**existing[0], **data}
    out = _clean(merged, RECOMMENDATION_SPEC, objects=("environmental_conditions",))
    _recommendation_validate(out)
    out["environmental_conditions"] = json.dumps(out["environmental_conditions"], ensure_ascii=False)
    values = {**out, "updated_by": g.user["id"], "updated_at": _now()}
    assignments = ", ".join(f"{key} = ?" for key in values)
    _db().execute(f"UPDATE recommendations SET {assignments} WHERE id = ?", (*values.values(), item_id))
    _record_revision("recommendations", item_id, "updated")
    return jsonify(ok=True)


@bp.delete("/<entity>/<int:item_id>")
@role_required("expert")
def deactivate(entity: str, item_id: int):
    if entity not in ("diagnoses", "treatments", "preventions", "recommendations"):
        raise AuthError("That knowledge section cannot be deactivated here.", 404)
    table = {
        "diagnoses": "diagnosis_knowledge",
        "treatments": "disease_treatments",
        "preventions": "disease_preventions",
        "recommendations": "recommendations",
    }[entity]
    if entity == "recommendations":
        found = _db().query(f"SELECT id FROM {table} WHERE id = ? AND category IS NOT NULL", (item_id,))
    else:
        found = _db().query(f"SELECT id FROM {table} WHERE id = ?", (item_id,))
    if not found:
        raise AuthError("Knowledge record not found.", 404)
    _db().execute(f"UPDATE {table} SET active = ?, updated_by = ?, updated_at = ? WHERE id = ?",
                  (False, g.user["id"], _now(), item_id))
    _record_revision(table, item_id, "deactivated")
    return jsonify(ok=True)
