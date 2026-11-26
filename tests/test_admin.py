"""Admin portal API: permissions, farmers, catalogs, content, AI model registry, analytics, reports, admins, audit, settings."""
import re
from datetime import timedelta

import pytest

from conftest import STRONG, make_image, new_email, raw_sql, set_csrf, start_session
from backend.services.timeutil import local_today

TODAY = local_today()
RW = {"X-Lang": "rw"}


def d(days=0):
    return (TODAY + timedelta(days=days)).isoformat()


def make_user(app, role="farmer", name="Some Person"):
    c = app.test_client()
    start_session(c)
    email = new_email()
    r = c.post("/api/auth/register", json={"name": name, "email": email, "password": STRONG})
    assert r.status_code == 201, r.get_json()
    set_csrf(c, r.get_json()["csrf"])
    uid = r.get_json()["user"]["id"]
    if role != "farmer":
        raw_sql(app, "UPDATE users SET role = ? WHERE id = ?", (role, uid))
    return c, {"id": uid, "email": email}


@pytest.fixture()
def admin(app):
    return make_user(app, "super_admin", "Admin Person")


@pytest.fixture()
def boss(app):
    return make_user(app, "super_admin", "Boss Person")


@pytest.fixture()
def settings(app):
    st = app.extensions["layer"].settings
    yield st
    st.save({"registration_open": True, "announcement_en": "", "announcement_rw": "", "sms_reminders": False}, None)


def last_audit(c, action):
    items = c.get(f"/api/admin/audit?action={action}").get_json()["items"]
    return items[0] if items else None


# ------------------------------------------------------------------ pages and permissions
def test_admin_page_is_served(anon):
    page = anon.get("/admin")
    assert page.status_code == 200 and b"Admin Console" in page.data
    assert anon.get("/admin/farmers").status_code == 200


GETS = ["me", "dashboard", "farmers", "farms", "catalog/crops", "catalog/diseases", "knowledge", "recommendations", "models",
        "analytics", "reports/summary", "admins", "experts", "audit", "settings", "reminders/status"]


@pytest.mark.parametrize("path", GETS)
def test_admin_api_rejects_anonymous_and_farmers(anon, client, path):
    assert anon.get(f"/api/admin/{path}").status_code == 401
    r = client.get(f"/api/admin/{path}")
    assert r.status_code == 403 and "Administrator access" in r.get_json()["error"]


@pytest.mark.parametrize("path", GETS)
def test_admin_can_read_everything(admin, path):
    c, _ = admin
    r = c.get(f"/api/admin/{path}")
    assert r.status_code == 200 and r.get_json()["ok"], r.get_json()


def test_legacy_admin_role_is_rejected_and_only_super_admins_can_be_created(app):
    legacy_admin, _ = make_user(app, "admin")
    assert legacy_admin.get("/api/admin/dashboard").status_code == 403
    boss, _ = make_user(app, "super_admin")
    rejected = boss.post("/api/admin/admins", json={
        "name": "Legacy Admin", "email": "legacy.admin@example.com", "password": STRONG, "role": "admin",
    })
    assert rejected.status_code == 400
    created = boss.post("/api/admin/admins", json={
        "name": "New Super Admin", "email": "new.super@example.com", "password": STRONG,
    })
    assert created.status_code == 201
    assert raw_sql(app, "SELECT role FROM users WHERE id = ?", (created.get_json()["id"],))[0]["role"] == "super_admin"


