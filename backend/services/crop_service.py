"""Crop recommendation: top-N crops, per-factor fit analysis and soil / fertiliser advice."""
from __future__ import annotations

import json
import logging

import joblib
import pandas as pd

from backend.services.i18n import tr

log = logging.getLogger(__name__)

# Allowed input ranges, based on the training data with a safety margin.
INPUT_LIMITS = {
    "N": (0, 200), "P": (0, 200), "K": (0, 250),
    "temperature": (0, 50), "humidity": (0, 100),
    "ph": (3, 10), "rainfall": (0, 400),
}

LABELS = {
    "N": "Nitrogen", "P": "Phosphorus", "K": "Potassium",
    "temperature": "Temperature", "humidity": "Humidity",
    "ph": "Soil pH", "rainfall": "Rainfall",
}
UNITS = {"N": "kg/ha", "P": "kg/ha", "K": "kg/ha", "temperature": "°C",
         "humidity": "%", "ph": "", "rainfall": "mm"}

# Generic, label-agnostic corrections. A soil test should confirm any plan.
LOW_ADVICE = {
    "N": "Add a nitrogen source such as well-rotted manure, compost or a nitrogen fertiliser. Split the dose across the season.",
    "P": "Add a phosphorus source such as compost, bone meal or a phosphate fertiliser. Mix it into the root zone at planting.",
    "K": "Add a potassium source such as wood ash (in moderation), compost or a potash fertiliser.",
    "ph": "The soil is more acidic than this crop likes. Agricultural lime raises pH. Apply based on a soil test.",
}
HIGH_ADVICE = {
    "N": "Nitrogen is above the usual range. Skip nitrogen fertiliser for now, since too much gives soft growth that pests and disease prefer.",
    "P": "Phosphorus is above the usual range. Skip phosphate fertiliser this season.",
    "K": "Potassium is above the usual range. Skip potash fertiliser this season.",
    "ph": "The soil is more alkaline than this crop likes. Compost and elemental sulfur can lower pH slowly. Apply based on a soil test.",
}
CLIMATE_NOTES = {
    ("temperature", "low"): "It is cooler than this crop prefers. Consider planting in a warmer season or using protected cultivation.",
    ("temperature", "high"): "It is warmer than this crop prefers. Consider mulching, shade or planting in a cooler season.",
    ("humidity", "low"): "Humidity is lower than this crop prefers. Mulch to keep soil moisture.",
    ("humidity", "high"): "Humidity is higher than this crop prefers. Watch for fungal disease and keep good airflow.",
    ("rainfall", "low"): "Rainfall is lower than this crop prefers. Plan irrigation.",
    ("rainfall", "high"): "Rainfall is higher than this crop prefers. Make sure fields drain well.",
}


class InputError(ValueError):
    """Raised for invalid user input. The message is safe to show to users."""


