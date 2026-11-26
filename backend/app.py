"""AI-Based Smart Agriculture System: Flask application.

Run for development:   python -m backend.app
Run in production:     gunicorn "backend.app:create_app()"
"""
from __future__ import annotations

import logging
import os
import secrets
import sys
from pathlib import Path

if __package__ in (None, ""):  # allow `python backend/app.py`
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from flask import Flask, jsonify, redirect, render_template, request, url_for
from flask_cors import CORS
from werkzeug.exceptions import HTTPException
from werkzeug.middleware.proxy_fix import ProxyFix

from backend.auth import current_user_id, farmer_or_demo_required, init_auth
from backend.config import BASE_DIR, Config
from backend.services.crop_service import CropService, InputError
from backend.services.database import HistoryStore
from backend.services.disease_service import DiseaseService, ImageError
from backend.services.mailer import Mailer
from backend.services.ratelimit import RateLimiter
from backend.services.recommendation import RecommendationEngine
from backend.services.users import UserStore
from backend.services.weather_service import WeatherError, WeatherService

log = logging.getLogger("agri")


def _clean_crop(raw: str | None, known: list[str]) -> str | None:
    crop = (raw or "").strip().lower()
    return crop if crop in known else None


def _float_or_none(value):
    try:
        return float(value) if value not in (None, "") else None
    except (TypeError, ValueError):
        return None


def _load_secret_key(config: type[Config]) -> str:
    """Use SECRET_KEY if set. Otherwise create one once and keep it next to the database."""
    if config.SECRET_KEY:
        return config.SECRET_KEY
    key_file = Path(config.DB_PATH).parent / ".secret_key"
    if key_file.exists():
        return key_file.read_text(encoding="utf-8").strip()
    key = secrets.token_hex(32)
    key_file.parent.mkdir(parents=True, exist_ok=True)
    key_file.write_text(key, encoding="utf-8")
    try:
        os.chmod(key_file, 0o600)
    except OSError:
        pass
    return key