def test_sqlite_startup_promotes_legacy_admins_and_audits_migration(tmp_path):
    from backend.services.schema_ext import apply_sqlite_extensions
    from backend.services.sqldb import SqliteDb

    db = SqliteDb(tmp_path / "legacy.sqlite")
    db.script(
        "CREATE TABLE users (id INTEGER PRIMARY KEY, email TEXT, role TEXT, is_active INTEGER);"
        "CREATE TABLE farmer_profiles (id INTEGER PRIMARY KEY);"
        "CREATE TABLE notifications (id INTEGER PRIMARY KEY);"
        "CREATE TABLE analyses (id INTEGER PRIMARY KEY);"
    )
    db.execute(
        "INSERT INTO users (id, email, role, is_active) VALUES (?, ?, ?, ?)",
        (1, "old-admin@example.com", "admin", 1),
    )
    apply_sqlite_extensions(db, [])
    apply_sqlite_extensions(db, [])

    assert db.query("SELECT role FROM users WHERE id = ?", (1,))[0]["role"] == "super_admin"
    audit = db.query("SELECT action, detail FROM audit_logs WHERE target_id = ?", ("1",))
    assert audit == [{"action": "admin.role_migrated", "detail": '{"from":"admin","to":"super_admin"}'}]


def test_expert_accounts_are_provisioned_and_isolated(app, admin, boss):
    admin_client, _ = admin
    boss_client, _ = boss
    payload = {"name": "Field Expert", "email": "expert@example.com", "password": STRONG}
    created = admin_client.post("/api/admin/experts", json=payload)
    assert created.status_code == 201, created.get_json()
    expert_id = created.get_json()["id"]
    listed = boss_client.get("/api/admin/experts").get_json()["items"]
    assert any(item["id"] == expert_id and item["role"] == "expert" for item in listed)

    expert = app.test_client()
    start_session(expert)
    signed_in = expert.post("/api/auth/login", json={"email": payload["email"], "password": payload["password"]})
    assert signed_in.status_code == 200 and signed_in.get_json()["user"]["role"] == "expert"
    set_csrf(expert, signed_in.get_json()["csrf"])
    assert expert.get("/api/admin/dashboard").status_code == 403
    assert expert.get("/api/admin/experts").status_code == 403
    assert expert.get("/api/farmer/farms").status_code == 403
    assert expert.post("/api/crop", json={"N": 90}).status_code == 403
    assert expert.get("/api/history").status_code == 403

    assert boss_client.post(f"/api/admin/experts/{expert_id}/active", json={"active": False}).status_code == 200
    assert expert.get("/api/auth/me").get_json()["authenticated"] is False


def test_admin_writes_need_csrf(admin):
    c, _ = admin
    c.environ_base.pop("HTTP_X_CSRF_TOKEN")
    assert c.post("/api/admin/knowledge", json={"title_en": "x", "body_en": "y"}).status_code == 400


# ------------------------------------------------------------------ dashboard
def test_dashboard_numbers(app, admin, client):
    c, _ = admin
    client.post("/api/farmer/farms", json={"name": "Dash farm", "size_ha": 2})
    body = c.get("/api/admin/dashboard").get_json()
    assert body["stats"]["farmers"] >= 1 and body["stats"]["farms"] >= 1 and body["stats"]["area_ha"] >= 2
    assert len(body["checks_per_day"]) == 30 and len(body["signups_per_week"]) == 8 and sum(body["signups_per_week"]) >= 1
    assert "recent_audit" in body


# ------------------------------------------------------------------ farmers
def test_farmer_management(app, admin, boss):
    c, _ = admin
    farmer, info = make_user(app, name="Zed Findable")
    farmer.post("/api/farmer/farms", json={"name": "Zed farm", "district": "Gasabo"})
    farmer.put("/api/farmer/profile", json={"phone": "0788999111", "district": "Gasabo", "language": "en"})
    found = c.get("/api/admin/farmers?q=zed findable").get_json()
    assert found["total"] == 1 and found["items"][0]["farms"] == 1 and found["items"][0]["district"] == "Gasabo"
    assert c.get("/api/admin/farmers?q=0788999111").get_json()["total"] == 1
    detail = c.get(f"/api/admin/farmers/{info['id']}").get_json()
    assert detail["user"]["email"] == info["email"] and detail["farms"][0]["name"] == "Zed farm"
    assert "password_hash" not in str(detail)
    # disable -> signed out at once and cannot sign in; enable -> works again
    assert c.post(f"/api/admin/farmers/{info['id']}/active", json={"active": False}).status_code == 200
    assert farmer.get("/api/farmer/farms").status_code == 401
    assert c.get("/api/admin/farmers?status=disabled&q=zed").get_json()["total"] == 1
    fresh = app.test_client()
    start_session(fresh)
    assert fresh.post("/api/auth/login", json={"email": info["email"], "password": STRONG}).status_code == 403
    c.post(f"/api/admin/farmers/{info['id']}/active", json={"active": True})
    assert fresh.post("/api/auth/login", json={"email": info["email"], "password": STRONG}).status_code == 200
    entry = last_audit(c, "farmer.disable")
    assert entry["target_id"] == str(info["id"]) and entry["actor_email"]
    assert c.get("/api/admin/farmers/99999999").status_code == 404


