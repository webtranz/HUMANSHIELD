import pytest
from fastapi import HTTPException
from fastapi.security import HTTPAuthorizationCredentials
from fastapi.testclient import TestClient
from pydantic import ValidationError
from app import app, db, identity, permitted
from users import UserInput, UserUpdate
from security import hash_password, verify_password, new_session_token, token_hash

class EmptyDB:
    def execute(self,sql,params=None):
        self.sql=sql
        self.params=params
        return self
    def fetchone(self): return None

def test_password_hash_is_salted_and_verifiable():
    first=hash_password('Temporary-test-pass')
    second=hash_password('Temporary-test-pass')
    assert first!=second
    assert verify_password('Temporary-test-pass',first)
    assert not verify_password('wrong',first)
    assert not verify_password('wrong','invalid-format')

def test_tokens_are_random_and_only_digests_are_stored():
    a,b=new_session_token(),new_session_token()
    assert a!=b and a.startswith('hs_') and len(a)>=40
    assert len(token_hash(a))==64 and token_hash(a)!=a

def test_role_and_email_validation():
    data=UserInput(email='  ADMIN@example.com ',display_name=' Admin ',password='Temp-pass-123',roles=['administrator','administrator'])
    assert data.email=='admin@example.com' and data.display_name=='Admin'
    assert data.roles==['administrator']
    with pytest.raises(ValidationError):
        UserInput(email='not-email',display_name='Test',password='Temp-pass-123',roles=['employee'])
    with pytest.raises(ValidationError):
        UserUpdate(display_name='Admin',roles=['superuser'],active=True)
    with pytest.raises(ValidationError):
        UserUpdate(display_name=' ',roles=['employee'],active=True)

def test_revoked_and_expired_sessions_rejected():
    connection=EmptyDB()
    with pytest.raises(HTTPException) as error:
        identity(HTTPAuthorizationCredentials(scheme='Bearer',credentials='hs_invalid'),connection)
    assert error.value.status_code==401
    assert 'expires_at>now()' in connection.sql and 'u.active' in connection.sql
    assert connection.params==(token_hash('hs_invalid'),)

def test_user_management_requires_permission_and_password_change():
    connection=EmptyDB()
    with pytest.raises(HTTPException) as error:
        permitted('users:manage')('local:employee@example.com',connection)
    assert error.value.status_code==403
    assert 'must_change_password' in connection.sql

def test_user_endpoints_fail_closed_without_database(monkeypatch):
    monkeypatch.delenv('DATABASE_URL',raising=False)
    client=TestClient(app)
    assert client.get('/api/users').status_code==503
    assert client.post('/api/auth/login',json={'email':'someone@example.com','password':'not-valid'}).status_code==503

def test_user_routes_require_authentication(monkeypatch):
    monkeypatch.setenv('ENTRA_TENANT_ID','00000000-0000-0000-0000-000000000001')
    monkeypatch.setenv('ENTRA_AUDIENCE','test-api')
    app.dependency_overrides[db]=lambda: EmptyDB()
    try:
        client=TestClient(app)
        assert client.get('/api/users').status_code==401
        assert client.get('/api/roles').status_code==401
        assert client.get('/api/auth/me').status_code==401
    finally:
        app.dependency_overrides.clear()
