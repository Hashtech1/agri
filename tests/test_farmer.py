"""Farmer portal: pages, profile, farms, crops, activities, growth, harvests, notifications, reports."""
from datetime import date, timedelta

import pytest

from conftest import STRONG, new_email, raw_sql, set_csrf, start_session

TODAY = date.today()


def d(days=0):
    return (TODAY + timedelta(days=days)).isoformat()


def make_client(app):
    c = app.test_client()
    start_session(c)
    r = c.post("/api/auth/register", json={"name": "Second Farmer", "email": new_email(), "password": STRONG})
    set_csrf(c, r.get_json()["csrf"])
    return c


@pytest.fixture()
def farm(client):
    r = client.post("/api/farmer/farms", json={"name": "Hillside", "district": "Musanze", "size_ha": 2.5, "soil_type": "loam"})
    assert r.status_code == 201, r.get_json()
    return r.get_json()["item"]


@pytest.fixture()
def crop(client, farm):
    r = client.post("/api/farmer/crops", json={"farm_id": farm["id"], "crop": "Maize", "planting_date": d(-30),
                                                "expected_harvest_date": d(60), "area_ha": 1})
    assert r.status_code == 201, r.get_json()
    return r.get_json()["item"]


# ------------------------------------------------------------------ pages and access
def test_portal_pages(anon):
    page = anon.get("/farmer")
    assert page.status_code == 200 and b"Farmer Portal" in page.data
    assert anon.get("/farmer/reset?token=abc").status_code == 200
    r = anon.get("/reset-password?token=abc123")
    assert r.status_code == 200 and b'data-auth="reset"' in r.data and b"/static/auth.js" in r.data


@pytest.mark.parametrize("path", ["farms", "crops", "activities", "growth", "harvests", "dashboard",
                                  "notifications", "profile", "reports/summary"])
def test_farmer_api_needs_sign_in(anon, path):
    assert anon.get(f"/api/farmer/{path}").status_code == 401


def test_farmer_writes_need_csrf(client, farm):
    client.environ_base.pop("HTTP_X_CSRF_TOKEN")
    assert client.post("/api/farmer/farms", json={"name": "X"}).status_code == 400
    assert client.delete(f"/api/farmer/farms/{farm['id']}").status_code == 400


# ------------------------------------------------------------------ profile
def test_profile(client):
    assert client.get("/api/farmer/profile").get_json()["profile"]["language"] == "en"
    r = client.put("/api/farmer/profile", json={"phone": "+250 788 123 456", "district": "Musanze", "language": "rw"})
    assert r.status_code == 200
    p = client.get("/api/farmer/profile").get_json()["profile"]
    assert p["phone"] == "+250 788 123 456" and p["district"] == "Musanze" and p["language"] == "rw"
    bad = client.put("/api/farmer/profile", json={"phone": "abc", "language": "xx"})
    assert bad.status_code == 400 and {"phone", "language"} <= set(bad.get_json()["fields"])


# ------------------------------------------------------------------ farms
def test_farm_crud_and_validation(client, farm):
    assert farm["name"] == "Hillside" and farm["crop_count"] == 0
    assert client.get("/api/farmer/farms").get_json()["items"][0]["id"] == farm["id"]
    r = client.put(f"/api/farmer/farms/{farm['id']}", json={"name": "Hillside North", "size_ha": 3})
    assert r.get_json()["item"]["name"] == "Hillside North" and r.get_json()["item"]["district"] == "Musanze"
    bad = client.post("/api/farmer/farms", json={"name": "", "size_ha": -1, "soil_type": "mud"})
    assert bad.status_code == 400 and {"name", "size_ha", "soil_type"} <= set(bad.get_json()["fields"])
    assert client.delete(f"/api/farmer/farms/{farm['id']}").status_code == 200
    assert client.delete(f"/api/farmer/farms/{farm['id']}").status_code == 404


def test_farmers_cannot_see_or_change_each_others_data(app, client, farm, crop):
    other = make_client(app)
    assert other.get("/api/farmer/farms").get_json()["items"] == []
    assert other.put(f"/api/farmer/farms/{farm['id']}", json={"name": "Stolen"}).status_code == 404
    assert other.delete(f"/api/farmer/crops/{crop['id']}").status_code == 404
    r = other.post("/api/farmer/crops", json={"farm_id": farm["id"], "crop": "Beans", "planting_date": d()})
    assert r.status_code == 400 and "farm_id" in r.get_json()["fields"]
    assert client.get("/api/farmer/farms").get_json()["items"][0]["name"] == "Hillside"


# ------------------------------------------------------------------ crops
def test_crops(client, farm, crop):
    assert crop["farm_name"] == "Hillside" and crop["status"] == "growing"
    assert client.get("/api/farmer/farms").get_json()["items"][0]["crop_count"] == 1
    bad = client.post("/api/farmer/crops", json={"farm_id": farm["id"], "crop": "Beans", "planting_date": d(10),
                                                  "expected_harvest_date": d(1)})
    assert bad.status_code == 400 and "expected_harvest_date" in bad.get_json()["fields"]
    assert client.post("/api/farmer/crops", json={"farm_id": farm["id"], "crop": "Beans",
                                                   "planting_date": "31/12/2025"}).status_code == 400
    assert len(client.get(f"/api/farmer/crops?status=harvested").get_json()["items"]) == 0
    client.delete(f"/api/farmer/farms/{farm['id']}")  # removing a farm removes its crops
    assert client.get("/api/farmer/crops").get_json()["items"] == []