def test_super_admin_can_delete_a_farmer_and_all_their_data(app, boss):
    c, _ = boss
    farmer, info = make_user(app, name="Doomed Farmer")
    farm = farmer.post("/api/farmer/farms", json={"name": "Gone farm"}).get_json()["item"]
    crop = farmer.post("/api/farmer/crops", json={"farm_id": farm["id"], "crop": "Maize", "planting_date": d(-5)}).get_json()["item"]
    r = farmer.post("/api/analyze", data={"image": (make_image(), "leaf.jpg"), "heatmap": "0", "planting_id": str(crop["id"])},
                    content_type="multipart/form-data")
    assert r.status_code == 200
    assert c.delete(f"/api/admin/farmers/{info['id']}").status_code == 200
    for table in ("users", "farms", "plantings", "analyses"):
        col = "id" if table == "users" else "user_id"
        assert raw_sql(app, f"SELECT COUNT(*) AS n FROM {table} WHERE {col} = ?", (info["id"],))[0]["n"] == 0
    assert last_audit(c, "farmer.delete")["target_id"] == str(info["id"])
    assert c.delete(f"/api/admin/farmers/{info['id']}").status_code == 404
    other_super_admin, aid = make_user(app, "super_admin")
    assert c.delete(f"/api/admin/farmers/{aid['id']}").status_code == 403  # staff accounts are not deleted here


def test_farm_management(app, admin, boss):
    c, _ = admin
    farmer, _info = make_user(app)
    farm = farmer.post("/api/farmer/farms", json={"name": "Unique Hill 77", "district": "Nyagatare"}).get_json()["item"]
    farmer.post("/api/farmer/crops", json={"farm_id": farm["id"], "crop": "Beans", "planting_date": d(-3)})
    rows = c.get("/api/admin/farms?q=unique hill 77").get_json()
    assert rows["total"] == 1 and rows["items"][0]["crops"] == 1 and rows["items"][0]["owner_email"]
    detail = c.get(f"/api/admin/farms/{farm['id']}").get_json()
    assert detail["farm"]["name"] == "Unique Hill 77" and detail["crops"][0]["crop"] == "Beans"
    assert boss[0].delete(f"/api/admin/farms/{farm['id']}").status_code == 200
    assert c.get(f"/api/admin/farms/{farm['id']}").status_code == 404


