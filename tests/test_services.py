import pytest

from backend.services.crop_service import CropService, InputError
from backend.services.disease_service import DiseaseService, Prediction
from backend.services.recommendation import RecommendationEngine
from backend.services.weather_service import WeatherService
from backend.config import Config


def pred(label, conf, status="confident", top=None):
    top = top or [{"label": label, "confidence": conf}, {"label": "Healthy", "confidence": 0.1},
                  {"label": "Mites", "confidence": 0.05}]
    return Prediction(label=label, confidence=conf, top_k=top, status=status, status_reason="")


@pytest.fixture(scope="module")
def engine():
    return RecommendationEngine(Config)


@pytest.fixture(scope="module")
def crops():
    return CropService(Config)


# ---------------------------------------------------------------- decision thresholds
class Dummy:  # bypass model loading to test the pure decision logic
    cfg = Config
    _decide = DiseaseService._decide


@pytest.mark.parametrize("conf,margin,expected", [
    (0.90, 0.60, "confident"),
    (0.65, 0.05, "uncertain"),   # confident score but two close candidates
    (0.50, 0.30, "uncertain"),
    (0.30, 0.10, "unrecognised"),
])
def test_decision_thresholds(conf, margin, expected):
    assert Dummy()._decide(conf, margin)[0] == expected


def test_high_confidence_healthy_prediction_is_cautious():
    status, reason = Dummy()._decide(0.95, 0.8, "Healthy")
    assert status == "uncertain"
    assert "does not confirm that the plant is healthy" in reason


# ---------------------------------------------------------------- knowledge base
def test_every_model_class_has_complete_knowledge(engine):
    import json
    classes = json.load(open(Config.DISEASE_CLASSES_PATH))
    required = {"display_name", "category", "base_risk", "summary", "immediate_actions", "prevention", "see_expert_if"}
    for c in classes:
        entry = engine.entry(c)
        assert entry is not None, f"missing knowledge for {c}"
        assert required <= entry.keys(), f"{c} is missing fields"
        assert entry["immediate_actions"], f"{c} has no actions"


# ---------------------------------------------------------------- recommendation logic
def test_healthy_has_no_risk(engine):
    a = engine.advise(pred("Healthy", 0.95))
    assert a["risk"]["level"] == "none" and a["category"] == "healthy"


def test_healthy_result_has_no_broad_host_crop_note(engine):
    assert engine._crop_notes(engine.entry("Healthy"), "maize") == []


def test_viral_is_riskier_than_aphids(engine):
    virus = engine.advise(pred("Mosaic_Virus", 0.9))["risk"]["score"]
    aphid = engine.advise(pred("Aphids", 0.9))["risk"]["score"]
    assert virus > aphid


def test_weather_favourable_raises_risk_and_alerts(engine):
    humid = {"current": {"temperature": 24, "humidity": 85}}
    dry = {"current": {"temperature": 24, "humidity": 30}}
    a_humid = engine.advise(pred("Powdery_Mildew", 0.8), weather=humid)
    a_dry = engine.advise(pred("Powdery_Mildew", 0.8), weather=dry)
    assert a_humid["risk"]["score"] > a_dry["risk"]["score"]
    assert "favours" in a_humid["weather_alerts"][0]
    assert "less favourable" in a_dry["weather_alerts"][0]


def test_uncertain_withholds_chemicals(engine):
    a = engine.advise(pred("Anthracnose", 0.45, status="uncertain"))
    assert a["chemical_options"] == [] and "caution" in a


def test_unrecognised_gives_no_diagnosis(engine):
    a = engine.advise(pred("Thrips", 0.2, status="unrecognised"))
    assert a["category"] == "unknown" and a["chemical_options"] == []
    assert "Do not treat" in a["follow_up"]


def test_crop_mismatch_note(engine):
    note = engine.advise(pred("Fall_Armyworm", 0.9), crop="grapes")["crop_notes"][0]
    assert "less common" in note
    ok = engine.advise(pred("Fall_Armyworm", 0.9), crop="maize")["crop_notes"][0]
    assert "commonly reported" in ok


def test_soil_nitrogen_link(engine, crops):
    fit = crops.analyse_fit("mango", {"N": 190})
    notes = engine.advise(pred("Aphids", 0.9), crop="mango", crop_fit=fit)["soil_notes"]
    assert any("nitrogen" in n.lower() for n in notes)


# ---------------------------------------------------------------- crop service
def test_fit_analysis_flags_low_values(crops):
    fit = crops.analyse_fit("rice", {"N": 10, "P": 47, "K": 40, "ph": 6.4})
    states = {f["name"]: f["state"] for f in fit["factors"]}
    assert states["N"] == "low" and states["P"] == "ok"
    assert any("nitrogen" in s.lower() for s in fit["soil_advice"])


def test_parse_input_errors(crops):
    with pytest.raises(InputError):
        crops.parse_input({})
    with pytest.raises(InputError):
        crops.parse_input({"N": 1, "P": 1, "K": 1, "temperature": 99, "humidity": 1, "ph": 6, "rainfall": 1})


# ---------------------------------------------------------------- weather parsing
def test_weather_summary_parsing():
    ws = WeatherService()
    out = ws._summarise({
        "current": {"temperature_2m": 24.2, "relative_humidity_2m": 71, "precipitation": 0.0},
        "daily": {"temperature_2m_mean": [22, 24, None], "precipitation_sum": [3, 0, 6, None]},
        "hourly": {"relative_humidity_2m": [60, 80, None]},
    })
    assert out["current"]["humidity"] == 71
    assert out["climate"]["temperature"] == 23.0
    assert out["climate"]["rainfall"] == 90  # 9 mm over 3 days, scaled to 30 days
    assert out["climate"]["humidity"] == 70


def test_weather_summary_without_data_raises():
    from backend.services.weather_service import WeatherError
    with pytest.raises(WeatherError):
        WeatherService()._summarise({})
