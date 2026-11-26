"""Crop catalog: names (English and Kinyarwanda), categories and typical maturity, managed by administrators.
Defaults are added once at start-up and never overwrite an administrator's edits."""
from __future__ import annotations

import re
from datetime import datetime, timezone

CATEGORIES = ["cereal", "legume", "vegetable", "fruit", "tuber", "cash crop", "fibre", "other"]

# (key, English name, Kinyarwanda name or None, category). Only Kinyarwanda names that are well known are filled in;
# an administrator can complete the rest. DRAFT: review before relying on it.
MODEL_CROPS = {
    "rice": ("Rice", "Umuceri", "cereal"), "maize": ("Maize", "Ibigori", "cereal"),
    "chickpea": ("Chickpea", None, "legume"), "kidneybeans": ("Kidney beans", "Ibishyimbo", "legume"),
    "pigeonpeas": ("Pigeon peas", None, "legume"), "mothbeans": ("Moth beans", None, "legume"),
    "mungbean": ("Mung bean", None, "legume"), "blackgram": ("Black gram", None, "legume"), "lentil": ("Lentil", None, "legume"),
    "pomegranate": ("Pomegranate", None, "fruit"), "banana": ("Banana", "Igitoki", "fruit"), "mango": ("Mango", "Umwembe", "fruit"),
    "grapes": ("Grapes", "Imizabibu", "fruit"), "watermelon": ("Watermelon", None, "fruit"), "muskmelon": ("Muskmelon", None, "fruit"),
    "apple": ("Apple", None, "fruit"), "orange": ("Orange", "Icunga", "fruit"), "papaya": ("Papaya", "Ipapayi", "fruit"),
    "coconut": ("Coconut", None, "fruit"), "cotton": ("Cotton", "Ipamba", "fibre"), "jute": ("Jute", None, "fibre"),
    "coffee": ("Coffee", "Ikawa", "cash crop"),
}
EXTRA_CROPS = [
    ("Beans", "Ibishyimbo", "legume"), ("Cassava", "Imyumbati", "tuber"), ("Sweet potato", "Ibijumba", "tuber"),
    ("Irish potato", "Ibirayi", "tuber"), ("Sorghum", "Amasaka", "cereal"), ("Tomato", "Inyanya", "vegetable"),
    ("Cabbage", "Amashu", "vegetable"), ("Carrot", "Karoti", "vegetable"), ("Onion", "Ibitunguru", "vegetable"),
    ("Pepper", "Urusenda", "vegetable"), ("Soybean", "Soya", "legume"), ("Wheat", "Ingano", "cereal"),
    ("Tea", "Icyayi", "cash crop"), ("Avocado", "Avoka", "fruit"), ("Pineapple", "Inanasi", "fruit"),
]


def norm_key(text: str) -> str:
    """'Kidney beans', 'kidney_beans' and 'kidneybeans' all become 'kidneybeans'."""
    return re.sub(r"[^a-z0-9]", "", (text or "").lower())


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class CatalogStore:
    def __init__(self, db):
        self.db = db

    def seed_defaults(self) -> int:
        have = {r["key"] for r in self.db.query("SELECT key FROM crop_catalog")}
        rows = [(k, en, rw, cat) for k, (en, rw, cat) in MODEL_CROPS.items()]
        rows += [(en.lower(), en, rw, cat) for en, rw, cat in EXTRA_CROPS]
        added, now = 0, _now()
        for key, en, rw, cat in rows:
            if key in have:
                continue
            self.db.execute(
                "INSERT INTO crop_catalog (key, name_en, name_rw, category, active, created_at, updated_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?) ON CONFLICT (key) DO NOTHING", (key, en, rw, cat, True, now, now))
            added += 1
        return added

    def crops(self, lang: str = "en", active_only: bool = True) -> list[dict]:
        where = "WHERE active = ?" if active_only else ""
        rows = self.db.query(f"SELECT id, key, name_en, name_rw, category, days_to_maturity, notes_en, notes_rw, active "
                             f"FROM crop_catalog {where} ORDER BY name_en", (True,) if active_only else ())
        for r in rows:
            r["active"] = bool(r["active"])
            r["name"] = r["name_rw"] if lang == "rw" and r["name_rw"] else r["name_en"]
            r["notes"] = r["notes_rw"] if lang == "rw" and r["notes_rw"] else r["notes_en"]
        return rows

    def articles(self, lang: str = "en", published_only: bool = True) -> list[dict]:
        where = "WHERE published = ?" if published_only else ""
        rows = self.db.query(f"SELECT id, title_en, title_rw, body_en, body_rw, category, published, updated_at "
                             f"FROM knowledge_articles {where} ORDER BY id DESC", (True,) if published_only else ())
        for r in rows:
            r["published"] = bool(r["published"])
            r["title"] = r["title_rw"] if lang == "rw" and r["title_rw"] else r["title_en"]
            r["body"] = r["body_rw"] if lang == "rw" and r["body_rw"] else r["body_en"]
        return rows