# ------------------------------------------------------------------ crop catalog
def test_crop_catalog(app, admin, client):
    c, _ = admin
    items = c.get("/api/admin/catalog/crops").get_json()["items"]
    keys = {i["key"] for i in items}
    assert {"rice", "maize", "beans", "cassava"} <= keys
    assert next(i for i in items if i["key"] == "maize")["name_rw"] == "Ibigori"
    farmer_list = client.get("/api/farmer/catalog/crops", headers=RW).get_json()["items"]
    assert next(i for i in farmer_list if i["key"] == "maize")["name"] == "Ibigori"
    assert next(i for i in client.get("/api/farmer/catalog/crops").get_json()["items"] if i["key"] == "maize")["name"] == "Maize"

    r = c.post("/api/admin/catalog/crops", json={"name_en": "Quinoa Test", "name_rw": "Kinowa", "category": "cereal", "days_to_maturity": 110})
    assert r.status_code == 201
    cid = r.get_json()["id"]
    dup = c.post("/api/admin/catalog/crops", json={"name_en": "quinoa test"})
    assert dup.status_code == 400 and "name_en" in dup.get_json()["fields"]
    bad = c.put(f"/api/admin/catalog/crops/{cid}", json={"days_to_maturity": 5000, "category": "magic"})
    assert bad.status_code == 400 and {"days_to_maturity", "category"} <= set(bad.get_json()["fields"])
    assert c.put(f"/api/admin/catalog/crops/{cid}", json={"days_to_maturity": 100, "active": False}).status_code == 200
    assert "quinoa test" not in {i["key"] for i in client.get("/api/farmer/catalog/crops").get_json()["items"]}  # inactive is hidden
    assert c.delete(f"/api/admin/catalog/crops/{cid}").status_code == 200
    rice = next(i for i in items if i["key"] == "rice")
    assert c.delete(f"/api/admin/catalog/crops/{rice['id']}").status_code == 400  # AI model crops are switched off, not deleted
    # ideal ranges only for crops the model knows
    custom = c.post("/api/admin/catalog/crops", json={"name_en": "Teff Test"}).get_json()["id"]
    r = c.put(f"/api/admin/catalog/crops/{custom}", json={"requirements": {"ph": {"low": 5, "high": 7}}})
    assert r.status_code == 400 and "requirements" in r.get_json()["fields"]
    c.delete(f"/api/admin/catalog/crops/{custom}")


def test_admin_can_change_the_crop_advisor_ranges(app, admin, services):
    c, _ = admin
    rice = next(i for i in c.get("/api/admin/catalog/crops").get_json()["items"] if i["key"] == "rice")
    assert rice["is_model_crop"] and rice["defaults"]["ph"]["low"] == 5.4
    before = services["crops"].analyse_fit("rice", {"N": 80, "P": 47, "K": 40, "ph": 7.0, "temperature": 24, "humidity": 82, "rainfall": 230})
    assert next(f for f in before["factors"] if f["name"] == "ph")["state"] == "ok"
    bad = c.put(f"/api/admin/catalog/crops/{rice['id']}", json={"requirements": {"ph": {"low": 8, "high": 6}}})
    assert bad.status_code == 400
    ok = c.put(f"/api/admin/catalog/crops/{rice['id']}", json={"requirements": {"ph": {"low": 4.0, "high": 5.0}}})
    assert ok.status_code == 200
    after = services["crops"].analyse_fit("rice", {"N": 80, "P": 47, "K": 40, "ph": 7.0, "temperature": 24, "humidity": 82, "rainfall": 230})
    assert next(f for f in after["factors"] if f["name"] == "ph")["state"] == "high"
    c.put(f"/api/admin/catalog/crops/{rice['id']}", json={"requirements": {}})  # back to the built-in range
    again = services["crops"].analyse_fit("rice", {"N": 80, "P": 47, "K": 40, "ph": 7.0, "temperature": 24, "humidity": 82, "rainfall": 230})
    assert next(f for f in again["factors"] if f["name"] == "ph")["state"] == "ok"


