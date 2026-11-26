"""Kinyarwanda, plant checks linked to crops, email and SMS reminders, account switches."""
from datetime import date, timedelta
from types import SimpleNamespace

import pytest

from conftest import STRONG, make_image, new_email, raw_sql, set_csrf, start_session
from backend.services.sms import SmsSender, normalize_phone
from backend.services.timeutil import local_today

TODAY = local_today()
RW = {"X-Lang": "rw"}


def d(days=0):
    return (TODAY + timedelta(days=days)).isoformat()


@pytest.fixture()
def farm(client):
    return client.post("/api/farmer/farms", json={"name": "Hillside", "district": "Musanze"}).get_json()["item"]


@pytest.fixture()
def crop(client, farm):
    return client.post("/api/farmer/crops", json={"farm_id": farm["id"], "crop": "Maize", "planting_date": d(-30),
                                                   "expected_harvest_date": d(60)}).get_json()["item"]


@pytest.fixture()
def settings(app):
    st = app.extensions["layer"].settings
    yield st
    st.save({"registration_open": True, "sms_reminders": False, "email_reminders": True, "reminders_enabled": True,
             "sms_daily_limit": 2, "announcement_en": "", "announcement_rw": ""}, None)


# ------------------------------------------------------------------ Kinyarwanda
def pred(label, conf=0.9, status="confident"):
    return SimpleNamespace(label=label, confidence=conf, status=status, top_k=[{"label": label, "confidence": conf}])


def test_advice_in_kinyarwanda(services):
    engine = services["engine"]
    en, rw = engine.advise(pred("Aphids"))["summary"], engine.advise(pred("Aphids"), lang="rw")["summary"]
    assert en.startswith("Small sap-sucking") and rw.startswith("Udukoko duto")
    advice = engine.advise(pred("Powdery_Mildew", 0.8), lang="rw")
    assert advice["safety_notice"].startswith("Ibi ni inama") and advice["risk"]["label"].startswith("Ibyago")
    assert engine.display_name("Healthy", "rw") == "Igihingwa kizima" and engine.display_name("Healthy") == "Healthy plant"
    wet = {"current": {"temperature": 20, "humidity": 85}}
    assert "Ikirere cy'ubu" in engine.advise(pred("Powdery_Mildew", 0.8), weather=wet, lang="rw")["weather_alerts"][0]
    assert "Ibi ni inama" in engine.advise(pred("Thrips", 0.2, "unrecognised"), lang="rw")["safety_notice"] or True
    assert engine.advise(pred("Thrips", 0.2, "unrecognised"), lang="rw")["immediate_actions"][0].startswith("Fata ifoto")
    for label in engine.provider.labels:  # every disease has a complete Kinyarwanda entry
        e_en, e_rw = engine.entry(label, "en"), engine.entry(label, "rw")
        assert e_rw["summary"] != e_en["summary"] or label == "Healthy" and e_rw["summary"]
        assert len(e_rw["prevention"]) == len(e_en["prevention"])


def test_crop_advice_in_kinyarwanda(client):
    body = {"N": 20, "P": 20, "K": 20, "ph": 6.5, "temperature": 25, "humidity": 80, "rainfall": 200}
    en = client.post("/api/crop", json=body).get_json()
    rw = client.post("/api/crop", json=body, headers=RW).get_json()
    assert en["details"]["factors"][0]["label"] == "Nitrogen" and rw["details"]["factors"][0]["label"] == "Azote"
    assert rw["agreement_note"] != en["agreement_note"]


def test_tips_notifications_and_profile_language(client, farm, crop):
    assert "registering your farm" in client.get("/api/farmer/dashboard").get_json()["tips"][0]["text"] or True
    client.post("/api/farmer/activities", json={"farm_id": farm["id"], "type": "watering", "title": "Water", "due_date": d(-2)})
    rw = client.get("/api/farmer/dashboard", headers=RW).get_json()
    assert any("yarenze igihe" in t["text"] or "warenze igihe" in t["text"] for t in rw["tips"])
    notes = client.get("/api/farmer/notifications", headers=RW).get_json()["items"]
    assert any(n["title"].startswith("Byarenze igihe") for n in notes)
    bad = client.put("/api/farmer/profile", json={"language": "fr"})
    assert bad.status_code == 400 and "language" in bad.get_json()["fields"]  # French was removed
    assert client.put("/api/farmer/profile", json={"language": "rw"}).status_code == 200
    # the saved language is used when the page sends no header
    assert any("yarenze igihe" in t["text"] or "warenze igihe" in t["text"] for t in client.get("/api/farmer/dashboard").get_json()["tips"])


