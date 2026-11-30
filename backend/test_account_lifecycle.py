from uuid import UUID
import pytest
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient
import users

ACTOR=UUID('00000000-0000-0000-0000-000000000001')
TARGET=UUID('00000000-0000-0000-0000-000000000002')

def setup(monkeypatch,role='administrator',target_role='employee',count=2):
    class DB:
        def __init__(self): self.calls=[]
        def execute(self,sql,params=None): self.calls.append((sql,params));return self
        def fetchone(self): return {'n':count,'id':ACTOR}
    conn=DB();events=[]
    def allowed(permission):
        def check():
            if role!='administrator': raise HTTPException(403,'Insufficient permission')
            return ACTOR
        return check
    monkeypatch.setattr(users,'public_user',lambda c,id:{'id':id,'active':True,'deleted_at':None,'roles':[target_role],'email':'old@example.com','auth_method':'password'})
    app=FastAPI();app.include_router(users.router_for(lambda:conn,lambda:'subject',allowed,lambda:None,lambda *args:events.append(args)))
    return TestClient(app),conn,events

@pytest.mark.parametrize('role',['employee','analyst','training_manager','campaign_manager'])
def test_non_admin_cannot_modify_accounts(monkeypatch,role):
    client,conn,_=setup(monkeypatch,role)
    for method,path,body in [('DELETE',f'/api/users/{TARGET}',None),('POST',f'/api/users/{TARGET}/restore',None),('POST',f'/api/users/{TARGET}/revoke-sessions',None),('PATCH',f'/api/users/{TARGET}',{'display_name':'Changed','roles':['administrator'],'active':True})]:
        assert client.request(method,path,json=body).status_code==403
    assert not conn.calls

def test_delete_revokes_sessions_and_retains_audit(monkeypatch):
    client,conn,events=setup(monkeypatch)
    assert client.delete(f'/api/users/{TARGET}').status_code==204
    sql=' '.join(s for s,p in conn.calls)
    assert 'active=false,deleted_at=now()' in sql
    assert 'DELETE FROM auth_sessions' in sql
    assert 'DELETE FROM app_users' not in sql
    assert events[-1][2]=='user.deleted'

def test_cannot_delete_self_or_last_admin(monkeypatch):
    client,conn,_=setup(monkeypatch,target_role='administrator',count=1)
    assert client.delete(f'/api/users/{ACTOR}').status_code==409
    assert client.delete(f'/api/users/{TARGET}').status_code==409
    assert not any('UPDATE app_users' in s for s,p in conn.calls)

def test_restore_does_not_enable_account(monkeypatch):
    client,conn,events=setup(monkeypatch)
    assert client.post(f'/api/users/{TARGET}/restore').status_code==200
    assert any('SET deleted_at=NULL' in s for s,p in conn.calls)
    assert not any('active=true' in s for s,p in conn.calls)
    assert events[-1][2]=='user.restored'

def test_email_edit_normalizes_and_revokes_sessions(monkeypatch):
    client,conn,_=setup(monkeypatch)
    response=client.patch(f'/api/users/{TARGET}',json={'display_name':'New','email':' NEW@EXAMPLE.COM ','roles':['employee'],'active':True})
    assert response.status_code==200
    assert any(p==('new@example.com',TARGET) for s,p in conn.calls)
    assert any('DELETE FROM auth_sessions' in s for s,p in conn.calls)

def test_self_profile_only_changes_authenticated_account(monkeypatch):
    client,conn,_=setup(monkeypatch,role='employee')
    assert client.patch('/api/auth/profile',json={'display_name':'Employee','roles':['administrator']}).status_code==200
    assert ('UPDATE app_users SET display_name=%s WHERE id=%s',('Employee',ACTOR)) in conn.calls
    assert not any('user_roles' in s for s,p in conn.calls)
