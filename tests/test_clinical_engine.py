from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_root_serves_main_ui():
    response = client.get("/")
    assert response.status_code == 200
    assert "Healthfirst" in response.text
    assert "Speak Your Symptoms" in response.text


def test_health_endpoint_zero_key():
    response = client.get("/api/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["zero_key_ready"] is True
    assert body["supported_languages_count"] == 7


def test_hindi_hinglish_chest_pain_triggers_immediate_emergency():
    response = client.post(
        "/api/triage",
        json={
            "transcript": "Mujhe do din se tez bukhar hai aur seene mein dard aur thanda paseena aa raha hai",
            "language": "hi-IN",
            "use_optional_ai": False,
        },
    )
    assert response.status_code == 200
    data = response.json()
    assert data["urgency_level"] == "IMMEDIATE_EMERGENCY"
    assert data["urgency_color"] == "red"
    assert data["doctor_handoff_card"]["duration"] == "2 days"
    assert len(data["doctor_handoff_card"]["red_flags_triggered"]) >= 1


def test_telugu_pediatric_dehydration_triggers_escalation():
    response = client.post(
        "/api/triage",
        json={
            "transcript": "Naa 2 year old papa ki chala ekkuva vanthulu mariyu virechanalu, neellu tagadam ledu, mootram ravatam ledu",
            "language": "te-IN",
            "use_optional_ai": False,
        },
    )
    assert response.status_code == 200
    data = response.json()
    assert data["urgency_level"] == "IMMEDIATE_EMERGENCY"
    assert data["doctor_handoff_card"]["patient_risk_group"] == "Pediatric"


def test_tamil_dengue_warning_triggers_doctor_24h_and_anti_nsaid_warning():
    response = client.post(
        "/api/triage",
        json={
            "transcript": "Enakku 4 days ah adhigam kaaichal, kan pinbu vali, udambu vali and body rash irukku",
            "language": "ta-IN",
            "use_optional_ai": False,
        },
    )
    assert response.status_code == 200
    data = response.json()
    assert data["urgency_level"] == "DOCTOR_WITHIN_24H"
    assert data["urgency_color"] == "amber"
    warnings_joined = " ".join(data["what_not_to_do"]).lower()
    assert "ibuprofen" in warnings_joined or "nsaid" in warnings_joined


def test_mild_cold_triggers_self_care_monitor():
    response = client.post(
        "/api/triage",
        json={
            "transcript": "I have a mild cold, slight runny nose and light sore throat since 1 day.",
            "language": "en-IN",
            "use_optional_ai": False,
        },
    )
    assert response.status_code == 200
    data = response.json()
    assert data["urgency_level"] == "SELF_CARE_MONITOR"
    assert data["urgency_color"] == "green"


def test_optional_ai_without_keys_returns_200_key_not_set_message(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)

    response = client.post(
        "/api/triage",
        json={
            "transcript": "I have mild cough and sore throat since 1 day",
            "language": "en-IN",
            "use_optional_ai": True,
        },
    )
    assert response.status_code == 200
    data = response.json()
    assert data["engine_mode"] == "BUILT_IN_CLINICAL_ENGINE"
    assert data["optional_ai_status"] == "Key not set — running in built-in offline clinical mode"