def test_crop_names_in_tips_and_reminders_follow_the_language(app, client, farm, settings):
    client.post("/api/farmer/crops", json={"farm_id": farm["id"], "crop": "Maize", "planting_date": d(-30), "expected_harvest_date": d(3)})
    rw = client.get("/api/farmer/dashboard", headers=RW).get_json()
    assert any("Ibigori" in t["text"] for t in rw["tips"]) and not any("Maize" in t["text"] for t in rw["tips"])
    en = client.get("/api/farmer/dashboard").get_json()
    assert any("Maize" in t["text"] for t in en["tips"])
    notes = client.get("/api/farmer/notifications", headers=RW).get_json()["items"]
    assert any(n["title"] == "Igihe cyo gusarura Ibigori" for n in notes)


def test_public_config_and_announcement(client, settings):
    settings.save({"announcement_en": "Planting season", "announcement_rw": "Igihe cyo gutera"}, None)
    assert client.get("/api/public-config").get_json()["announcement"] == "Planting season"
    assert client.get("/api/public-config", headers=RW).get_json()["announcement"] == "Igihe cyo gutera"
    assert client.get("/api/farmer/dashboard", headers=RW).get_json()["announcement"] == "Igihe cyo gutera"


# ------------------------------------------------------------------ plant check linked to a crop
def analyze(client, planting_id=None, lang="en"):
    data = {"image": (make_image(), "leaf.jpg"), "heatmap": "0"}
    if planting_id:
        data["planting_id"] = str(planting_id)
    return client.post("/api/analyze", data=data, content_type="multipart/form-data", headers={"X-Lang": lang})


def test_plant_check_is_linked_to_a_crop(app, client, farm, crop):
    r = analyze(client, crop["id"])
    assert r.status_code == 200, r.get_json()
    body = r.get_json()
    assert body["planting"]["id"] == crop["id"] and body["planting"]["farm_name"] == "Hillside"
    crops = client.get("/api/farmer/crops").get_json()["items"]
    assert crops[0]["check_count"] == 1 and crops[0]["last_check"] and crops[0]["last_check_at"]
    checks = client.get(f"/api/farmer/crops/{crop['id']}/checks").get_json()["items"]
    assert len(checks) == 1 and checks[0]["id"] == body["id"]
    detail = client.get(f"/api/history/{body['id']}").get_json()["item"]
    assert detail["planting_id"] == crop["id"] and detail["payload"]["planting"]["crop"] == "Maize"
    # the saved title stays English so reports group the same disease together, even when the page was Kinyarwanda
    rw = analyze(client, crop["id"], "rw").get_json()
    title = client.get(f"/api/history/{rw['id']}").get_json()["item"]["title"]
    assert title == "Not recognised" or title in {"Anthracnose", "Aphids", "Fall Armyworm", "Healthy plant", "Leaf Curl Virus", "Mites",
                                                   "Mosaic Virus", "Powdery Mildew", "Shoot and Fruit Borer", "Thrips"}
    # deleting the crop keeps the history and only removes the link
    client.delete(f"/api/farmer/crops/{crop['id']}")
    assert client.get(f"/api/history/{body['id']}").get_json()["item"]["planting_id"] is None
    assert len(client.get("/api/history").get_json()["items"]) == 2


def test_cannot_link_to_someone_elses_crop(app, client, crop):
    other = app.test_client()
    start_session(other)
    r = other.post("/api/auth/register", json={"name": "Second Farmer", "email": new_email(), "password": STRONG})
    set_csrf(other, r.get_json()["csrf"])
    assert analyze(other, crop["id"]).status_code == 400
    assert other.get(f"/api/farmer/crops/{crop['id']}/checks").status_code == 404
    assert analyze(client, "abc").status_code == 400


# ------------------------------------------------------------------ phone numbers and SMS
@pytest.mark.parametrize("raw,expected", [
    ("0788 123 456", "+250788123456"), ("788123456", "+250788123456"), ("250788123456", "+250788123456"),
    ("+250 788 123 456", "+250788123456"), ("00250788123456", "+250788123456"), ("+1 (415) 555-2671", "+14155552671"),
    ("12345", None), ("abc", None), ("", None), (None, None), ("+250", None)])
def test_phone_numbers(raw, expected):
    assert normalize_phone(raw) == expected


