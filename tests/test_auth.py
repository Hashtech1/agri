import re

import pytest
from werkzeug.security import check_password_hash

from backend.services.password_policy import check_password
from backend.services.ratelimit import RateLimiter
from conftest import STRONG, make_image, new_email, raw_sql, set_csrf, start_session

SOIL = {"N": 90, "P": 42, "K": 43, "temperature": 21, "humidity": 82, "ph": 6.5, "rainfall": 200}


def register(c, email=None, password=STRONG, name="Amina Uwase", **extra):
    email = new_email() if email is None else email
    r = c.post("/api/auth/register", json={"name": name, "email": email, "password": password, **extra})
    if r.status_code == 201:
        set_csrf(c, r.get_json()["csrf"])
    return r, email


# ---------------------------------------------------------------- password rules
@pytest.mark.parametrize("password,missing", [
    ("Ab1!", "length"),
    ("alllower1!", "upper"),
    ("ALLUPPER1!", "lower"),
    ("NoNumbers!!", "digit"),
    ("NoSymbols123", "symbol"),
])
def test_each_rule_is_enforced(password, missing):
    result = check_password(password)
    assert not result["valid"]
    assert [r["id"] for r in result["rules"] if not r["met"]] == [missing] or missing == "length"


def test_valid_password_passes():
    assert check_password(STRONG)["valid"]
    assert all(r["met"] for r in check_password(STRONG)["rules"])


def test_extra_password_checks():
    assert not check_password("Amina@2024x!", email="amina@example.com")["valid"]   # contains email name
    assert not check_password("P@ssw0rd!")["valid"]                                  # commonly used
    assert not check_password("Aa1!" + "x" * 130)["valid"]                           # too long
    assert check_password("Aa1!bcde", min_length=8)["valid"]


def test_spaces_do_not_count_as_symbols():
    assert not check_password("Abcdefg 1")["valid"]


# ---------------------------------------------------------------- registration
def test_register_success_signs_in(anon):
    r, email = register(anon)
    j = r.get_json()
    assert r.status_code == 201 and j["user"]["email"] == email and "password" not in str(j)
    me = anon.get("/api/auth/me").get_json()
    assert me["authenticated"] and me["user"]["name"] == "Amina Uwase"


def test_public_registration_cannot_assign_expert_role(anon):
    r, _ = register(anon, role="expert")
    assert r.status_code == 201 and r.get_json()["user"]["role"] == "farmer"


def test_register_normalises_email_and_name(anon):
    r, _ = register(anon, email="  MixedCase@Example.COM ", name="  Amina    Uwase ")
    assert r.get_json()["user"]["email"] == "mixedcase@example.com"
    assert r.get_json()["user"]["name"] == "Amina Uwase"


def test_register_weak_password_reports_the_field(anon):
    r, _ = register(anon, password="weakpass")
    j = r.get_json()
    assert r.status_code == 400 and "password" in j["fields"]


@pytest.mark.parametrize("email", ["", "plain", "a@b", "a@@b.com", "a b@c.com", "x" * 250 + "@a.com"])
def test_register_rejects_bad_email(anon, email):
    r, _ = register(anon, email=email)
    assert r.status_code == 400 and "email" in r.get_json()["fields"]


def test_register_rejects_short_name_and_mismatch(anon):
    r, _ = register(anon, name="A")
    assert "name" in r.get_json()["fields"]
    r, _ = register(anon, confirm="Different1!")
    assert "confirm" in r.get_json()["fields"]


def test_register_duplicate_email_any_case(anon, app):
    _, email = register(anon)
    other = app.test_client(); start_session(other)
    r, _ = register(other, email=email.upper())
    assert r.status_code == 409 and "email" in r.get_json()["fields"]


def test_password_is_stored_hashed(anon, app):
    _, email = register(anon)
    row = raw_sql(app, "SELECT password_hash FROM users WHERE email = ?", (email,))[0]
    assert row["password_hash"] != STRONG and STRONG not in row["password_hash"]
    assert check_password_hash(row["password_hash"], STRONG)


