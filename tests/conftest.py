import io
import itertools
import os
import sys
from pathlib import Path

import pytest
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from backend.app import create_app  # noqa: E402
from backend.config import Config  # noqa: E402

STRONG = "Tr0ub4dor&Maize"
_counter = itertools.count(1)


@pytest.fixture(scope="session")
def app(tmp_path_factory):
    db = tmp_path_factory.mktemp("db") / "test.db"

    class TestConfig(Config):
        DB_PATH = db
        # Never touch a real database from tests. Set TEST_DATABASE_URL (a THROWAWAY Postgres) to run on Postgres.
        DATABASE_URL = os.getenv("TEST_DATABASE_URL", "")
        MAX_CONTENT_LENGTH = 2 * 1024 * 1024
        SECRET_KEY = "test-secret-key"
        AUTH_REQUIRED = True
        DEV_SHOW_RESET_LINK = False
        SMTP_HOST = ""
        RATE_LIMITS = {   # generous, except the two limits that tests exercise on purpose
            "login_ip": (10_000, 600), "register_ip": (10_000, 3600), "forgot_ip": (10_000, 900),
            "forgot_email": (3, 3600), "login_fail_email": (5, 900),
        }

    return create_app(TestConfig)


def start_session(client):
    """Fetch a CSRF token and attach it to every later request from this client."""
    token = client.get("/api/auth/me").get_json()["csrf"]
    client.environ_base["HTTP_X_CSRF_TOKEN"] = token
    return token


def set_csrf(client, token):
    client.environ_base["HTTP_X_CSRF_TOKEN"] = token


def new_email():
    return f"farmer{next(_counter)}@example.com"


@pytest.fixture()
def anon(app):
    """A visitor who is not signed in (but has a CSRF token, like the real page)."""
    c = app.test_client()
    start_session(c)
    return c


@pytest.fixture()
def client(app):
    """A signed-in user. Most API tests use this."""
    c = app.test_client()
    start_session(c)
    r = c.post("/api/auth/register", json={"name": "Test Farmer", "email": new_email(), "password": STRONG})
    assert r.status_code == 201, r.get_json()
    set_csrf(c, r.get_json()["csrf"])
    return c


@pytest.fixture()
def services(app):
    return app.extensions["agri"]


@pytest.fixture()
def auth(app):
    return app.extensions["auth"]


def make_image(size=(320, 320), colour=(70, 130, 60), fmt="JPEG"):
    """A leaf-ish synthetic image with some texture so quality checks pass."""
    import random
    random.seed(1)
    img = Image.new("RGB", size, colour)
    px = img.load()
    for _ in range(4000):
        x, y = random.randrange(size[0]), random.randrange(size[1])
        px[x, y] = (random.randrange(60, 200), random.randrange(80, 200), random.randrange(20, 120))
    buf = io.BytesIO()
    img.save(buf, fmt)
    buf.seek(0)
    return buf


def raw_sql(app, query, params=()):
    """Run SQL against whichever database the app is using (SQLite or Postgres). Use ? placeholders."""
    users = app.extensions["agri"]["users"]
    if hasattr(users, "pool"):  # Postgres
        with users.pool.connection() as c:
            cur = c.execute(query.replace("?", "%s"), params)
            return cur.fetchall() if cur.description else []
    from backend.services.database import connect
    with connect(users.path) as c:
        cur = c.execute(query, params)
        return [dict(r) for r in cur.fetchall()] if cur.description else []
