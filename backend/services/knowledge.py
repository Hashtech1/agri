"""Disease advice knowledge: the built-in files plus anything an administrator has edited.

Order of precedence for an entry: file (English) < admin edit (English); and for Kinyarwanda:
file overlay (knowledge/diseases.rw.json) < admin edit (Kinyarwanda). Edits live in the disease_catalog table.
"""
from __future__ import annotations

import json
import logging
import re
import threading
import time

log = logging.getLogger(__name__)

# Fields an administrator may change. category and base_risk drive the risk score and stay in the files.
EDITABLE_TEXT = ["display_name", "summary", "spread", "causes", "see_expert_if", "risk_note"]
EDITABLE_LISTS = ["symptoms", "immediate_actions", "organic_options", "chemical_options", "prevention"]
EDITABLE = EDITABLE_TEXT + EDITABLE_LISTS


def _load(path) -> dict:
    try:
        with open(path, "r", encoding="utf-8") as f:
            return {k: v for k, v in json.load(f).items() if not k.startswith("_")}
    except FileNotFoundError:
        return {}


class KnowledgeProvider:
    def __init__(self, knowledge_dir, db=None, ttl: float = 10.0):
        self.base = _load(knowledge_dir / "diseases.json")
        self.rw = _load(knowledge_dir / "diseases.rw.json")
        self.db, self.ttl = db, ttl
        self._over: dict | None = None
        self._loaded = 0.0
        self._lock = threading.Lock()

    # ------------------------------------------------------------------ overrides from the database
    def _overrides(self) -> dict:
        if self.db is None:
            return {}
        with self._lock:
            if self._over is None or time.monotonic() - self._loaded > self.ttl:
                try:
                    rows = self.db.query("SELECT class_key, data_en, data_rw FROM disease_catalog")
                    self._over = {r["class_key"]: {"en": json.loads(r["data_en"] or "{}"), "rw": json.loads(r["data_rw"] or "{}")}
                                  for r in rows}
                except Exception:  # a database hiccup must never stop diagnoses; fall back to the files
                    log.exception("Could not read disease_catalog")
                    self._over = self._over or {}
                self._loaded = time.monotonic()
            return self._over

    def invalidate(self) -> None:
        with self._lock:
            self._over = None

    # ------------------------------------------------------------------ reading
    @property
    def labels(self) -> list[str]:
        return list(self.base)

    def defaults(self, label: str, lang: str) -> dict | None:
        """The built-in values (files only), in the shape the admin editor works with."""
        base = self.base.get(label)
        if base is None:
            return None
        data = {k: base.get(k) for k in EDITABLE if k in base}
        data["risk_note"] = (base.get("risk_conditions") or {}).get("note")
        if lang == "rw":
            data = {k: self.rw.get(label, {}).get(k, data.get(k)) for k in EDITABLE}
        return data

    def entry(self, label: str, lang: str = "en") -> dict | None:
        base = self.base.get(label)
        if base is None:
            return None
        entry = json.loads(json.dumps(base))  # deep copy
        over = self._overrides().get(label, {})
        layers = [over.get("en") or {}]  # English edits first ...
        if lang == "rw":  # ... then the Kinyarwanda file overlay, then Kinyarwanda edits, which win
            layers += [self.rw.get(label, {}), over.get("rw") or {}]
        for layer in layers:
            for key, value in layer.items():
                if key not in EDITABLE or value is None:
                    continue
                if key == "risk_note":
                    entry["risk_conditions"] = {**(entry.get("risk_conditions") or {}), "note": value}
                else:
                    entry[key] = value
        return entry

    def expert_guidance(self, label: str, crop: str | None = None, lang: str = "en") -> dict:
        """Return active expert-authored guidance scoped to the disease and optional crop."""
        empty = {"diagnosis": None, "treatments": [], "preventions": [], "recommendations": []}
        if self.db is None or label not in self.labels:
            return empty

        crop_id = None
        if crop:
            crop_key = re.sub(r"[^a-z0-9]", "", crop.lower())
            catalog = self.db.query("SELECT id, key FROM crop_catalog WHERE active = ?", (True,))
            crop_id = next((row["id"] for row in catalog
                            if re.sub(r"[^a-z0-9]", "", row["key"].lower()) == crop_key), None)

        if crop_id is None:
            scope = "crop_id IS NULL"
            scope_params = ()
            ordering = "id"
            ordering_params = ()
        else:
            scope = "(crop_id IS NULL OR crop_id = ?)"
            scope_params = (crop_id,)
            ordering = "CASE WHEN d.crop_id = ? THEN 0 ELSE 1 END, d.id"
            ordering_params = (crop_id,)

        params = (label, True, *scope_params)
        diagnosis_rows = self.db.query(
            "SELECT d.*, c.name_en AS crop_name, s.title AS source_title, "
            "s.organization AS source_organization, s.url AS source_url "
            "FROM diagnosis_knowledge d LEFT JOIN crop_catalog c ON c.id = d.crop_id "
            "LEFT JOIN knowledge_sources s ON s.id = d.source_id "
            f"WHERE d.disease_key = ? AND d.active = ? AND {scope} "
            f"ORDER BY {ordering if crop_id is not None else 'd.id'} LIMIT 1",
            (*params, *ordering_params),
        )
        diagnosis = None
        if diagnosis_rows:
            row = diagnosis_rows[0]
            diagnosis = {
                key: row.get(key) for key in (
                    "disease_key", "scientific_name", "description", "affected_parts", "symptoms",
                    "diagnostic_signs", "disease_patterns", "similar_diseases", "differential_guidance",
                    "identification_guidance", "difficult_conditions", "crop_name",
                )
            }
            for key in ("affected_parts", "symptoms", "diagnostic_signs", "disease_patterns", "similar_diseases"):
                diagnosis[key] = json.loads(diagnosis[key] or "[]")
            diagnosis["source"] = _source_from_row(row)

        treatments = self._expert_rows(
            "disease_treatments", label, crop_id, scope, scope_params, ordering, ordering_params,
            "treatment_name",
        )
        for item in treatments:
            item["methods"] = json.loads(item["methods"] or "[]")
            item["source"] = _source_from_row(item)

        preventions = self._expert_rows(
            "disease_preventions", label, crop_id, scope, scope_params, ordering, ordering_params,
            "category, title",
        )
        for item in preventions:
            item["conditions"] = json.loads(item["conditions"] or "{}")
            item["source"] = _source_from_row(item)

        recommendations = self._expert_rows(
            "recommendations", label, crop_id, scope, scope_params, ordering, ordering_params,
            "category, id", disease_filter=False,
        )
        for item in recommendations:
            item["environmental_conditions"] = json.loads(item["environmental_conditions"] or "{}")
            item["text"] = (item.get("text_rw") if lang == "rw" else None) or item["text_en"]
            item["source"] = _source_from_row(item)

        return {
            "diagnosis": diagnosis,
            "treatments": treatments,
            "preventions": preventions,
            "recommendations": recommendations,
        }

    def _expert_rows(self, table, label, crop_id, scope, scope_params, ordering, ordering_params,
                     item_order, disease_filter=True):
        prefix = {"disease_treatments": "t", "disease_preventions": "p", "recommendations": "r"}[table]
        if crop_id is None:
            order_by = ", ".join(f"{prefix}.{part.strip()}" for part in item_order.split(","))
        else:
            order_by = ordering.replace("d.", f"{prefix}.")
            order_by += ", " + ", ".join(f"{prefix}.{part.strip()}" for part in item_order.split(","))
        scoped_where = scope.replace("crop_id", f"{prefix}.crop_id")
        source_id = "source_id"
        join = f"LEFT JOIN knowledge_sources s ON s.id = {prefix}.{source_id}"
        crop_join = f"LEFT JOIN crop_catalog c ON c.id = {prefix}.crop_id"
        disease_clause = f"{prefix}.disease_key = ? AND " if disease_filter else ""
        disease_params = (label,) if disease_filter else ()
        category_clause = "AND r.category IS NOT NULL " if table == "recommendations" else ""
        return self.db.query(
            f"SELECT {prefix}.*, c.name_en AS crop_name, s.title AS source_title, "
            f"s.organization AS source_organization, s.url AS source_url "
            f"FROM {table} {prefix} {crop_join} {join} "
            f"WHERE {disease_clause}{prefix}.active = ? {category_clause}AND {scoped_where} "
            f"ORDER BY {order_by} LIMIT 50",
            (*disease_params, True, *scope_params, *ordering_params),
        )


def _source_from_row(row: dict) -> dict | None:
    if not row.get("source_id"):
        return None
    return {
        "id": row["source_id"],
        "title": row.get("source_title"),
        "organization": row.get("source_organization"),
        "url": row.get("source_url"),
    }