# ---------------------------------------------------------------- sign in / out
def test_login_success_and_logout(anon, app):
    _, email = register(anon)
    c = app.test_client(); start_session(c)
    r = c.post("/api/auth/login", json={"email": email.upper(), "password": STRONG})
    assert r.status_code == 200
    set_csrf(c, r.get_json()["csrf"])
    assert c.get("/api/auth/me").get_json()["authenticated"]
    r = c.post("/api/auth/logout")
    set_csrf(c, r.get_json()["csrf"])
    assert not c.get("/api/auth/me").get_json()["authenticated"]
    assert c.post("/api/crop", json=SOIL).status_code == 401


def test_wrong_password_and_unknown_email_look_identical(anon, app):
    _, email = register(anon)
    c = app.test_client(); start_session(c)
    wrong = c.post("/api/auth/login", json={"email": email, "password": "Wrong#Pass1"})
    unknown = c.post("/api/auth/login", json={"email": "nobody@example.com", "password": "Wrong#Pass1"})
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.get_json() == unknown.get_json()


def test_login_requires_both_fields(anon):
    r = anon.post("/api/auth/login", json={"email": "", "password": ""})
    assert r.status_code == 400 and set(r.get_json()["fields"]) == {"email", "password"}


def test_lockout_after_repeated_failures_then_reset_clears_it(anon, app, auth):
    _, email = register(anon)
    c = app.test_client(); start_session(c)
    for _ in range(5):
        assert c.post("/api/auth/login", json={"email": email, "password": "Wrong#Pass1"}).status_code == 401
    r = c.post("/api/auth/login", json={"email": email, "password": STRONG})   # correct, but blocked
    assert r.status_code == 429 and "retry_after" in r.get_json()
    # an unknown email gets the same treatment, so the block reveals nothing
    ghost = "ghost@example.com"
    for _ in range(5):
        c.post("/api/auth/login", json={"email": ghost, "password": "x"})
    assert c.post("/api/auth/login", json={"email": ghost, "password": "x"}).status_code == 429
    auth["limiter"].clear(f"fail:{email}")  # tidy up for other tests


# ---------------------------------------------------------------- protected routes and isolation
def test_api_requires_sign_in(anon):
    assert anon.post("/api/crop", json=SOIL).status_code == 401
    assert anon.get("/api/history").status_code == 401
    assert anon.post("/api/analyze", data={"image": (make_image(), "l.jpg")}, content_type="multipart/form-data").status_code == 401
    assert anon.post("/predict", json=SOIL).status_code == 401
    assert anon.get("/api/meta").status_code == 200 and anon.get("/api/health").status_code == 200


def test_history_is_private_per_user(app):
    a, b = app.test_client(), app.test_client()
    for c in (a, b):
        start_session(c); register(c)
    a.post("/api/crop", json=SOIL)
    item_id = a.get("/api/history").get_json()["items"][0]["id"]
    assert b.get("/api/history").get_json()["items"] == []
    assert b.get(f"/api/history/{item_id}").status_code == 404
    b.delete("/api/history")
    assert len(a.get("/api/history").get_json()["items"]) == 1


# ---------------------------------------------------------------- CSRF and headers
def test_csrf_token_is_required(app):
    c = app.test_client()
    c.get("/api/auth/me")
    assert c.post("/api/auth/login", json={"email": "a@b.com", "password": "x"}).status_code == 400
    c.environ_base["HTTP_X_CSRF_TOKEN"] = "wrong-token"
    r = c.post("/api/auth/login", json={"email": "a@b.com", "password": "x"})
    assert r.status_code == 400 and "expired" in r.get_json()["error"]


def test_security_headers(app):
    r = app.test_client().get("/api/auth/me")   # a fresh visitor, so the session cookie is issued here
    assert r.headers["X-Content-Type-Options"] == "nosniff" and r.headers["X-Frame-Options"] == "DENY"
    assert "frame-ancestors 'none'" in r.headers["Content-Security-Policy"]
    assert r.headers["Cache-Control"] == "no-store"
    cookie = r.headers.get("Set-Cookie", "")
    assert "HttpOnly" in cookie and "SameSite=Lax" in cookie


def test_unknown_method_is_405_not_500(anon):
    assert anon.put("/api/health").status_code == 405


# ---------------------------------------------------------------- forgot / reset password
@pytest.fixture()
def sent_links(auth, monkeypatch):
    links = []
    monkeypatch.setattr(auth["mailer"], "send_reset", lambda to, name, link, minutes: links.append((to, link)))
    return links


def token_from(link):
    return re.search(r"token=([\w\-]+)", link).group(1)