class CropService:
    def __init__(self, config):
        self.model = joblib.load(config.CROP_MODEL_PATH)
        self.features: list[str] = list(joblib.load(config.CROP_FEATURES_PATH))
        with open(config.KNOWLEDGE_DIR / "crop_requirements.json", "r", encoding="utf-8") as f:
            self._req_file: dict = json.load(f)
        self._db = None          # set by attach_db(); lets administrators adjust the ideal ranges
        self._req_cache: dict | None = None
        self._req_loaded = 0.0
        log.info("Crop model loaded (%d crops)", len(self.model.classes_))

    @property
    def crops(self) -> list[str]:
        return sorted(self.requirements.keys())

    # ------------------------------------------------------------------ input
    # ------------------------------------------------------------------ ideal ranges (file + admin edits)
    def attach_db(self, db) -> None:
        self._db = db

    def invalidate(self) -> None:
        self._req_cache = None

    @property
    def requirements(self) -> dict:
        if self._db is None:
            return self._req_file
        import time
        if self._req_cache is None or time.monotonic() - self._req_loaded > 10:
            merged = json.loads(json.dumps(self._req_file))
            try:
                for row in self._db.query("SELECT key, requirements FROM crop_catalog WHERE requirements IS NOT NULL AND active = ?", (True,)):
                    if row["key"] not in merged:
                        continue
                    for feature, rng in json.loads(row["requirements"]).items():
                        if feature in merged[row["key"]] and isinstance(rng, dict):
                            merged[row["key"]][feature] = {**merged[row["key"]][feature],
                                                           "low": float(rng["low"]), "high": float(rng["high"])}
            except Exception:
                log.exception("Could not read crop requirement edits")
            self._req_cache, self._req_loaded = merged, time.monotonic()
        return self._req_cache

    def parse_input(self, data: dict) -> dict[str, float]:
        values: dict[str, float] = {}
        for name in self.features:
            raw = data.get(name)
            if raw is None or str(raw).strip() == "":
                raise InputError(f"{LABELS.get(name, name)} is required.")
            try:
                value = float(raw)
            except (TypeError, ValueError):
                raise InputError(f"{LABELS.get(name, name)} must be a number.")
            lo, hi = INPUT_LIMITS[name]
            if not lo <= value <= hi:
                raise InputError(f"{LABELS[name]} must be between {lo} and {hi}.")
            values[name] = value
        return values

    # ------------------------------------------------------------------ prediction
    def recommend(self, values: dict[str, float], top_n: int = 3, lang: str = "en") -> dict:
        frame = pd.DataFrame([[values[f] for f in self.features]], columns=self.features)
        probs = self.model.predict_proba(frame)[0]
        order = probs.argsort()[::-1][:top_n]

        results = []
        for rank, idx in enumerate(order):
            crop = str(self.model.classes_[idx])
            analysis = self.analyse_fit(crop, values, lang)
            results.append({
                "rank": rank + 1,
                "crop": crop,
                "probability": round(float(probs[idx]), 4),
                "fit_score": analysis["fit_score"],
                "factors": analysis["factors"],
                "soil_advice": analysis["soil_advice"],
                "climate_notes": analysis["climate_notes"],
            })

        best = results[0]
        return {
            "recommended": best["crop"],
            "confidence": best["probability"],
            "alternatives": results[1:],
            "details": best,
            "inputs": values,
            "agreement_note": self._agreement_note(results, lang),
        }

    @staticmethod
    def _agreement_note(results: list[dict], lang: str = "en") -> str:
        top, second = results[0], results[1] if len(results) > 1 else None
        if top["probability"] >= 0.8:
            return tr(lang, "The model is very sure about this match.")
        if second and top["probability"] - second["probability"] < 0.15:
            return tr(lang, "{a} and {b} are close. Compare local market prices, water and labour before deciding.",
                      a=top["crop"].title(), b=second["crop"].title())
        return tr(lang, "The model has a preferred crop but also sees other options. Check the alternatives.")

    # ------------------------------------------------------------------ explanation
    def analyse_fit(self, crop: str, values: dict[str, float], lang: str = "en") -> dict:
        ref = self.requirements.get(crop)
        if not ref:
            return {"fit_score": None, "factors": [], "soil_advice": [], "climate_notes": []}

        factors, soil_advice, climate_notes = [], [], []
        within = 0
        checked = 0
        for name in self.features:
            if name not in values:
                continue
            checked += 1
            low, high = ref[name]["low"], ref[name]["high"]
            v = values[name]
            if v < low:
                state = "low"
            elif v > high:
                state = "high"
            else:
                state = "ok"
                within += 1
            factors.append({
                "name": name, "label": tr(lang, LABELS[name]), "unit": UNITS[name], "value": v,
                "ideal_low": low, "ideal_high": high, "state": state,
            })
            if state != "ok":
                if name in LOW_ADVICE and state == "low":
                    soil_advice.append(tr(lang, LOW_ADVICE[name]))
                elif name in HIGH_ADVICE and state == "high":
                    soil_advice.append(tr(lang, HIGH_ADVICE[name]))
                elif (name, state) in CLIMATE_NOTES:
                    climate_notes.append(tr(lang, CLIMATE_NOTES[(name, state)]))

        return {
            "fit_score": round(within / checked, 2) if checked else None,
            "factors": factors,
            "soil_advice": soil_advice,
            "climate_notes": climate_notes,
        }

    def requirements_for(self, crop: str) -> dict | None:
        return self.requirements.get(crop)
