"""Accounts: sign up, sign in, sign out, forgotten password, plus CSRF protection and security headers.

Design notes
- Passwords are hashed with scrypt (Werkzeug). Plain passwords are never stored or logged.
- Sessions are signed, HttpOnly, SameSite=Lax cookies. Changing a password bumps token_version,
  which immediately invalidates every older session of that user.
- Sign-in errors never say whether the email exists, and an unknown email costs the same time as a
  wrong password.
- Reset tokens are random, stored only as a SHA-256 hash, valid for a short time and usable once.
- State-changing requests need an X-CSRF-Token header that matches the session.
"""
from __future__ import annotations

import hashlib
import hmac
import logging
import re
import secrets
from datetime import datetime, timedelta, timezone
from functools import wraps

from flask import Blueprint, current_app, g, jsonify, request, session
from werkzeug.security import check_password_hash, generate_password_hash

from backend.services.password_policy import check_password, describe_problems
from backend.services.users import DuplicateEmail

log = logging.getLogger("agri.auth")

EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+\-']+@[A-Za-z0-9\-]+(\.[A-Za-z0-9\-]+)*\.[A-Za-z]{2,}$")
# Used so that an unknown email takes as long to reject as a wrong password.
_DUMMY_HASH = generate_password_hash("not-a-real-password")

bp = Blueprint("auth", __name__, url_prefix="/api/auth")


class AuthError(Exception):
    """A problem to show the user. `fields` maps input names to messages for inline display."""

    def __init__(self, message: str, status: int = 400, fields: dict | None = None, retry_after: int | None = None):
        super().__init__(message)
        self.status = status
        self.fields = fields or {}
        self.retry_after = retry_after


# ---------------------------------------------------------------------- helpers
def _ctx() -> dict:
    return current_app.extensions["auth"]


def _client_ip() -> str:
    return request.remote_addr or "unknown"


def _json() -> dict:
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise AuthError("Send the form values as JSON.")
    return data


def _new_csrf() -> str:
    session["csrf"] = secrets.token_urlsafe(32)
    return session["csrf"]


ADMIN_ROLES = ("super_admin",)


def _active(user: dict) -> bool:
    return bool(user.get("is_active", True))


def _layer():
    return current_app.extensions.get("layer")


def _public(user: dict | None) -> dict | None:
    return {"id": user["id"], "name": user["name"], "email": user["email"],
            "role": user.get("role") or "farmer"} if user else None


def _sign_in(user: dict, remember: bool) -> str:
    """Start a fresh session (prevents session fixation) and return the new CSRF token."""
    session.clear()
    session["uid"] = user["id"]
    session["ver"] = user["token_version"]
    session.permanent = bool(remember)
    return _new_csrf()


def _limit(key: str, rule: str, message: str = "Too many attempts. Wait a few minutes and try again.") -> None:
    limit, window = _ctx()["config"].RATE_LIMITS[rule]
    limiter = _ctx()["limiter"]
    if not limiter.hit(key, limit, window):
        raise AuthError(message, 429, retry_after=limiter.retry_after(key, window))


def _clean_email(raw) -> str:
    return str(raw or "").strip().lower()


def _clean_name(raw) -> str:
    return " ".join(str(raw or "").split())


def _hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _policy_info() -> dict:
    return {"min_length": _ctx()["config"].PASSWORD_MIN_LENGTH}


def login_required(fn):
    """Protect a route. When AUTH_REQUIRED is off, the route is open and history is shared."""

    @wraps(fn)
    def wrapper(*args, **kwargs):
        if _ctx()["config"].AUTH_REQUIRED and g.get("user") is None:
            raise AuthError("Sign in to continue.", 401)
        return fn(*args, **kwargs)

    return wrapper