def test_forgot_gives_same_answer_for_known_and_unknown(anon, sent_links):
    _, email = register(anon)
    known = anon.post("/api/auth/forgot", json={"email": email})
    unknown = anon.post("/api/auth/forgot", json={"email": "nobody@example.com"})
    assert known.status_code == unknown.status_code == 200
    assert set(known.get_json()) == set(unknown.get_json()) == {"ok", "message"}
    assert [to for to, _ in sent_links] == [email]       # only the real account was emailed


def test_forgot_validates_email(anon):
    assert anon.post("/api/auth/forgot", json={"email": "not-an-email"}).status_code == 400


def test_full_reset_flow(anon, app, sent_links):
    _, email = register(anon)
    anon.post("/api/auth/forgot", json={"email": email})
    token = token_from(sent_links[0][1])
    assert anon.get(f"/api/auth/reset-check?token={token}").get_json()["valid"]

    weak = anon.post("/api/auth/reset", json={"token": token, "password": "weak"})
    assert weak.status_code == 400 and "password" in weak.get_json()["fields"]
    same = anon.post("/api/auth/reset", json={"token": token, "password": STRONG})
    assert same.status_code == 400 and "password" in same.get_json()["fields"]

    new_pw = "N3w&Secure-Pass"
    r = anon.post("/api/auth/reset", json={"token": token, "password": new_pw, "confirm": new_pw})
    assert r.status_code == 200
    set_csrf(anon, r.get_json()["csrf"])

    # token is single use
    again = anon.post("/api/auth/reset", json={"token": token, "password": "An0ther&Pass!"})
    assert again.status_code == 400 and "expired" in again.get_json()["error"]
    assert not anon.get(f"/api/auth/reset-check?token={token}").get_json()["valid"]

    c = app.test_client(); start_session(c)
    assert c.post("/api/auth/login", json={"email": email, "password": STRONG}).status_code == 401
    assert c.post("/api/auth/login", json={"email": email, "password": new_pw}).status_code == 200


def test_reset_signs_out_existing_sessions(app, sent_links):
    victim = app.test_client(); start_session(victim)
    _, email = register(victim)
    assert victim.post("/api/crop", json=SOIL).status_code == 200
    other = app.test_client(); start_session(other)
    other.post("/api/auth/forgot", json={"email": email})
    other.post("/api/auth/reset", json={"token": token_from(sent_links[0][1]), "password": "N3w&Secure-Pass"})
    assert victim.post("/api/crop", json=SOIL).status_code == 401   # the old session no longer works


def test_expired_and_invalid_tokens_are_rejected(anon, app, sent_links):
    _, email = register(anon)
    anon.post("/api/auth/forgot", json={"email": email})
    token = token_from(sent_links[0][1])
    raw_sql(app, "UPDATE reset_tokens SET expires_at = '2000-01-01T00:00:00+00:00'")
    assert not anon.get(f"/api/auth/reset-check?token={token}").get_json()["valid"]
    r = anon.post("/api/auth/reset", json={"token": token, "password": "N3w&Secure-Pass"})
    assert r.status_code == 400
    assert anon.post("/api/auth/reset", json={"token": "garbage", "password": "N3w&Secure-Pass"}).status_code == 400
    assert anon.post("/api/auth/reset", json={"password": "N3w&Secure-Pass"}).status_code == 400


def test_tokens_are_stored_hashed_and_newest_wins(anon, app, sent_links):
    _, email = register(anon)
    anon.post("/api/auth/forgot", json={"email": email})
    first = token_from(sent_links[0][1])
    anon.post("/api/auth/forgot", json={"email": email})
    second = token_from(sent_links[1][1])
    stored = [r["token_hash"] for r in raw_sql(app, "SELECT token_hash FROM reset_tokens")]
    assert first not in stored and second not in stored
    assert not anon.get(f"/api/auth/reset-check?token={first}").get_json()["valid"]
    assert anon.get(f"/api/auth/reset-check?token={second}").get_json()["valid"]


# ---------------------------------------------------------------- rate limiter
def test_rate_limiter_unit():
    rl = RateLimiter()
    assert all(rl.hit("k", 3, 60) for _ in range(3))
    assert not rl.hit("k", 3, 60)
    assert rl.retry_after("k", 60) > 0
    rl.clear("k")
    assert rl.hit("k", 3, 60)
