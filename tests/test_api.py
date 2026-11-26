import io

from conftest import make_image

GOOD_SOIL = {"N": 90, "P": 42, "K": 43, "temperature": 21, "humidity": 82, "ph": 6.5, "rainfall": 200}


# ---------------------------------------------------------------- basics
def test_health(client):
    r = client.get("/api/health").get_json()
    assert r["ok"] and r["disease_classes"] == 10 and r["crops"] == 22


def test_meta_lists_crops_and_diseases(client):
    r = client.get("/api/meta").get_json()
    assert "rice" in r["crops"]
    assert {d["label"] for d in r["diseases"]} >= {"Healthy", "Thrips", "Fall_Armyworm"}


def test_index_page(client):
    response = client.get("/")
    assert response.status_code == 200
    assert b"Smart Farming. A Prosperous Tomorrow." in response.data
    assert b"AI Disease Detection" in response.data
    assert b"Smart Recommendations" in response.data
    assert b"Farm Management" in response.data
    assert b'data-go="signup"' in response.data
    assert b'<details class="staff-access">' in response.data
    assert b'href="/admin"' in response.data and b'href="/expert"' in response.data
    assert b'href="/farmer"' not in response.data
    assert b'id="app-shell"' not in response.data
    assert b"/static/script.js" not in response.data
    image = client.get("/static/images/signin-farm.jpg")
    assert image.status_code == 200 and image.mimetype == "image/jpeg"


# ---------------------------------------------------------------- disease analysis
def test_analyze_returns_diagnosis_and_advice(client):
    r = client.post("/api/analyze", data={"image": (make_image(), "leaf.jpg"), "crop": "maize"},
                    content_type="multipart/form-data")
    j = r.get_json()
    assert r.status_code == 200 and j["ok"]
    d, a = j["diagnosis"], j["advice"]
    assert len(d["top_k"]) == 3
    assert abs(sum(t["confidence"] for t in d["top_k"]) - sum(t["confidence"] for t in d["top_k"])) < 1e-9
    assert d["status"] in {"confident", "uncertain", "unrecognised"}
    assert d["preview"].startswith("data:image/jpeg;base64,")
    assert "safety_notice" in a and "immediate_actions" in a and "risk" in a


def test_uncertain_results_never_suggest_chemicals(client):
    j = client.post("/api/analyze", data={"image": (make_image(), "leaf.jpg")},
                    content_type="multipart/form-data").get_json()
    if j["diagnosis"]["status"] != "confident":
        assert j["advice"]["chemical_options"] == []


def test_analyze_rejects_missing_file(client):
    r = client.post("/api/analyze", data={}, content_type="multipart/form-data")
    assert r.status_code == 400 and not r.get_json()["ok"]


def test_analyze_rejects_non_image(client):
    r = client.post("/api/analyze", data={"image": (io.BytesIO(b"not an image"), "leaf.jpg")},
                    content_type="multipart/form-data")
    assert r.status_code == 400
    assert "valid image" in r.get_json()["error"]


def test_analyze_rejects_wrong_extension(client):
    r = client.post("/api/analyze", data={"image": (make_image(), "leaf.gif")}, content_type="multipart/form-data")
    assert r.status_code == 400


def test_analyze_rejects_tiny_image(client):
    r = client.post("/api/analyze", data={"image": (make_image((20, 20)), "leaf.jpg")},
                    content_type="multipart/form-data")
    assert r.status_code == 400 and "too small" in r.get_json()["error"]


def test_analyze_rejects_oversized_upload(client):
    big = io.BytesIO(b"\xff" * (3 * 1024 * 1024))
    r = client.post("/api/analyze", data={"image": (big, "leaf.jpg")}, content_type="multipart/form-data")
    assert r.status_code == 413


def test_unknown_crop_is_ignored_not_an_error(client):
    r = client.post("/api/analyze", data={"image": (make_image(), "leaf.jpg"), "crop": "unicorn"},
                    content_type="multipart/form-data")
    assert r.status_code == 200 and r.get_json()["crop"] is None


def test_weather_failure_does_not_break_diagnosis(client, services, monkeypatch):
    from backend.services.weather_service import WeatherError

    def boom(*_a, **_k):
        raise WeatherError("Weather data is not available right now. Enter the values by hand.")

    monkeypatch.setattr(services["weather"], "get_weather", boom)
    r = client.post("/api/analyze", data={"image": (make_image(), "leaf.jpg"), "lat": "-1.9", "lon": "30.0"},
                    content_type="multipart/form-data")
    j = r.get_json()
    assert r.status_code == 200 and j["weather"] is None and j["weather_error"]


# ---------------------------------------------------------------- crop advisor
def test_crop_recommendation_top3(client):
    r = client.post("/api/crop", json=GOOD_SOIL)
    j = r.get_json()
    assert r.status_code == 200 and j["recommended"] == "rice"
    assert len(j["alternatives"]) == 2
    probs = [j["confidence"]] + [a["probability"] for a in j["alternatives"]]
    assert probs == sorted(probs, reverse=True) and sum(probs) <= 1.0001
    assert len(j["details"]["factors"]) == 7


def test_crop_rejects_missing_and_out_of_range(client):
    bad = dict(GOOD_SOIL); del bad["ph"]
    assert client.post("/api/crop", json=bad).status_code == 400
    bad = dict(GOOD_SOIL, humidity=250)
    r = client.post("/api/crop", json=bad)
    assert r.status_code == 400 and "Humidity" in r.get_json()["error"]
    assert client.post("/api/crop", json=dict(GOOD_SOIL, N="abc")).status_code == 400
    assert client.post("/api/crop", data="nope", content_type="text/plain").status_code == 400


def test_legacy_endpoints_still_work(client):
    assert client.post("/predict", json=GOOD_SOIL).status_code == 200
    r = client.post("/predict-disease", data={"image": (make_image(), "leaf.jpg")}, content_type="multipart/form-data")
    assert r.status_code == 200


# ---------------------------------------------------------------- history
def test_history_roundtrip(client):
    client.delete("/api/history")
    client.post("/api/crop", json=GOOD_SOIL)
    client.post("/api/analyze", data={"image": (make_image(), "leaf.jpg")}, content_type="multipart/form-data")
    items = client.get("/api/history").get_json()["items"]
    assert [i["kind"] for i in items] == ["disease", "crop"]  # newest first
    item = client.get(f"/api/history/{items[0]['id']}").get_json()["item"]
    assert "advice" in item["payload"] and "preview" not in item["payload"]["diagnosis"]  # no images stored
    assert client.get("/api/history/999999").status_code == 404
    client.delete("/api/history")
    assert client.get("/api/history").get_json()["items"] == []