def role_required(*roles):
    """Require a signed-in user with one of the specified roles."""
    def decorate(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            user = g.get("user")
            if user is None:
                raise AuthError("Sign in to continue.", 401)
            if (user.get("role") or "farmer") not in roles:
                raise AuthError("This account does not have permission to access this resource.", 403)
            return fn(*args, **kwargs)
        return wrapper
    return decorate


def farmer_or_demo_required(fn):
    """Allow farmers, plus anonymous requests when the app is running in demo mode."""
    @wraps(fn)
    def wrapper(*args, **kwargs):
        user = g.get("user")
        if user is None:
            if _ctx()["config"].AUTH_REQUIRED:
                raise AuthError("Sign in to continue.", 401)
        elif (user.get("role") or "farmer") != "farmer":
            raise AuthError("Farmer access is required.", 403)
        return fn(*args, **kwargs)
    return wrapper


def current_user_id() -> int | None:
    user = g.get("user")
    return user["id"] if user else None


# ---------------------------------------------------------------------- routes
@bp.get("/me")
def me():
    if "csrf" not in session:
        _new_csrf()
    user = g.user
    return jsonify(ok=True, authenticated=user is not None, user=_public(user), csrf=session["csrf"],
                   policy=_policy_info(), auth_required=_ctx()["config"].AUTH_REQUIRED)


@bp.post("/register")
def register():
    ctx = _ctx()
    cfg = ctx["config"]
    _limit(f"register:{_client_ip()}", "register_ip")
    data = _json()
    if _layer() and not _layer().settings.get("registration_open"):
        raise AuthError("New registrations are closed right now. Please try again later.", 403)

    name, email = _clean_name(data.get("name")), _clean_email(data.get("email"))
    password = str(data.get("password") or "")
    errors: dict[str, str] = {}

    if not (2 <= len(name) <= 80) or not any(c.isalpha() for c in name):
        errors["name"] = "Enter your full name (2 to 80 characters)."
    if len(email) > 254 or not EMAIL_RE.match(email):
        errors["email"] = "Enter a valid email address, for example name@example.com."
    result = check_password(password, cfg.PASSWORD_MIN_LENGTH, email=email, name=name)
    if not result["valid"]:
        errors["password"] = describe_problems(result)
    if "confirm" in data and data.get("confirm") != password:
        errors["confirm"] = "The passwords do not match."
    if errors:
        raise AuthError("Fix the highlighted fields.", 400, errors)

    try:
        user = ctx["users"].create(email, name, generate_password_hash(password))
    except DuplicateEmail:
        raise AuthError("An account with this email already exists.", 409,
                        {"email": "An account with this email already exists. Sign in instead."})

    csrf = _sign_in(user, remember=bool(data.get("remember")))
    ctx["users"].touch_login(user["id"])
    log.info("New account created (id=%s)", user["id"])
    return jsonify(ok=True, user=_public(user), csrf=csrf), 201


@bp.post("/login")
def login():
    ctx = _ctx()
    cfg = ctx["config"]
    data = _json()
    email, password = _clean_email(data.get("email")), str(data.get("password") or "")
    if not email or not password:
        raise AuthError("Enter your email and password.", 400,
                        {k: "This field is required." for k, v in (("email", email), ("password", password)) if not v})

    _limit(f"login:{_client_ip()}", "login_ip")

    # Block repeated failures per email, whether or not the account exists, so nothing is revealed.
    fail_key = f"fail:{email}"
    max_fail, window = cfg.RATE_LIMITS["login_fail_email"]
    if ctx["limiter"].count(fail_key, window) >= max_fail:
        minutes = max(1, ctx["limiter"].retry_after(fail_key, window) // 60 + 1)
        raise AuthError(f"Too many failed sign-ins. Wait about {minutes} minutes or reset your password.", 429,
                        retry_after=ctx["limiter"].retry_after(fail_key, window))

    user = ctx["users"].get_by_email(email)
    ok = check_password_hash(user["password_hash"] if user else _DUMMY_HASH, password) and user is not None
    if not ok:
        ctx["limiter"].add(fail_key)
        raise AuthError("Incorrect email or password.", 401)

    if not _active(user):  # checked after the password, so it reveals nothing to someone guessing
        raise AuthError("This account has been disabled. Contact the administrator.", 403)

    ctx["limiter"].clear(fail_key)
    ctx["users"].touch_login(user["id"])
    csrf = _sign_in(user, remember=bool(data.get("remember")))
    if (user.get("role") or "farmer") in (*ADMIN_ROLES, "expert") and _layer():
        _layer().audit.log(user, "auth.login", "user", user["id"], ip=_client_ip())
    return jsonify(ok=True, user=_public(user), csrf=csrf)


@bp.post("/logout")
def logout():
    session.clear()
    return jsonify(ok=True, csrf=_new_csrf())


@bp.post("/forgot")
def forgot():
    """Always answers the same way, so the response never reveals which emails have accounts."""
    ctx = _ctx()
    cfg = ctx["config"]
    _limit(f"forgot:{_client_ip()}", "forgot_ip")
    email = _clean_email(_json().get("email"))
    if not EMAIL_RE.match(email) or len(email) > 254:
        raise AuthError("Enter a valid email address.", 400, {"email": "Enter a valid email address."})

    response = {"ok": True, "message": f"If an account exists for {email}, a reset link is on its way. "
                                       f"It works for {cfg.RESET_TOKEN_MINUTES} minutes."}
    limit, window = cfg.RATE_LIMITS["forgot_email"]
    if not ctx["limiter"].hit(f"forgot-email:{email}", limit, window):
        return jsonify(response)  # silently stop mail-bombing a mailbox

    user = ctx["users"].get_by_email(email)
    if user:
        token = secrets.token_urlsafe(32)
        expires = (datetime.now(timezone.utc) + timedelta(minutes=cfg.RESET_TOKEN_MINUTES)).isoformat(timespec="seconds")
        ctx["users"].create_reset_token(user["id"], _hash_token(token), expires)
        base = (cfg.APP_BASE_URL or request.host_url).rstrip("/")
        link = f"{base}/reset-password?token={token}"
        ctx["mailer"].send_reset(user["email"], user["name"], link, cfg.RESET_TOKEN_MINUTES)
        if cfg.DEV_SHOW_RESET_LINK and not cfg.SMTP_HOST:
            response["dev_reset_link"] = link  # local demos only
    return jsonify(response)


@bp.get("/reset-check")
def reset_check():
    token = request.args.get("token", "")
    valid = bool(token) and _ctx()["users"].find_valid_reset(_hash_token(token)) is not None
    return jsonify(ok=True, valid=valid)


@bp.post("/reset")
def reset():
    ctx = _ctx()
    cfg = ctx["config"]
    _limit(f"reset:{_client_ip()}", "forgot_ip")
    data = _json()
    token, password = str(data.get("token") or ""), str(data.get("password") or "")

    record = ctx["users"].find_valid_reset(_hash_token(token)) if token else None
    if not record:
        raise AuthError("This reset link is invalid or has expired. Request a new one.", 400)
    user = ctx["users"].get(record["user_id"])

    errors: dict[str, str] = {}
    result = check_password(password, cfg.PASSWORD_MIN_LENGTH, email=user["email"], name=user["name"])
    if not result["valid"]:
        errors["password"] = describe_problems(result)
    elif check_password_hash(user["password_hash"], password):
        errors["password"] = "Choose a password you have not used before on this account."
    if "confirm" in data and data.get("confirm") != password:
        errors["confirm"] = "The passwords do not match."
    if errors:
        raise AuthError("Fix the highlighted fields.", 400, errors)

    ctx["users"].finish_reset(user["id"], generate_password_hash(password))
    ctx["limiter"].clear(f"fail:{user['email']}")
    session.clear()
    log.info("Password reset completed (user id=%s)", user["id"])
    return jsonify(ok=True, message="Your password has been changed. Sign in with the new password.", csrf=_new_csrf())


# ---------------------------------------------------------------------- app wiring
def init_auth(app, config, users, mailer, limiter) -> None:
    app.extensions["auth"] = {"config": config, "users": users, "mailer": mailer, "limiter": limiter}
    app.permanent_session_lifetime = timedelta(days=config.SESSION_DAYS)
    app.config.update(
        SECRET_KEY=config.SECRET_KEY,
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=config.COOKIE_SECURE,
        SESSION_COOKIE_NAME="agri_session",
    )
    app.register_blueprint(bp)

    @app.before_request
    def load_user():
        g.user = None
        if request.endpoint == "static" or "uid" not in session:
            return
        user = users.get(session["uid"])
        if not user or user["token_version"] != session.get("ver") or not _active(user):
            session.clear()  # password changed elsewhere, or the account no longer exists
            g.session_ended = True
            return
        g.user = user

    @app.before_request
    def csrf_protect():
        if request.method in ("GET", "HEAD", "OPTIONS"):
            return None
        if g.get("session_ended"):  # tell the page to show the sign-in screen, not a generic CSRF error
            return jsonify(ok=False, error="Your session ended. Sign in again."), 401
        sent = request.headers.get("X-CSRF-Token", "")
        expected = session.get("csrf", "")
        if not expected or not hmac.compare_digest(expected, sent):
            return jsonify(ok=False, error="Your session expired. Refresh the page and try again."), 400
        return None

    @app.after_request
    def security_headers(resp):
        resp.headers.setdefault("X-Content-Type-Options", "nosniff")
        resp.headers.setdefault("X-Frame-Options", "DENY")
        resp.headers.setdefault("Referrer-Policy", "same-origin")
        resp.headers.setdefault("Permissions-Policy", "geolocation=(self), camera=(self)")
        resp.headers.setdefault(
            "Content-Security-Policy",
            "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
            "font-src https://fonts.gstatic.com; img-src 'self' data: blob:; connect-src 'self'; "
            "frame-ancestors 'none'; base-uri 'self'; form-action 'self'",
        )
        if request.path.startswith("/api/"):
            resp.headers["Cache-Control"] = "no-store"
        if config.COOKIE_SECURE:
            resp.headers.setdefault("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
        return resp

    @app.errorhandler(AuthError)
    def handle_auth_error(exc: AuthError):
        body = {"ok": False, "error": str(exc)}
        if exc.fields:
            body["fields"] = exc.fields
        if exc.retry_after:
            body["retry_after"] = exc.retry_after
        resp = jsonify(body)
        resp.status_code = exc.status
        if exc.retry_after:
            resp.headers["Retry-After"] = str(exc.retry_after)
        return resp
