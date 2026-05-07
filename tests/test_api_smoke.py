from fastapi.testclient import TestClient

from backend.main import app
from backend.migrations import migrate


migrate()
client = TestClient(app)


def auth(role="ADMIN"):
    accounts = {
        "CHW": ("chw@aarogya.ai", "Chw@12345"),
        "DOCTOR": ("medical.officer@aarogya.ai", "Doctor@12345"),
        "ADMIN": ("health.admin@aarogya.ai", "Admin@12345"),
    }
    email, password = accounts[role]
    res = client.post("/api/auth/login", json={
        "email": email,
        "password": password,
    })
    assert res.status_code == 200
    return {"Authorization": f"Bearer {res.json()['token']}"}


def test_anonymous_and_unknown_users_are_rejected():
    assert client.get("/api/analytics/summary").status_code == 401
    assert client.get("/api/facilities/search").status_code == 401
    assert client.post("/api/predict/assess", json={
        "age": 58,
        "gender": "M",
        "systole": 165,
        "diastole": 105,
    }).status_code == 401
    res = client.post("/api/auth/login", json={
        "email": "fake.admin@aarogya.ai",
        "password": "Admin@12345",
    })
    assert res.status_code == 401
    register = client.post("/api/auth/register", json={
        "email": "new.admin@aarogya.ai",
        "name": "New Admin",
        "role": "ADMIN",
        "password": "Admin@12345",
    })
    assert register.status_code == 401


def test_prediction_and_health_record_export():
    headers = auth("DOCTOR")
    res = client.post("/api/predict/assess", headers=headers, json={
        "patient_id": "ANON-PYTEST",
        "age": 58,
        "gender": "M",
        "temperature": 98.4,
        "pulse": 88,
        "respiratory_rate": 18,
        "systole": 165,
        "diastole": 105,
        "spo2": 97,
        "rbs": 112,
        "height": 170,
        "weight": 82,
        "type": "PHC",
        "facility_name": "PHC TEST",
    })
    assert res.status_code == 200
    record_id = res.json()["record_id"]
    export = client.post(f"/api/health-records/{record_id}/export", headers=headers)
    assert export.status_code == 200
    assert export.json()["payload"]["resourceType"] == "Bundle"


def test_compliance_device_sync_and_referral():
    headers = auth("ADMIN")
    assert client.get("/api/devices/supported", headers=headers).status_code == 200
    reading = client.post("/api/devices/readings", headers=headers, json={
        "patient_id": "ANON-PYTEST",
        "readings": {"temperature": 99.1, "haemoglobin": 11.2},
    })
    assert reading.status_code == 200
    consent = client.post("/api/compliance/consents", headers=headers, json={"patient_id": "ANON-PYTEST", "purpose": "screening"})
    assert consent.status_code == 200
    sync = client.post("/api/sync/batch", headers=headers, json={
        "device_id": "TEST-TAB",
        "events": [{"client_event_id": "PYTEST-EVENT-1", "entity_type": "draft", "payload": {"ok": True}}],
    })
    assert sync.status_code == 200
    referral = client.post("/api/referrals/", headers=headers, json={
        "patient_id": "ANON-PYTEST",
        "risk_level": "Medium",
        "condition": "Diabetes",
        "facility_name": "PHC TEST",
    })
    assert referral.status_code == 200


def test_copilot_finds_facilities_and_explains_patient():
    headers = auth("DOCTOR")
    assessment = client.post("/api/predict/assess", headers=headers, json={
        "patient_id": "ANON-COPILOT",
        "age": 58,
        "gender": "M",
        "temperature": 98.4,
        "pulse": 88,
        "respiratory_rate": 18,
        "systole": 165,
        "diastole": 105,
        "spo2": 97,
        "rbs": 112,
        "height": 170,
        "weight": 82,
        "type": "PHC",
        "district": "KRISHNA",
        "facility_name": "PHC TEST",
    })
    record_id = assessment.json()["record_id"]
    explain = client.post("/api/copilot/chat", headers=headers, json={"message": "Explain this result", "context": {"record_id": record_id}})
    assert explain.status_code == 200
    assert "Hypertension" in explain.json()["answer"] or "BP" in explain.json()["answer"]
    facilities = client.post("/api/copilot/chat", headers=headers, json={"message": "Find nearest free PHC", "context": {"record_id": record_id}})
    assert facilities.status_code == 200
    assert facilities.json()["cards"]


def test_copilot_officer_population_counts():
    headers = auth("ADMIN")
    res = client.post("/api/copilot/chat", headers=headers, json={"message": "How many patients have fever?"})
    assert res.status_code == 200
    data = res.json()
    assert data["intent"] == "analytics"
    assert data["cards"][0]["type"] == "analytics"
    assert data["cards"][0]["data"]["total_patients"] > 0
