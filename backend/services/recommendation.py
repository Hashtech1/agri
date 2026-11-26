"""Smart recommendation engine.

Turns a model prediction plus context (crop, current weather, soil values) into
structured, actionable advice using the knowledge base in knowledge/diseases.json.
The classifier decides WHAT the problem is. This module decides what to DO about it.
"""
from __future__ import annotations

import logging

from backend.services.i18n import tr
from backend.services.knowledge import KnowledgeProvider

log = logging.getLogger(__name__)

SAFETY_NOTICE = (
    "This is decision support, not a prescription. Use only products registered in your country, "
    "follow the label, and confirm serious or spreading problems with a local agricultural extension officer."
)

FOLLOW_UP = {
    "fungal": "Check the plants again in 5 to 7 days. If new spots appear on healthy leaves, repeat the treatment and call an expert.",
    "pest": "Scout again in 3 to 4 days, looking under leaves and at growing tips. Compare numbers with today.",
    "viral": "Check the neighbouring plants every week. Remove any new infected plants immediately.",
    "healthy": "Keep scouting weekly.",
}

# Problems made worse by too much nitrogen (soft, lush growth).
NITROGEN_SENSITIVE = {"Aphids", "Powdery_Mildew", "Anthracnose", "Mites"}

RISK_LABELS = {"none": "No risk found", "low": "Low risk", "medium": "Moderate risk", "high": "High risk"}