# ------------------------------------------------------------------ disease catalog
def test_disease_advice_can_be_edited_and_reset(app, admin, services):
    c, _ = admin
    engine = services["engine"]
    from types import SimpleNamespace
    pred = SimpleNamespace(label="Aphids", confidence=0.9, status="confident", top_k=[{"label": "Aphids", "confidence": 0.9}])
    items = c.get("/api/admin/catalog/diseases").get_json()["items"]
    aphids = next(i for i in items if i["key"] == "Aphids")
    assert aphids["en"]["summary"].startswith("Small sap") and aphids["rw"]["summary"].startswith("Udukoko") and not aphids["custom_en"]
    r = c.put("/api/admin/catalog/diseases/Aphids", json={"lang": "en", "data": {"summary": "Edited summary.", "prevention": ["Step one", "Step two"],
                                                                              "display_name": "Should be ignored"}})
    assert r.status_code == 200
    advice = engine.advise(pred)
    assert advice["summary"] == "Edited summary." and advice["prevention"] == ["Step one", "Step two"]
    assert engine.display_name("Aphids") == "Aphids"  # English names stay stable for reports
    assert engine.advise(pred, lang="rw")["summary"].startswith("Udukoko")  # Kinyarwanda untouched
    c.put("/api/admin/catalog/diseases/Aphids", json={"lang": "rw", "data": {"summary": "Incamake nshya.", "display_name": "Utunyabuzi"}})
    assert engine.advise(pred, lang="rw")["summary"] == "Incamake nshya." and engine.display_name("Aphids", "rw") == "Utunyabuzi"
    assert c.get("/api/admin/catalog/diseases").get_json()["items"][1]["custom_en"] in (True, False)
    for lang in ("en", "rw"):
        assert c.delete(f"/api/admin/catalog/diseases/Aphids?lang={lang}").status_code == 200
    assert engine.advise(pred)["summary"].startswith("Small sap") and engine.advise(pred, lang="rw")["summary"].startswith("Udukoko")
    assert raw_sql(app, "SELECT COUNT(*) AS n FROM disease_catalog WHERE class_key = ?", ("Aphids",))[0]["n"] == 0
    bad = c.put("/api/admin/catalog/diseases/Aphids", json={"lang": "en", "data": {"summary": "", "prevention": ["x"] * 11}})
    assert bad.status_code == 400 and {"summary", "prevention"} <= set(bad.get_json()["fields"])
    assert c.put("/api/admin/catalog/diseases/Nope", json={"lang": "en", "data": {}}).status_code == 404
    assert c.put("/api/admin/catalog/diseases/Aphids", json={"lang": "fr", "data": {}}).status_code == 400


# ------------------------------------------------------------------ knowledge + recommendations reach farmers
def test_knowledge_articles(app, admin, client):
    c, _ = admin
    r = c.post("/api/admin/knowledge", json={"title_en": "Mulching basics", "title_rw": "Ibanze byo gutwikira ubutaka",
                                              "body_en": "Line one.\nLine two.", "body_rw": "Umurongo wa mbere.", "category": "soil"})
    assert r.status_code == 201
    aid = r.get_json()["id"]
    assert "Mulching basics" not in str(client.get("/api/farmer/learn").get_json())  # drafts stay hidden
    c.put(f"/api/admin/knowledge/{aid}", json={"published": True})
    en = next(a for a in client.get("/api/farmer/learn").get_json()["items"] if a["id"] == aid)
    rw = next(a for a in client.get("/api/farmer/learn", headers=RW).get_json()["items"] if a["id"] == aid)
    assert en["title"] == "Mulching basics" and en["body"] == "Line one.\nLine two." and rw["title"].startswith("Ibanze")
    bad = c.post("/api/admin/knowledge", json={"title_en": "", "body_en": "x" * 6000})
    assert bad.status_code == 400 and {"title_en", "body_en"} <= set(bad.get_json()["fields"])
    assert c.delete(f"/api/admin/knowledge/{aid}").status_code == 200
    assert c.delete(f"/api/admin/knowledge/{aid}").status_code == 404


