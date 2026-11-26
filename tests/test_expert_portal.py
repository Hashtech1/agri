from conftest import STRONG, new_email, set_csrf, start_session


def create_user(app, role="farmer"):
    client = app.test_client()
    start_session(client)
    email = new_email()
    response = client.post("/api/auth/register", json={
        "name": "Portal Test User", "email": email, "password": STRONG,
    })
    assert response.status_code == 201
    set_csrf(client, response.get_json()["csrf"])
    user_id = response.get_json()["user"]["id"]
    if role != "farmer":
        app.extensions["layer"].db.execute("UPDATE users SET role = ? WHERE id = ?", (role, user_id))
    return client, email


def test_expert_page_is_served_to_unauthenticated_users(anon):
    response = anon.get("/expert")
    assert response.status_code == 200
    assert b"Expert Portal" in response.data


def test_expert_dashboard_requires_expert_role(app, anon):
    assert anon.get("/api/expert/dashboard").status_code == 401
    farmer, _ = create_user(app)
    assert farmer.get("/api/expert/dashboard").status_code == 403
    administrator, _ = create_user(app, "admin")
    assert administrator.get("/api/expert/dashboard").status_code == 403


def test_expert_dashboard_uses_existing_disease_labels(app):
    expert, _ = create_user(app, "expert")
    response = expert.get("/api/expert/dashboard")
    assert response.status_code == 200
    data = response.get_json()
    assert data["disease_keys"] == app.extensions["agri"]["disease"].classes
    assert data["knowledge"] == {"sources": 0, "diagnoses": 0, "treatments": 0, "preventions": 0}


def test_expert_can_manage_disease_knowledge_with_sources_and_revision_history(app):
    expert, _ = create_user(app, "expert")
    disease = app.extensions["agri"]["disease"].classes[0]
    crop = app.extensions["layer"].db.query("SELECT id FROM crop_catalog WHERE active = ? ORDER BY id LIMIT 1", (True,))[0]

    source_response = expert.post("/api/expert/sources", json={
        "title": "Agronomy reference", "organization": "Research Group",
        "url": "https://example.org/agronomy", "published_on": "2025-01-15",
    })
    assert source_response.status_code == 201
    source_id = source_response.get_json()["id"]
    assert expert.put(f"/api/expert/sources/{source_id}", json={"notes": "Reviewed source."}).status_code == 200

    bad_diagnosis = expert.post("/api/expert/diagnoses", json={
        "disease_key": "Not_A_Model_Class", "description": "Unverified label.",
    })
    assert bad_diagnosis.status_code == 400
    diagnosis_response = expert.post("/api/expert/diagnoses", json={
        "disease_key": disease, "crop_id": crop["id"], "description": "Typical field signs.",
        "symptoms": ["Spots on leaves", "Progressive yellowing"], "source_id": source_id,
    })
    assert diagnosis_response.status_code == 201
    diagnosis_id = diagnosis_response.get_json()["id"]
    listed = expert.get("/api/expert/diagnoses").get_json()["items"]
    record = next(item for item in listed if item["id"] == diagnosis_id)
    assert record["symptoms"] == ["Spots on leaves", "Progressive yellowing"]
    assert record["source_title"] == "Agronomy reference"
    assert expert.put(f"/api/expert/diagnoses/{diagnosis_id}", json={"description": "Updated signs."}).status_code == 200
    assert expert.delete(f"/api/expert/diagnoses/{diagnosis_id}").status_code == 200

    unsafe_treatment = expert.post("/api/expert/treatments", json={
        "disease_key": disease, "treatment_name": "Chemical control", "treatment_type": "chemical",
        "description": "Apply the product.",
    })
    assert unsafe_treatment.status_code == 400
    treatment = expert.post("/api/expert/treatments", json={
        "disease_key": disease, "treatment_name": "Safe chemical control", "treatment_type": "chemical",
        "description": "Follow label directions.", "source_id": source_id,
        "safety_information": "Wear protective equipment and follow the product label.",
    })
    assert treatment.status_code == 201

    prevention = expert.post("/api/expert/preventions", json={
        "disease_key": disease, "category": "monitoring", "title": "Scout regularly",
        "guidance": "Inspect plants weekly.", "conditions": {"frequency": "weekly"},
    })
    assert prevention.status_code == 201
    prevention_id = prevention.get_json()["id"]
    listed_prevention = next(
        item for item in expert.get("/api/expert/preventions").get_json()["items"]
        if item["id"] == prevention_id
    )
    assert listed_prevention["conditions"] == {"frequency": "weekly"}

    recommendation = expert.post("/api/expert/recommendations", json={
        "category": "crop_management", "text_en": "Scout the crop weekly.",
        "crop_id": crop["id"], "environmental_conditions": {"rainfall_mm": 20},
    })
    assert recommendation.status_code == 201
    recommendation_id = recommendation.get_json()["id"]
    listed_recommendation = next(
        item for item in expert.get("/api/expert/recommendations").get_json()["items"]
        if item["id"] == recommendation_id
    )
    assert listed_recommendation["environmental_conditions"] == {"rainfall_mm": 20}
    assert expert.delete(f"/api/expert/recommendations/{recommendation_id}").status_code == 200

    revisions = app.extensions["layer"].db.query(
        "SELECT entity_type, action FROM knowledge_revisions ORDER BY id"
    )
    diagnosis_revisions = [row["action"] for row in revisions if row["entity_type"] == "diagnosis_knowledge"]
    assert diagnosis_revisions == ["created", "updated", "deactivated"]
    assert expert.get("/api/expert/dashboard").get_json()["knowledge"]["diagnoses"] == 0


