from fastapi.testclient import TestClient
from app import app, calculate_risk, db

def test_fails_closed_without_auth_configuration(monkeypatch):
    monkeypatch.delenv('ENTRA_TENANT_ID', raising=False)
    monkeypatch.delenv('ENTRA_AUDIENCE', raising=False)
    app.dependency_overrides[db]=lambda: None
    try:
        assert TestClient(app).get('/api/employees').status_code == 503
    finally:
        app.dependency_overrides.clear()

def test_event_scoring():
    assert calculate_risk(['opened']) == 20
    assert calculate_risk(['clicked','clicked']) == 55
    assert calculate_risk(['clicked','replied','reported']) == 60
