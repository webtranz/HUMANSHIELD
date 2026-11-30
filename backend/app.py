"""Internal API foundation. Entra JWT authentication; outbound mail is disabled."""
import os
from datetime import datetime
from uuid import UUID
import jwt
from fastapi import FastAPI, Depends, HTTPException
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from pydantic import BaseModel, Field
import psycopg
from psycopg.rows import dict_row
from contextlib import asynccontextmanager
from bootstrap import initialize
from security import token_hash
from users import router_for

@asynccontextmanager
async def lifespan(app):
    initialize()
    yield

app = FastAPI(title='HumanShield AI', version='0.2.0', lifespan=lifespan, description='User management and internal awareness API. No outbound mail connector is enabled.')
bearer = HTTPBearer(auto_error=False)

def db():
    if not os.getenv('DATABASE_URL'): raise HTTPException(503,'Database is not configured')
    with psycopg.connect(os.environ['DATABASE_URL'], row_factory=dict_row, connect_timeout=10) as conn:
        yield conn

def identity(credentials: HTTPAuthorizationCredentials = Depends(bearer), conn=Depends(db)):
    if credentials and credentials.credentials.startswith('hs_'):
        row=conn.execute('''SELECT u.subject FROM auth_sessions s JOIN app_users u ON u.id=s.user_id
          WHERE s.token_hash=%s AND s.expires_at>now() AND u.active''',(token_hash(credentials.credentials),)).fetchone()
        if not row: raise HTTPException(401,'Session expired or revoked. Sign in again.')
        return row['subject']
    tenant, audience = os.getenv('ENTRA_TENANT_ID'), os.getenv('ENTRA_AUDIENCE')
    if not tenant or not audience:
        raise HTTPException(503, 'Entra authentication is not configured')
    try:
        UUID(tenant)
    except ValueError:
        raise HTTPException(503, 'Invalid tenant configuration')
    if not credentials:
        raise HTTPException(401, 'Authentication required')
    try:
        issuer = f'https://login.microsoftonline.com/{tenant}/v2.0'
        client = jwt.PyJWKClient(f'https://login.microsoftonline.com/{tenant}/discovery/v2.0/keys', cache_jwk_set=True)
        key = client.get_signing_key_from_jwt(credentials.credentials)
        claims = jwt.decode(credentials.credentials, key.key, algorithms=['RS256'], audience=audience, issuer=issuer,
                            options={'require': ['exp','iat','sub','tid','oid']})
        if claims['tid'] != tenant:
            raise ValueError('Tenant mismatch')
        return claims['oid']
    except (jwt.PyJWTError, ValueError):
        raise HTTPException(401, 'Invalid access token')

def permitted(permission):
    def dependency(subject=Depends(identity), conn=Depends(db)):
        row = conn.execute('''SELECT u.id FROM app_users u JOIN user_roles ur ON ur.user_id=u.id
          JOIN role_permissions rp ON rp.role_id=ur.role_id JOIN permissions p ON p.id=rp.permission_id
          WHERE u.subject=%s AND u.active AND p.code=%s
          AND NOT EXISTS(SELECT 1 FROM user_passwords pw WHERE pw.user_id=u.id AND pw.must_change_password)
          LIMIT 1''',(subject, permission)).fetchone()
        if not row:
            raise HTTPException(403, 'Insufficient permission')
        return row['id']
    return dependency

def audit(conn, actor, action, entity_type, entity_id):
    conn.execute('INSERT INTO audit_logs(actor_id,action,entity_type,entity_id) VALUES(%s,%s,%s,%s)',(actor,action,entity_type,entity_id))

app.include_router(router_for(db,identity,permitted,bearer,audit))

@app.get('/health')
def health():
    return {'status':'ok','email_delivery':'disabled','local_authentication':True,'entra_configured':bool(os.getenv('ENTRA_TENANT_ID') and os.getenv('ENTRA_AUDIENCE'))}

@app.get('/api/employees')
def list_employees(department_id: UUID | None = None, actor=Depends(permitted('employees:read')), conn=Depends(db)):
    rows=conn.execute('''SELECT e.id,e.display_name,e.email,e.locale,d.name AS department FROM employees e
       JOIN departments d ON d.id=e.department_id WHERE e.active AND (%s::uuid IS NULL OR e.department_id=%s)
       ORDER BY e.display_name LIMIT 500''',(department_id,department_id)).fetchall()
    audit(conn,actor,'employees.read','employees',None)
    return rows

class CampaignInput(BaseModel):
    name: str = Field(min_length=1,max_length=120)
    template_version_id: UUID
    department_ids: list[UUID] = Field(min_length=1,max_length=100)
    scheduled_at: datetime | None = None

@app.post('/api/campaigns',status_code=201)
def create_campaign(body: CampaignInput, actor=Depends(permitted('campaigns:write')),conn=Depends(db)):
    if not body.name.strip(): raise HTTPException(422,'Campaign name is required')
    try:
        row=conn.execute('''INSERT INTO campaigns(name,template_version_id,created_by,scheduled_at)
          VALUES(%s,%s,%s,%s) RETURNING *''',(body.name.strip(),body.template_version_id,actor,body.scheduled_at)).fetchone()
        for department_id in set(body.department_ids):
            conn.execute('INSERT INTO campaign_target_departments VALUES(%s,%s)',(row['id'],department_id))
        conn.execute('''INSERT INTO campaign_recipients(campaign_id,employee_id,department_at_enrollment_id)
          SELECT %s,e.id,e.department_id FROM employees e WHERE e.active AND e.department_id=ANY(%s::uuid[])''',(row['id'],body.department_ids))
        audit(conn,actor,'campaign.created','campaign',row['id'])
        return row
    except psycopg.errors.ForeignKeyViolation:
        raise HTTPException(422,'Unknown template or department')

@app.get('/api/campaigns')
def campaigns(actor=Depends(permitted('campaigns:read')),conn=Depends(db)):
    return conn.execute('SELECT * FROM campaign_metrics ORDER BY name LIMIT 500').fetchall()

@app.post('/api/campaigns/{campaign_id}/activate')
def activate(campaign_id: UUID,actor=Depends(permitted('campaigns:write'))):
    raise HTTPException(409,'Live activation disabled: implement and verify approvals, delivery allowlists, recipient exclusions and mail infrastructure before enabling')

class AssignmentInput(BaseModel):
    employee_id: UUID
    training_version_id: UUID
    due_at: datetime

@app.post('/api/training/assignments',status_code=201)
def assign_training(body:AssignmentInput,actor=Depends(permitted('training:write')),conn=Depends(db)):
    try:
        row=conn.execute('''INSERT INTO training_assignments(employee_id,training_version_id,assigned_by,due_at)
          VALUES(%s,%s,%s,%s) RETURNING *''',(body.employee_id,body.training_version_id,actor,body.due_at)).fetchone()
        audit(conn,actor,'training.assigned','training_assignment',row['id'])
        return row
    except psycopg.errors.UniqueViolation: raise HTTPException(409,'Open assignment already exists')
    except (psycopg.errors.ForeignKeyViolation,psycopg.errors.CheckViolation): raise HTTPException(422,'Invalid employee, training version or due date')

@app.get('/api/audit')
def audit_log(actor=Depends(permitted('audit:read')),conn=Depends(db)):
    return conn.execute('SELECT * FROM audit_logs ORDER BY occurred_at DESC LIMIT 200').fetchall()

def calculate_risk(events):
    kinds=set(events)
    return max(0,min(100,20+35*('clicked' in kinds)+25*('replied' in kinds)-20*('reported' in kinds)))