def test_expert_guidance_is_crop_matched_and_keeps_uncertain_treatments_hidden(app):
    from backend.services.disease_service import Prediction

    expert, _ = create_user(app, "expert")
    db = app.extensions["layer"].db
    disease = app.extensions["agri"]["disease"].classes[0]
    crops = db.query("SELECT id, key, name_en FROM crop_catalog WHERE active = ? ORDER BY key", (True,))
    maize = next(crop for crop in crops if crop["key"] == "maize")
    rice = next(crop for crop in crops if crop["key"] == "rice")
    source_id = expert.post("/api/expert/sources", json={"title": "Field reference"}).get_json()["id"]

    generic_guide = expert.post("/api/expert/diagnoses", json={
        "disease_key": disease, "description": "General diagnosis guidance.",
    })
    assert generic_guide.status_code == 201
    crop_guide = expert.post("/api/expert/diagnoses", json={
        "disease_key": disease, "crop_id": maize["id"], "description": "Maize-specific diagnosis guidance.",
        "source_id": source_id,
    })
    assert crop_guide.status_code == 201
    treatment = expert.post("/api/expert/treatments", json={
        "disease_key": disease, "treatment_name": "Referenced chemical option", "treatment_type": "chemical",
        "description": "Follow label directions.", "safety_information": "Use protective equipment.",
        "source_id": source_id,
    })
    assert treatment.status_code == 201
    recommendation = expert.post("/api/expert/recommendations", json={
        "category": "crop_management", "text_en": "Inspect the crop regularly.",
        "text_rw": "Sura igihingwa buri gihe.", "crop_id": maize["id"],
        "environmental_conditions": {},
    })
    assert recommendation.status_code == 201

    prediction = Prediction(
        label=disease, confidence=0.9, top_k=[{"label": disease, "confidence": 0.9}],
        status="confident", status_reason="",
    )
    engine = app.extensions["agri"]["engine"]
    crop_advice = engine.advise(prediction, crop=maize["key"])
    knowledge = crop_advice["expert_knowledge"]
    assert knowledge["diagnosis"]["description"] == "Maize-specific diagnosis guidance."
    assert knowledge["diagnosis"]["source"]["title"] == "Field reference"
    assert any(item["treatment_name"] == "Referenced chemical option" for item in knowledge["treatments"])
    assert knowledge["recommendations"][0]["text"] == "Inspect the crop regularly."

    generic_advice = engine.advise(prediction, crop=rice["key"])
    assert generic_advice["expert_knowledge"]["diagnosis"]["description"] == "General diagnosis guidance."
    assert generic_advice["expert_knowledge"]["recommendations"] == []
    uncertain = Prediction(
        label=disease, confidence=0.45, top_k=[{"label": disease, "confidence": 0.45}],
        status="uncertain", status_reason="",
    )
    uncertain_advice = engine.advise(uncertain, crop=maize["key"])
    assert uncertain_advice["expert_knowledge"]["treatments"] == []
    assert uncertain_advice["chemical_options"] == []