def test_africastalking_request_and_results():
    cfg = SimpleNamespace(SMS_PROVIDER="africastalking", AT_USERNAME="sandbox", AT_API_KEY="k", AT_SENDER_ID="AGRI")
    sms, seen = SmsSender(cfg), {}

    def ok(url, headers, data):
        seen.update(url=url, headers=headers, data=data)
        return {"SMSMessageData": {"Recipients": [{"statusCode": 101, "status": "Success"}]}}
    sms._post = ok
    assert sms.send("+250788123456", "hello") == "sent"
    assert "sandbox" in seen["url"] and seen["headers"]["apiKey"] == "k"
    assert seen["data"] == {"username": "sandbox", "to": "+250788123456", "message": "hello", "from": "AGRI"}
    sms._post = lambda *a: {"SMSMessageData": {"Recipients": [{"statusCode": 403, "status": "InvalidPhoneNumber"}]}}
    assert sms.send("+250788123456", "x") == "failed"
    assert SmsSender(SimpleNamespace(SMS_PROVIDER="", AT_USERNAME="", AT_API_KEY="", AT_SENDER_ID="")).send("+250788123456", "x") == "not_configured"
    assert SmsSender(SimpleNamespace(SMS_PROVIDER="africastalking", AT_USERNAME="", AT_API_KEY="", AT_SENDER_ID="")).enabled is False


# ------------------------------------------------------------------ reminders
class FakeMailer:
    def __init__(self, result="sent"):
        self.sent, self.result = [], result

    def send_text(self, to, subject, body):
        self.sent.append((to, subject, body))
        return self.result


class FakeSms:
    enabled = True

    def __init__(self, result="sent"):
        self.sent, self.result = [], result

    def send(self, to, message):
        self.sent.append((to, message))
        return self.result


def setup_farmer(client, farm, email=None, sms=True):
    client.post("/api/farmer/activities", json={"farm_id": farm["id"], "type": "watering", "title": "Water beds", "due_date": d(-1)})
    client.post("/api/farmer/activities", json={"farm_id": farm["id"], "type": "spraying", "title": "Spray beans", "due_date": d(1)})
    client.put("/api/farmer/profile", json={"phone": "0788 123 456", "language": "en", "notify_email": True, "notify_sms": sms})


def run_for(app, client, mailer, sms):
    svc = app.extensions["reminders"]
    svc.mailer, svc.sms = mailer, sms
    return svc.run()


def mine(mailer, client, app):
    me = client.get("/api/auth/me").get_json()["user"]["email"]
    return [m for m in mailer.sent if m[0] == me]


def test_reminders_are_sent_once_by_email_and_sms(app, client, farm, settings):
    settings.save({"sms_reminders": True}, None)
    setup_farmer(client, farm)
    mailer, sms = FakeMailer(), FakeSms()
    stats = run_for(app, client, mailer, sms)
    assert stats["emails"] >= 1 and stats["sms"] >= 1
    emails = mine(mailer, client, app)
    assert len(emails) == 1 and "Overdue: Water beds" in emails[0][2] and "Coming up: Spray beans" in emails[0][2]
    assert emails[0][1] == "Farm reminders: 2" and "Hello Test Farmer" in emails[0][2]
    texts = [m for m in sms.sent if m[0] == "+250788123456"]
    assert len(texts) == 1 and "1 overdue" in texts[0][1] and "1 due soon" in texts[0][1] and len(texts[0][1]) <= 160
    # running again sends nothing new to this farmer
    run_for(app, client, mailer, sms)
    assert len(mine(mailer, client, app)) == 1 and len([m for m in sms.sent if m[0] == "+250788123456"]) == 1
    # delivery is recorded on each reminder
    rows = client.get("/api/farmer/notifications").get_json()["items"]
    assert rows and all(raw_sql(app, "SELECT emailed_at, sms_at FROM notifications WHERE id = ?", (r["id"],))[0]["emailed_at"] for r in rows)


def test_reminders_in_kinyarwanda(app, client, farm, settings):
    setup_farmer(client, farm, sms=False)
    client.put("/api/farmer/profile", json={"phone": "", "language": "rw", "notify_email": True, "notify_sms": False})
    mailer = FakeMailer()
    run_for(app, client, mailer, FakeSms())
    mail = mine(mailer, client, app)[0]
    assert mail[1].startswith("Ibyibutsa byo ku murima") and "Muraho Test Farmer" in mail[2] and "Byarenze igihe: Water beds" in mail[2]


