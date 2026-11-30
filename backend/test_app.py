from fastapi.testclient import TestClient
from app import app, calculate_risk

def test_fails_closed_without_auth_configuration(monkeypatch):
    monkeypatch.delenv('ENTRA_TENANT_ID', raising=False)
    monkeypatch.delenv('ENTRA_AUDIENCE', raising=False)
    assert TestClient(app).get('/api/employees').status_code == 503

def test_event_scoring():
    assert calculate_risk(['opened']) == 20
    assert calculate_risk(['clicked','clicked']) == 55
    assert calculate_risk(['clicked','replied','reported']) == 60