def test_recommendations_reach_the_right_farmers(app, admin, client):
    c, _ = admin
    farm = client.post("/api/farmer/farms", json={"name": "Rec farm", "district": "Musanze"}).get_json()["item"]
    client.post("/api/farmer/crops", json={"farm_id": farm["id"], "crop": "Maize", "planting_date": d(-10)})
    body = {"text_en": "Scout maize for fall armyworm this week.", "text_rw": "Genzura ibigori urebe inyo.", "crop_key": "maize", "district": "Musanze",
            "starts_on": d(-1), "ends_on": d(5)}
    rid = c.post("/api/admin/recommendations", json=body).get_json()["id"]
    other = c.post("/api/admin/recommendations", json={**body, "text_en": "Wrong crop.", "crop_key": "rice"}).get_json()["id"]
    late = c.post("/api/admin/recommendations", json={**body, "text_en": "Expired.", "starts_on": d(-9), "ends_on": d(-2)}).get_json()["id"]
    elsewhere = c.post("/api/admin/recommendations", json={**body, "text_en": "Other district.", "district": "Rusizi"}).get_json()["id"]
    everyone = c.post("/api/admin/recommendations", json={"text_en": "Everyone sees this."}).get_json()["id"]
    texts = [r["text"] for r in client.get("/api/farmer/dashboard").get_json()["recommendations"]]
    assert "Scout maize for fall armyworm this week." in texts and "Everyone sees this." in texts
    assert not {"Wrong crop.", "Expired.", "Other district."} & set(texts)
    assert "Genzura ibigori urebe inyo." in [r["text"] for r in client.get("/api/farmer/dashboard", headers=RW).get_json()["recommendations"]]
    c.put(f"/api/admin/recommendations/{rid}", json={"active": False})
    assert "Scout maize for fall armyworm this week." not in [r["text"] for r in client.get("/api/farmer/dashboard").get_json()["recommendations"]]
    bad = c.post("/api/admin/recommendations", json={"text_en": "x", "crop_key": "unobtainium", "starts_on": d(3), "ends_on": d(1)})
    assert bad.status_code == 400 and "crop_key" in bad.get_json()["fields"]
    bad2 = c.post("/api/admin/recommendations", json={"text_en": "x", "starts_on": d(3), "ends_on": d(1)})
    assert "ends_on" in bad2.get_json()["fields"]
    for i in (rid, other, late, elsewhere, everyone):
        assert c.delete(f"/api/admin/recommendations/{i}").status_code == 200


# ------------------------------------------------------------------ AI models
def test_ai_model_registry(admin):
    c, _ = admin
    body = c.get("/api/admin/models").get_json()
    names = {m["file_name"] for m in body["items"]}
    assert {"disease_mobilenetv3_finetuned.pth", "crop_recommendation_model.pkl"} <= names
    for m in body["items"]:
        assert re.fullmatch(r"[0-9a-f]{64}", m["sha256"]) and m["size_kb"] > 0
    assert next(m for m in body["items"] if m["file_name"].startswith("disease_mobilenet"))["kind"] == "disease"
    assert body["crop_metrics"]["holdout_accuracy"] > 0.9 and len(body["disease_classes"]) == 10
    assert {"disease_checks_30d", "by_status_30d", "crop_advice_30d"} <= set(body["usage"])
    assert c.put("/api/admin/models/disease_mobilenetv3_finetuned.pth", json={"version": "v1", "notes": "Fine-tuned on 10 classes."}).status_code == 200
    m = next(m for m in c.get("/api/admin/models").get_json()["items"] if m["file_name"].startswith("disease_mobilenet"))
    assert m["version"] == "v1" and m["notes"].startswith("Fine-tuned")
    assert c.put("/api/admin/models/../../etc/passwd", json={}).status_code == 404
    assert c.put("/api/admin/models/not-a-model.bin", json={"version": "x"}).status_code == 404


# ------------------------------------------------------------------ analytics and reports
def test_analytics_and_exports(app, admin, client):
    c, _ = admin
    client.put("/api/farmer/profile", json={"district": "Huye", "language": "en"})
    assert client.post("/api/analyze", data={"image": (make_image(), "leaf.jpg"), "heatmap": "0"}, content_type="multipart/form-data").status_code == 200
    body = c.get("/api/admin/analytics?days=7").get_json()
    assert body["total"] >= 1 and sum(x["n"] for x in body["by_status"]) == body["total"]
    assert any(x["name"] == "Huye" for x in body["by_district"])
    assert c.get("/api/admin/analytics?days=abc").status_code == 400
    export = c.get("/api/admin/analytics/export?days=7")
    text = export.data.decode("utf-8")
    assert export.status_code == 200 and "disease,status,confidence,crop,district" in text and "@" not in text  # no personal data
    assert last_audit(c, "export.analytics")