# ------------------------------------------------------------------ activities, growth, harvests
def test_activities(client, farm, crop):
    r = client.post("/api/farmer/activities", json={"farm_id": farm["id"], "planting_id": crop["id"],
                                                     "type": "weeding", "title": "Weed the maize", "due_date": d(1)})
    assert r.status_code == 201
    item = r.get_json()["item"]
    assert item["crop"] == "Maize" and item["done_at"] is None
    assert client.post(f"/api/farmer/activities/{item['id']}/done", json={"done": True}).get_json()["item"]["done_at"]
    assert len(client.get("/api/farmer/activities?state=done").get_json()["items"]) == 1
    assert client.get("/api/farmer/activities?state=open").get_json()["items"] == []
    client.post(f"/api/farmer/activities/{item['id']}/done", json={"done": False})
    assert len(client.get("/api/farmer/activities?state=open").get_json()["items"]) == 1
    second = client.post("/api/farmer/farms", json={"name": "Valley"}).get_json()["item"]
    mismatch = client.post("/api/farmer/activities", json={"farm_id": second["id"], "planting_id": crop["id"],
                                                            "type": "watering", "title": "x", "due_date": d()})
    assert mismatch.status_code == 400 and "planting_id" in mismatch.get_json()["fields"]


def test_growth_records(client, crop):
    r = client.post("/api/farmer/growth", json={"planting_id": crop["id"], "recorded_on": d(), "stage": "vegetative",
                                                 "height_cm": 45.5, "health": "good"})
    assert r.status_code == 201 and r.get_json()["item"]["crop"] == "Maize"
    assert client.post("/api/farmer/growth", json={"planting_id": crop["id"], "recorded_on": d(), "stage": "huge"}).status_code == 400
    assert len(client.get(f"/api/farmer/growth?planting_id={crop['id']}").get_json()["items"]) == 1


def test_harvest_report_and_export(client, farm, crop):
    r = client.post("/api/farmer/harvests", json={"planting_id": crop["id"], "harvested_on": d(), "quantity_kg": 400,
                                                   "price_per_kg": 300, "quality": "good", "mark_harvested": True})
    assert r.status_code == 201 and r.get_json()["item"]["revenue"] == 120000
    assert client.get("/api/farmer/crops").get_json()["items"][0]["status"] == "harvested"
    assert client.post("/api/farmer/harvests", json={"planting_id": crop["id"], "harvested_on": d(), "quantity_kg": -5}).status_code == 400

    rep = client.get(f"/api/farmer/reports/summary?year={TODAY.year}").get_json()
    assert rep["totals"]["quantity_kg"] == 400 and rep["totals"]["revenue"] == 120000
    assert rep["harvests"][0]["crop"] == "Maize"
    assert client.get("/api/farmer/reports/summary?year=1800").status_code == 400

    client.post("/api/farmer/farms", json={"name": "=HYPERLINK(\"http://evil\")"})
    csv_text = client.get("/api/farmer/reports/export?type=farms").data.decode("utf-8")
    assert "'=HYPERLINK" in csv_text and ",=HYPERLINK" not in csv_text
    assert "Maize" in client.get("/api/farmer/reports/export?type=harvests").data.decode("utf-8")
    assert client.get("/api/farmer/reports/export?type=users").status_code == 400


# ------------------------------------------------------------------ dashboard + notifications
def test_dashboard_tips_and_notifications(client, farm, crop):
    client.post("/api/farmer/activities", json={"farm_id": farm["id"], "type": "watering", "title": "Water the beds", "due_date": d(-3)})
    client.post("/api/farmer/activities", json={"farm_id": farm["id"], "type": "spraying", "title": "Spray", "due_date": d(1)})
    dash = client.get("/api/farmer/dashboard").get_json()
    assert dash["stats"]["farms"] == 1 and dash["stats"]["active_crops"] == 1
    assert dash["stats"]["overdue_tasks"] == 1 and dash["stats"]["open_tasks"] == 2
    assert dash["stats"]["area_ha"] == 2.5
    assert any("overdue" in t["text"] for t in dash["tips"])
    assert any(p["crop"] == "Maize" for p in dash["needs_growth"])  # planted 30 days ago, never recorded

    first = client.get("/api/farmer/notifications").get_json()
    assert first["unread"] == 2
    again = client.get("/api/farmer/notifications").get_json()
    assert len(again["items"]) == 2  # reminders are not duplicated
    client.post(f"/api/farmer/notifications/{first['items'][0]['id']}/read")
    assert client.get("/api/farmer/notifications").get_json()["unread"] == 1
    client.post("/api/farmer/notifications/read-all")
    assert client.get("/api/farmer/notifications").get_json()["unread"] == 0


def test_new_farmer_gets_a_getting_started_tip(client):
    dash = client.get("/api/farmer/dashboard").get_json()
    assert dash["stats"]["farms"] == 0 and "registering your farm" in dash["tips"][0]["text"]


def test_deleting_the_account_removes_farm_data(app, client, farm, crop):
    uid = raw_sql(app, "SELECT id FROM users ORDER BY id DESC LIMIT 1")[0]["id"]
    raw_sql(app, "DELETE FROM users WHERE id = ?", (uid,))
    assert raw_sql(app, "SELECT COUNT(*) AS n FROM farms WHERE user_id = ?", (uid,))[0]["n"] == 0
    assert raw_sql(app, "SELECT COUNT(*) AS n FROM plantings WHERE user_id = ?", (uid,))[0]["n"] == 0