class RecommendationEngine:
    def __init__(self, config, provider: KnowledgeProvider | None = None):
        self.provider = provider or KnowledgeProvider(config.KNOWLEDGE_DIR)
        log.info("Knowledge base loaded (%d entries)", len(self.provider.labels))

    # ------------------------------------------------------------------ public
    @property
    def kb(self) -> dict:
        return {k: self.provider.entry(k) for k in self.provider.labels}

    def entry(self, label: str, lang: str = "en") -> dict | None:
        return self.provider.entry(label, lang)

    def display_name(self, label: str, lang: str = "en") -> str:
        e = self.provider.entry(label, lang)
        return e["display_name"] if e else label.replace("_", " ")

    def advise(self, prediction, crop: str | None = None, weather: dict | None = None,
               crop_fit: dict | None = None, lang: str = "en") -> dict:
        """Build the advice block for a disease prediction.

        prediction: services.disease_service.Prediction
        crop:       lowercase crop name or None
        weather:    output of WeatherService.get_weather() or None
        crop_fit:   output of CropService.analyse_fit() for the chosen crop, or None
        """
        if prediction.status == "unrecognised":
            return self._unrecognised_advice(prediction, lang)

        entry = self.provider.entry(prediction.label, lang)
        if entry is None:
            return self._unrecognised_advice(prediction, lang)

        weather_alerts, weather_boost = self._weather_alerts(entry, weather, lang)
        crop_notes = self._crop_notes(entry, crop, lang)
        soil_notes = self._soil_notes(prediction.label, crop_fit, lang)
        risk = self._risk(entry, prediction, weather_boost, lang)

        advice = {
            "summary": entry["summary"],
            "category": entry["category"],
            "risk": risk,
            "spread": entry["spread"],
            "symptoms": entry["symptoms"],
            "causes": entry["causes"],
            "immediate_actions": entry["immediate_actions"],
            "organic_options": entry["organic_options"],
            "chemical_options": entry["chemical_options"],
            "prevention": entry["prevention"],
            "follow_up": tr(lang, FOLLOW_UP.get(entry["category"], FOLLOW_UP["pest"])),
            "see_expert_if": entry["see_expert_if"],
            "weather_alerts": weather_alerts,
            "crop_notes": crop_notes,
            "soil_notes": soil_notes,
            "alternatives": self._alternatives(prediction, lang),
            "safety_notice": tr(lang, SAFETY_NOTICE),
        }
        expert = self.provider.expert_guidance(prediction.label, crop, lang)
        if any((expert["diagnosis"], expert["treatments"], expert["preventions"], expert["recommendations"])):
            if prediction.status != "confident":
                expert["treatments"] = []
            advice["expert_knowledge"] = expert
        if prediction.status == "uncertain":
            advice["caution"] = tr(
                lang,
                "The result is uncertain, so confirm it before you spray anything. "
                "The actions below are low-risk steps that are safe whichever problem it turns out to be.")
            # Only keep non-chemical steps for an uncertain result.
            advice["chemical_options"] = []
        return advice

    # ------------------------------------------------------------------ pieces
    def _unrecognised_advice(self, prediction, lang: str = "en") -> dict:
        return {
            "summary": tr(lang, "No known problem could be matched to this photo."),
            "category": "unknown",
            "risk": {"level": "none", "label": tr(lang, "Cannot assess"), "score": 0.0, "reasons": []},
            "immediate_actions": [
                tr(lang, "Take a close, well-lit photo of one affected leaf on a plain background"),
                tr(lang, "Include a second photo of the underside of the leaf and one of the whole plant"),
                tr(lang, "If the plant is wilting or dying quickly, show it to a local extension officer"),
            ],
            "organic_options": [], "chemical_options": [], "prevention": [],
            "weather_alerts": [], "crop_notes": [], "soil_notes": [],
            "alternatives": self._alternatives(prediction, lang),
            "follow_up": tr(lang, "Retake the photo and try again. Do not treat the plant based on this result."),
            "see_expert_if": tr(lang, "The leaf shows spots, wilting, insects or webbing that you cannot identify."),
            "safety_notice": tr(lang, SAFETY_NOTICE),
        }

    def _alternatives(self, prediction, lang: str = "en") -> list[dict]:
        alts = []
        for item in prediction.top_k[1:]:
            e = self.provider.entry(item["label"], lang)
            alts.append({
                "label": item["label"],
                "display_name": self.display_name(item["label"], lang),
                "confidence": item["confidence"],
                "category": e["category"] if e else None,
                "summary": e["summary"] if e else "",
            })
        return alts

    def _risk(self, entry: dict, prediction, weather_boost: float, lang: str = "en") -> dict:
        if entry["category"] == "healthy":
            return {"level": "none", "label": tr(lang, RISK_LABELS["none"]), "score": 0.0, "reasons": []}

        score = entry["base_risk"] * (0.6 + 0.4 * prediction.confidence) + weather_boost
        score = max(0.0, min(1.0, score))
        level = "high" if score >= 0.62 else "medium" if score >= 0.38 else "low"

        reasons = [entry["spread"]]
        if weather_boost > 0:
            reasons.append(tr(lang, "Current weather favours this problem."))
        if prediction.status == "uncertain":
            reasons.append(tr(lang, "The diagnosis is uncertain, so the real risk may differ."))
        return {"level": level, "label": tr(lang, RISK_LABELS[level]), "score": round(score, 2), "reasons": reasons}

    @staticmethod
    def _weather_alerts(entry: dict, weather: dict | None, lang: str = "en") -> tuple[list[str], float]:
        if not weather:
            return [], 0.0
        cur = weather.get("current", {})
        t, h = cur.get("temperature"), cur.get("humidity")
        cond = entry.get("risk_conditions") or {}
        if not cond or t is None or h is None:
            return [], 0.0

        favours = True
        if "min_humidity" in cond and h < cond["min_humidity"]:
            favours = False
        if "max_humidity" in cond and h > cond["max_humidity"]:
            favours = False
        if "min_temp" in cond and t < cond["min_temp"]:
            favours = False
        if "max_temp" in cond and t > cond["max_temp"]:
            favours = False

        ts, hs = f"{t:.0f}", f"{h:.0f}"
        if favours:
            msg = tr(lang, "Current weather favours this problem ({t}°C, {h}% humidity). {note} Scout more often over the next few days.",
                     t=ts, h=hs, note=cond.get("note") or "")
            return [" ".join(msg.split())], 0.12
        return [tr(lang, "Current weather ({t}°C, {h}% humidity) is less favourable for this problem, but conditions can change quickly.",
                   t=ts, h=hs)], 0.0

    @staticmethod
    def _crop_notes(entry: dict, crop: str | None, lang: str = "en") -> list[str]:
        if entry.get("category") == "healthy" or not crop or crop in ("other", "unknown"):
            return []
        crops = entry.get("commonly_affected_crops") or []
        name = crop.replace("_", " ").title()
        if entry.get("broad_host_range"):
            return [tr(lang, "This problem is found on many crops, including {name}.", name=name)]
        if crop in crops:
            return [tr(lang, "{disease} is commonly reported on {name}, which fits this result.", disease=entry["display_name"], name=name)]
        if crops:
            shown = ", ".join(c.title() for c in crops[:6])
            return [tr(lang, "{disease} is mostly reported on crops such as {shown}. It is less common on {name}, so double-check the symptoms before treating.",
                       disease=entry["display_name"], shown=shown, name=name)]
        return []

    @staticmethod
    def _soil_notes(label: str, crop_fit: dict | None, lang: str = "en") -> list[str]:
        if not crop_fit or not crop_fit.get("factors"):
            return []
        notes = []
        by_name = {f["name"]: f for f in crop_fit["factors"]}
        if label in NITROGEN_SENSITIVE and by_name.get("N", {}).get("state") == "high":
            notes.append(tr(lang, "Your nitrogen level is high for this crop. Too much nitrogen gives soft growth "
                                  "that this problem likes, so hold back on nitrogen fertiliser."))
        low = [f["label"] for f in crop_fit["factors"] if f["state"] == "low" and f["name"] in ("N", "P", "K")]
        if low and label != "Healthy":
            notes.append(tr(lang, "{low} is below the usual range for this crop. Balanced nutrition "
                                  "helps the plant recover, so see the soil advice in the Crop advisor.", low=", ".join(low)))
        return notes