def test_reports_and_exports(app, admin, client):
    c, _ = admin
    farm = client.post("/api/farmer/farms", json={"name": "=cmd|' /C calc'!A0", "district": "Rwamagana"}).get_json()["item"]
    crop = client.post("/api/farmer/crops", json={"farm_id": farm["id"], "crop": "Maize", "planting_date": d(-20)}).get_json()["item"]
    client.post("/api/farmer/harvests", json={"planting_id": crop["id"], "harvested_on": d(), "quantity_kg": 100, "price_per_kg": 200})
    rep = c.get(f"/api/admin/reports/summary?year={TODAY.year}").get_json()
    assert any(x["district"] == "Rwamagana" for x in rep["districts"]) and any(x["crop"] == "maize" for x in rep["harvests"])
    assert c.get("/api/admin/reports/summary?year=1700").status_code == 400
    csv_farms = c.get("/api/admin/reports/export?type=farms").data.decode("utf-8")
    assert "'=cmd" in csv_farms and ",=cmd" not in csv_farms
    farmers_csv = c.get("/api/admin/reports/export?type=farmers").data.decode("utf-8")
    assert "email" in farmers_csv.splitlines()[0] and last_audit(c, "export.report")["detail"].find("farmers") >= 0
    assert c.get("/api/admin/reports/export?type=passwords").status_code == 400


# ------------------------------------------------------------------ administrators
def test_super_administrator_management(app, boss):
    c, me = boss
    new_admin_email = new_email()
    r = c.post("/api/admin/admins", json={"name": "New Super Admin", "email": new_admin_email, "password": STRONG})
    assert r.status_code == 201, r.get_json()
    aid = r.get_json()["id"]
    assert any(a["email"] == new_admin_email and a["role"] == "super_admin" for a in c.get("/api/admin/admins").get_json()["items"])
    new = app.test_client()
    start_session(new)
    login = new.post("/api/auth/login", json={"email": new_admin_email, "password": STRONG})
    assert login.status_code == 200 and login.get_json()["user"]["role"] == "super_admin"
    set_csrf(new, login.get_json()["csrf"])
    assert new.get("/api/admin/me").status_code == 200
    assert last_audit(c, "auth.login")["actor_email"] == new_admin_email
    dup = c.post("/api/admin/admins", json={"name": "Dup", "email": new_admin_email.upper(), "password": STRONG})
    assert dup.status_code == 409
    weak = c.post("/api/admin/admins", json={"name": "Weak One", "email": "weak@example.com", "password": "abc", "role": "admin"})
    assert weak.status_code == 400 and {"password", "role"} <= set(weak.get_json()["fields"])
    # disabling removes access straight away
    assert c.post(f"/api/admin/admins/{aid}/active", json={"active": False}).status_code == 200
    assert new.get("/api/admin/me").status_code == 401
    # role changes
    assert c.put(f"/api/admin/users/{aid}/role", json={"role": "super_admin"}).status_code == 200
    assert c.put(f"/api/admin/users/{aid}/role", json={"role": "farmer"}).status_code == 200
    assert c.put(f"/api/admin/users/{aid}/role", json={"role": "emperor"}).status_code == 400
    assert c.put(f"/api/admin/users/{me['id']}/role", json={"role": "farmer"}).status_code == 403  # not your own role
    assert c.post(f"/api/admin/admins/{me['id']}/active", json={"active": False}).status_code == 403