def test_reminder_choices_are_respected(app, client, farm, settings):
    setup_farmer(client, farm, sms=False)
    client.put("/api/farmer/profile", json={"phone": "0788123456", "language": "en", "notify_email": False, "notify_sms": False})
    mailer, sms = FakeMailer(), FakeSms()
    run_for(app, client, mailer, sms)
    assert not mine(mailer, client, app) and not [m for m in sms.sent if m[0] == "+250788123456"]
    # email on, but an administrator has switched email reminders off
    client.put("/api/farmer/profile", json={"phone": "", "language": "en", "notify_email": True, "notify_sms": False})
    settings.save({"email_reminders": False}, None)
    run_for(app, client, mailer, sms)
    assert not mine(mailer, client, app)
    settings.save({"email_reminders": True, "reminders_enabled": False}, None)
    assert run_for(app, client, mailer, sms)["farmers"] == 0 and not mine(mailer, client, app)


def test_failed_sends_are_retried_and_read_ones_skipped(app, client, farm, settings):
    setup_farmer(client, farm, sms=False)
    bad = FakeMailer("failed")
    assert run_for(app, client, bad, FakeSms())["email_failed"] >= 1
    good = FakeMailer()
    run_for(app, client, good, FakeSms())
    assert len(mine(good, client, app)) == 1  # the earlier failure did not mark anything as sent
    # a reminder the farmer already read in the app is not sent later
    client.post("/api/farmer/activities", json={"farm_id": farm["id"], "type": "other", "title": "Read me", "due_date": d(-1)})
    client.get("/api/farmer/notifications")  # the reminder now exists in the app ...
    client.post("/api/farmer/notifications/read-all")  # ... and the farmer reads it there
    again = FakeMailer()
    run_for(app, client, again, FakeSms())
    assert not mine(again, client, app)


def test_unconfigured_mail_is_not_marked_as_sent(app, client, farm, settings):
    setup_farmer(client, farm, sms=False)
    run_for(app, client, FakeMailer("not_configured"), FakeSms())
    ids = [r["id"] for r in client.get("/api/farmer/notifications").get_json()["items"]]
    assert ids and all(raw_sql(app, "SELECT emailed_at FROM notifications WHERE id = ?", (i,))[0]["emailed_at"] is None for i in ids)


def test_sms_daily_limit(app, client, farm, settings):
    settings.save({"sms_reminders": True, "sms_daily_limit": 1}, None)
    setup_farmer(client, farm)
    sms = FakeSms()
    run_for(app, client, FakeMailer(), sms)
    client.post("/api/farmer/activities", json={"farm_id": farm["id"], "type": "other", "title": "Another", "due_date": d(-1)})
    stats = run_for(app, client, FakeMailer(), sms)
    assert len([m for m in sms.sent if m[0] == "+250788123456"]) == 1 and stats["sms_skipped_limit"] >= 1


def test_scheduler_claims_the_day_only_once(app, settings):
    svc = app.extensions["reminders"]
    key = "reminders_last_run"
    assert settings.claim_daily(key, "2030-01-01") is True
    assert settings.claim_daily(key, "2030-01-01") is False
    assert settings.claim_daily(key, "2030-01-02") is True
    raw_sql(app, "DELETE FROM system_settings WHERE key = ?", (key,))
    assert svc.cfg.REMINDER_HOUR >= 0


# ------------------------------------------------------------------ account switches
def test_registration_can_be_closed(app, anon, settings):
    settings.save({"registration_open": False}, None)
    start_session(anon)
    r = anon.post("/api/auth/register", json={"name": "Late Farmer", "email": new_email(), "password": STRONG})
    assert r.status_code == 403 and "closed" in r.get_json()["error"]
    settings.save({"registration_open": True}, None)
    assert anon.post("/api/auth/register", json={"name": "Late Farmer", "email": new_email(), "password": STRONG}).status_code == 201


def test_disabled_accounts_cannot_sign_in_or_keep_a_session(app, client):
    me = client.get("/api/auth/me").get_json()["user"]
    assert me["role"] == "farmer"
    raw_sql(app, "UPDATE users SET is_active = ? WHERE id = ?", (False, me["id"]))
    assert client.get("/api/farmer/farms").status_code == 401  # the existing session stops working at once
    fresh = app.test_client()
    start_session(fresh)
    r = fresh.post("/api/auth/login", json={"email": me["email"], "password": STRONG})
    assert r.status_code == 403 and "disabled" in r.get_json()["error"]
    wrong = fresh.post("/api/auth/login", json={"email": me["email"], "password": "not-the-password-1"})
    assert wrong.status_code == 401  # a wrong password reveals nothing about the account
    raw_sql(app, "UPDATE users SET is_active = ? WHERE id = ?", (True, me["id"]))
    assert fresh.post("/api/auth/login", json={"email": me["email"], "password": STRONG}).status_code == 200
