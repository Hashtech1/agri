"""Central configuration. Every value can be overridden with an environment variable."""
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent


def _load_dotenv(path: Path) -> None:
    """Minimal .env loader so a copied .env file actually takes effect. Real environment wins."""
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


_load_dotenv(BASE_DIR / ".env")


def _env_bool(name: str, default: bool) -> bool:
    return os.getenv(name, "1" if default else "0").strip().lower() in ("1", "true", "yes", "on")


def _env_float(name: str, default: float) -> float:
    try:
        return float(os.getenv(name, default))
    except ValueError:
        return default


class Config:
    # Paths
    MODELS_DIR = BASE_DIR / "models"
    KNOWLEDGE_DIR = BASE_DIR / "knowledge"
    DATA_DIR = BASE_DIR / "data"
    DB_PATH = Path(os.getenv("AGRI_DB_PATH", DATA_DIR / "history.db"))   # SQLite file (used when DATABASE_URL is empty)
    # Supabase / Postgres connection string. When set, it replaces SQLite.
    DATABASE_URL = os.getenv("DATABASE_URL", "").strip()
    DB_POOL_SIZE = int(_env_float("DB_POOL_SIZE", 5))

    DISEASE_MODEL_PATH = Path(os.getenv("DISEASE_MODEL_PATH", MODELS_DIR / "disease_mobilenetv3_finetuned.pth"))
    DISEASE_CLASSES_PATH = Path(os.getenv("DISEASE_CLASSES_PATH", MODELS_DIR / "disease_classes_finetuned.json"))
    CROP_MODEL_PATH = MODELS_DIR / "crop_recommendation_model.pkl"
    CROP_FEATURES_PATH = MODELS_DIR / "features.pkl"

    # Upload safety
    MAX_CONTENT_LENGTH = int(_env_float("MAX_UPLOAD_MB", 8) * 1024 * 1024)
    ALLOWED_EXTENSIONS = {"jpg", "jpeg", "png", "webp"}
    MIN_IMAGE_SIDE = 64          # reject images smaller than this
    MAX_IMAGE_PIXELS = 40_000_000  # decompression-bomb guard

    # Decision thresholds for the disease model
    CONFIDENT_THRESHOLD = _env_float("CONFIDENT_THRESHOLD", 0.60)  # at or above: confident result
    UNCERTAIN_THRESHOLD = _env_float("UNCERTAIN_THRESHOLD", 0.40)  # below: refuse to name a disease
    MIN_MARGIN = _env_float("MIN_MARGIN", 0.12)                    # top1 - top2 gap needed to be confident

    # Accounts and sessions
    AUTH_REQUIRED = _env_bool("AUTH_REQUIRED", True)      # set 0 only for API-level demos; portal UI still uses sign-in
    SECRET_KEY = os.getenv("SECRET_KEY")                  # if unset, one is generated and saved next to the database
    COOKIE_SECURE = _env_bool("COOKIE_SECURE", False)     # set 1 when served over HTTPS
    SESSION_DAYS = int(_env_float("SESSION_DAYS", 30))    # lifetime of a "keep me signed in" session
    BEHIND_PROXY = _env_bool("BEHIND_PROXY", False)       # set 1 behind nginx / a load balancer
    PASSWORD_MIN_LENGTH = int(_env_float("PASSWORD_MIN_LENGTH", 8))
    RESET_TOKEN_MINUTES = int(_env_float("RESET_TOKEN_MINUTES", 30))
    APP_BASE_URL = os.getenv("APP_BASE_URL", "")          # used in reset links, e.g. https://agri.example.com
    DEV_SHOW_RESET_LINK = _env_bool("DEV_SHOW_RESET_LINK", False)  # local demos only: never enable in production

    # Email (password reset). Without SMTP_HOST the reset link is written to the server log instead.
    SMTP_HOST = os.getenv("SMTP_HOST", "")
    SMTP_PORT = int(_env_float("SMTP_PORT", 587))
    SMTP_USER = os.getenv("SMTP_USER", "")
    SMTP_PASSWORD = os.getenv("SMTP_PASSWORD", "")
    MAIL_FROM = os.getenv("MAIL_FROM", "Smart Agriculture <no-reply@localhost>")

    TESTING = False
    TIMEZONE = os.getenv("TIMEZONE", "Africa/Kigali")  # farm dates and reminders follow this local day

    # SMS reminders. SMS_PROVIDER: "" (off), "log" (writes messages to the server log, for testing) or "africastalking".
    SMS_PROVIDER = os.getenv("SMS_PROVIDER", "").strip().lower()
    AT_USERNAME = os.getenv("AT_USERNAME", "")            # Africa's Talking username ("sandbox" for testing)
    AT_API_KEY = os.getenv("AT_API_KEY", "")
    AT_SENDER_ID = os.getenv("AT_SENDER_ID", "")          # optional approved sender name
    # Reminder scheduler inside the web app (safe with several workers). Or run scripts/send_reminders.py from cron.
    REMINDER_SCHEDULER = _env_bool("REMINDER_SCHEDULER", False)
    REMINDER_HOUR = int(_env_float("REMINDER_HOUR", 7))   # local hour of day to send

    # Rate limits as (allowed events, window in seconds). In memory and per process.
    RATE_LIMITS = {
        "login_ip": (30, 600),
        "register_ip": (10, 3600),
        "forgot_ip": (10, 900),
        "forgot_email": (3, 3600),
        "login_fail_email": (5, 900),   # failed sign-ins per email before a temporary block
    }

    # Server
    DEBUG = os.getenv("FLASK_DEBUG", "0") == "1"
    CORS_ORIGINS = os.getenv("CORS_ORIGINS", "")  # empty = same-origin only (recommended with cookie sessions)
    HOST = os.getenv("HOST", "127.0.0.1")
    PORT = int(os.getenv("PORT", 5000))

    # Weather
    WEATHER_TIMEOUT = _env_float("WEATHER_TIMEOUT", 6)