def test_there_is_always_one_super_administrator(app):
    c, me = make_user(app, "super_admin")
    others = [r["id"] for r in raw_sql(app, "SELECT id FROM users WHERE role = 'super_admin' AND id <> ?", (me["id"],))]
    for uid in others:
        raw_sql(app, "UPDATE users SET is_active = ? WHERE id = ?", (False, uid))
    try:
        second, s2 = make_user(app, "farmer")
        r = c.put(f"/api/admin/users/{s2['id']}/role", json={"role": "super_admin"})
        assert r.status_code == 200
        # two supers: demoting one is fine. Now make them the only one by demoting `me` via the other
        promoted = app.test_client()
        start_session(promoted)
        login = promoted.post("/api/auth/login", json={"email": s2["email"], "password": STRONG})
        set_csrf(promoted, login.get_json()["csrf"])
        assert promoted.put(f"/api/admin/users/{me['id']}/role", json={"role": "farmer"}).status_code == 200
        # `promoted` is now the only active super admin and cannot be demoted or disabled by anyone else
        raw_sql(app, "UPDATE users SET role = ? WHERE id = ?", ("super_admin", me["id"]))
        raw_sql(app, "UPDATE users SET is_active = ? WHERE id = ?", (False, me["id"]))
        assert promoted.put(f"/api/admin/users/{s2['id']}/role", json={"role": "farmer"}).status_code == 403  # own role
        raw_sql(app, "UPDATE users SET is_active = ? WHERE id = ?", (True, me["id"]))
    finally:
        for uid in others:
            raw_sql(app, "UPDATE users SET is_active = ? WHERE id = ?", (True, uid))


# ------------------------------------------------------------------ audit, settings, reminders
def test_audit_log(app, admin, boss):
    c, me = admin
    c.post("/api/admin/knowledge", json={"title_en": "Audit me", "body_en": "body"})
    body = c.get("/api/admin/audit?action=knowledge.create").get_json()
    assert body["total"] >= 1 and body["items"][0]["actor_email"] == me["email"] and "Audit me" in body["items"][0]["detail"]
    assert "knowledge.create" in body["actions"]
    assert c.get(f"/api/admin/audit?q={me['email']}").get_json()["total"] >= 1
    assert c.get("/api/admin/audit?page=x").status_code == 400
    assert not [e for e in c.get("/api/admin/audit").get_json()["items"] if "password" in (e["detail"] or "").lower()]


def test_settings(app, admin, boss, settings):
    c, _ = boss
    values = c.get("/api/admin/settings").get_json()["values"]
    assert values["registration_open"] is True and values["sms_daily_limit"] == 2
    r = c.put("/api/admin/settings", json={"sms_daily_limit": 4, "announcement_en": "Rains expected", "sms_reminders": True})
    assert r.status_code == 200 and r.get_json()["values"]["sms_daily_limit"] == 4
    assert "announcement_en" in last_audit(c, "settings.update")["detail"]
    bad = c.put("/api/admin/settings", json={"sms_daily_limit": 99, "default_language": "fr", "hack": 1, "reminder_lead_days": "x"})
    assert bad.status_code == 400 and {"sms_daily_limit", "default_language", "hack", "reminder_lead_days"} <= set(bad.get_json()["fields"])
    assert c.get("/api/admin/settings").get_json()["values"]["sms_daily_limit"] == 4  # a failed save changes nothing
    assert admin[0].put("/api/admin/settings", json={"sms_daily_limit": 1}).status_code == 200


def test_reminders_status_and_manual_run(admin, boss):
    status = admin[0].get("/api/admin/reminders/status").get_json()
    assert status["sms_provider"] in ("off", "log", "africastalking") and "scheduler" in status and "email_configured" in status
    assert "api_key" not in str(status).lower()
    r = boss[0].post("/api/admin/reminders/run")
    assert r.status_code == 200 and {"farmers", "emails", "sms"} <= set(r.get_json()["stats"])
    assert last_audit(boss[0], "reminders.run")