def create_app(config: type[Config] = Config) -> Flask:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

    app = Flask(__name__, template_folder=str(BASE_DIR / "templates"), static_folder=str(BASE_DIR / "static"))
    app.config["MAX_CONTENT_LENGTH"] = config.MAX_CONTENT_LENGTH
    if config.BEHIND_PROXY:
        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)
    if config.CORS_ORIGINS:  # cookie sessions are same-origin by default; open this only if you need it
        CORS(app, resources={r"/api/*": {"origins": config.CORS_ORIGINS}}, supports_credentials=True)

    Path(config.DB_PATH).parent.mkdir(parents=True, exist_ok=True)
    config.SECRET_KEY = _load_secret_key(config)
    from backend.services.dblayer import build_db_layer
    from backend.services.i18n import norm, tr
    from backend.services.knowledge import KnowledgeProvider
    layer = build_db_layer(config)
    provider = KnowledgeProvider(config.KNOWLEDGE_DIR, layer.db)
    disease = DiseaseService(config)
    crops = CropService(config)
    engine = RecommendationEngine(config, provider)
    crops.attach_db(layer.db)
    weather = WeatherService(config.WEATHER_TIMEOUT)
    history, users = layer.history, layer.users
    app.extensions["farmer"] = layer.farmer
    app.extensions["layer"] = layer
    app.extensions["provider"] = provider

    def request_lang() -> str:
        """The page tells us its language in the X-Lang header (English or Kinyarwanda only)."""
        return norm(request.headers.get("X-Lang", "en"))
    app.extensions["agri"] = {"disease": disease, "crops": crops, "engine": engine,
                              "weather": weather, "history": history, "users": users}
    mailer = Mailer(config)
    from backend.services.reminders import ReminderService
    from backend.services.sms import SmsSender
    reminders = ReminderService(config, layer, mailer, SmsSender(config))
    app.extensions["reminders"] = reminders
    if config.REMINDER_SCHEDULER and not config.TESTING:
        reminders.start_scheduler()
    init_auth(app, config, users, mailer, RateLimiter())
    from backend.admin import bp as admin_bp
    from backend.expert import bp as expert_bp
    from backend.farmer import bp as farmer_bp
    app.register_blueprint(farmer_bp)
    app.register_blueprint(admin_bp)
    app.register_blueprint(expert_bp)

    # ------------------------------------------------------------------ pages
    @app.get("/")
    def index():
        return render_template("index.html")

    @app.get("/reset-password")
    def reset_page():
        return render_template("index.html")

    @app.get("/admin")
    @app.get("/admin/<path:path>")
    def admin_page(path: str = ""):
        return render_template("admin/console.html")

    @app.get("/expert")
    @app.get("/expert/<path:path>")
    def expert_page(path: str = ""):
        return render_template("expert/portal.html")

    @app.get("/farmer")
    @app.get("/farmer/<path:path>")
    def farmer_page(path: str = ""):
        return render_template("farmer/portal.html")

    @app.get("/api/health")
    def health():
        return jsonify(ok=True, disease_classes=len(disease.classes), crops=len(crops.crops))

    @app.get("/api/public-config")
    def public_config():
        """What the sign-in page needs before anyone is signed in."""
        st = layer.settings.all()
        lang = request_lang()
        return jsonify(ok=True, default_language=st["default_language"], registration_open=st["registration_open"],
                       announcement=st["announcement_rw"] or st["announcement_en"] if lang == "rw" else st["announcement_en"])

    @app.get("/api/meta")
    def meta():
        return jsonify(
            ok=True,
            crops=crops.crops,
            diseases=[{"label": c, "display_name": engine.display_name(c),
                       "category": (engine.entry(c) or {}).get("category")} for c in disease.classes],
            thresholds={"confident": config.CONFIDENT_THRESHOLD, "unrecognised": config.UNCERTAIN_THRESHOLD},
            max_upload_mb=config.MAX_CONTENT_LENGTH // (1024 * 1024),
        )

    # ------------------------------------------------------------------ weather
    @app.get("/api/weather")
    @farmer_or_demo_required
    def weather_lookup():
        city = request.args.get("city")
        lat, lon = _float_or_none(request.args.get("lat")), _float_or_none(request.args.get("lon"))
        place = None
        if city:
            place = weather.geocode(city)
            lat, lon = place["latitude"], place["longitude"]
        if lat is None or lon is None:
            raise WeatherError("Enter a town or allow location access.")
        data = weather.get_weather(lat, lon)
        data["location"] = place or {"name": "Your location", "latitude": lat, "longitude": lon}
        return jsonify(ok=True, **data)

    # ------------------------------------------------------------------ disease + recommendation
    @app.post("/api/analyze")
    @farmer_or_demo_required
    def analyze():
        file = request.files.get("image")
        if file is None or not file.filename:
            raise ImageError("Choose a leaf photo to analyse.")
        ext = file.filename.rsplit(".", 1)[-1].lower() if "." in file.filename else ""
        if ext not in config.ALLOWED_EXTENSIONS:
            raise ImageError("Unsupported file type. Upload a JPG, PNG or WEBP image.")

        lang = request_lang()
        crop = _clean_crop(request.form.get("crop"), crops.crops)
        planting = None
        if request.form.get("planting_id"):  # link this check to one of the farmer's own crop records
            try:
                pid = int(request.form["planting_id"])
            except ValueError:
                raise ImageError("Choose a crop from your own list.")
            planting = layer.farmer.get("plantings", pid, current_user_id()) if current_user_id() else None
            if planting is None:
                raise ImageError("Choose a crop from your own list.")
            if crop is None:
                crop = _clean_crop(planting["crop"].lower(), crops.crops)
        image = disease.load_image(file.stream)
        prediction = disease.predict(image, with_heatmap=request.form.get("heatmap", "1") != "0")

        # Optional context: weather and soil
        weather_data, weather_error = None, None
        lat, lon = _float_or_none(request.form.get("lat")), _float_or_none(request.form.get("lon"))
        if lat is not None and lon is not None:
            try:
                weather_data = weather.get_weather(lat, lon)
            except WeatherError as exc:
                weather_error = str(exc)

        crop_fit = None
        if crop:
            soil = {k: _float_or_none(request.form.get(k)) for k in ("N", "P", "K", "ph")}
            soil = {k: v for k, v in soil.items() if v is not None}
            if soil:
                crop_fit = crops.analyse_fit(crop, soil, lang)

        advice = engine.advise(prediction, crop=crop, weather=weather_data, crop_fit=crop_fit, lang=lang)
        diagnosis = {
            "label": prediction.label,
            "display_name": engine.display_name(prediction.label, lang),
            "category": advice.get("category"),
            "confidence": prediction.confidence,
            "status": prediction.status,
            "status_reason": tr(lang, prediction.status_reason),
            "top_k": [{**t, "display_name": engine.display_name(t["label"], lang)} for t in prediction.top_k],
            "quality_warnings": [tr(lang, w) for w in prediction.quality_warnings],
            "preview": prediction.preview_b64,
            "heatmap": prediction.heatmap_b64,
        }
        # The saved title is always English, so reports and analytics group the same disease together.
        title = engine.display_name(prediction.label, "en") if prediction.status != "unrecognised" else "Not recognised"
        link = {"id": planting["id"], "crop": planting["crop"], "farm_name": planting["farm_name"]} if planting else None
        record_id = history.add(
            "disease", title, crop, prediction.confidence, prediction.status,
            {"diagnosis": {k: v for k, v in diagnosis.items() if k not in ("preview", "heatmap")},
             "advice": advice, "crop": crop, "planting": link},
            user_id=current_user_id(), planting_id=planting["id"] if planting else None,
        )
        return jsonify(ok=True, id=record_id, crop=crop, planting=link, diagnosis=diagnosis, advice=advice,
                       weather=weather_data, weather_error=weather_error)

    # ------------------------------------------------------------------ crop advisor
    @app.post("/api/crop")
    @farmer_or_demo_required
    def crop_recommend():
        data = request.get_json(silent=True)
        if not isinstance(data, dict):
            raise InputError("Send the soil and weather values as JSON.")
        values = crops.parse_input(data)
        result = crops.recommend(values, lang=request_lang())
        history.add("crop", result["recommended"].title(), result["recommended"],
                    result["confidence"], "confident", result, user_id=current_user_id())
        return jsonify(ok=True, **result)

    # ------------------------------------------------------------------ history
    @app.get("/api/history")
    @farmer_or_demo_required
    def history_list():
        limit = min(max(int(request.args.get("limit", 30)), 1), 100)
        return jsonify(ok=True, items=history.list(limit, user_id=current_user_id()))

    @app.get("/api/history/<int:item_id>")
    @farmer_or_demo_required
    def history_item(item_id: int):
        item = history.get(item_id, user_id=current_user_id())
        if not item:
            return jsonify(ok=False, error="That record was not found."), 404
        return jsonify(ok=True, item=item)

    @app.delete("/api/history")
    @farmer_or_demo_required
    def history_clear():
        history.clear(user_id=current_user_id())
        return jsonify(ok=True)

    # ------------------------------------------------------------------ legacy endpoints (v1 clients)
    @app.post("/predict")
    def legacy_predict():
        return crop_recommend()

    @app.post("/predict-disease")
    def legacy_predict_disease():
        return analyze()

    # ------------------------------------------------------------------ errors
    @app.errorhandler(ImageError)
    @app.errorhandler(InputError)
    @app.errorhandler(WeatherError)
    def handle_user_error(exc):
        status = 502 if isinstance(exc, WeatherError) else 400
        return jsonify(ok=False, error=str(exc)), status

    @app.errorhandler(413)
    def too_large(_exc):
        return jsonify(ok=False, error=f"The file is too large. The limit is "
                                       f"{config.MAX_CONTENT_LENGTH // (1024 * 1024)} MB."), 413

    @app.errorhandler(404)
    def not_found(_exc):
        return jsonify(ok=False, error="Not found."), 404

    @app.errorhandler(Exception)
    def unexpected(exc):
        if isinstance(exc, HTTPException):  # 405, 400 and friends keep their own status
            return jsonify(ok=False, error=exc.description), exc.code
        log.exception("Unhandled error: %s", exc)
        return jsonify(ok=False, error="Something went wrong on the server. Please try again."), 500

    return app


if __name__ == "__main__":
    flask_app = create_app()
    flask_app.run(host=Config.HOST, port=Config.PORT, debug=Config.DEBUG)
