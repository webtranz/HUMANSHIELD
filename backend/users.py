"""Database-backed user management with per-request authorization and session revocation."""
from datetime import datetime, timezone
from uuid import UUID
import re
from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, Field, field_validator
import psycopg
from security import hash_password, verify_password, new_session_token, token_hash

ROLE_CODES = {'administrator','campaign_manager','analyst','training_manager','employee'}
# An unknown account still performs the same password-hash work.
DUMMY_HASH = hash_password('not-a-user-password')

def public_user(conn, user_id):
    row=conn.execute('SELECT id,email,display_name,active,created_at,deleted_at FROM app_users WHERE id=%s',(user_id,)).fetchone()
    if not row: raise HTTPException(404,'User not found')
    row['roles']=[r['code'] for r in conn.execute('SELECT r.code FROM roles r JOIN user_roles ur ON ur.role_id=r.id WHERE ur.user_id=%s ORDER BY r.code',(user_id,)).fetchall()]
    row['permissions']=[r['code'] for r in conn.execute('''SELECT DISTINCT p.code FROM permissions p JOIN role_permissions rp ON rp.permission_id=p.id
      JOIN user_roles ur ON ur.role_id=rp.role_id WHERE ur.user_id=%s ORDER BY p.code''',(user_id,)).fetchall()]
    credential=conn.execute('SELECT must_change_password FROM user_passwords WHERE user_id=%s',(user_id,)).fetchone()
    row['must_change_password']=bool(credential and credential['must_change_password'])
    row['auth_method']='password' if credential else 'entra'
    return row

class LoginInput(BaseModel):
    email: str = Field(min_length=3,max_length=254)
    password: str = Field(min_length=1,max_length=128)

class UserInput(BaseModel):
    email: str = Field(min_length=3,max_length=254)
    display_name: str = Field(min_length=1,max_length=120)
    password: str = Field(min_length=7,max_length=128)
    roles: list[str] = Field(min_length=1,max_length=5)
    @field_validator('email')
    @classmethod
    def email_valid(cls,value):
        value=value.strip().lower()
        if not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+',value): raise ValueError('A valid email address is required')
        return value
    @field_validator('display_name')
    @classmethod
    def name_valid(cls,value):
        if not value.strip(): raise ValueError('A display name is required')
        return value.strip()
    @field_validator('roles')
    @classmethod
    def roles_valid(cls,value):
        if not set(value)<=ROLE_CODES: raise ValueError('Unknown role')
        return sorted(set(value))

class UserUpdate(BaseModel):
    email: str | None = Field(default=None,min_length=3,max_length=254)
    display_name: str = Field(min_length=1,max_length=120)
    roles: list[str] = Field(min_length=1,max_length=5)
    active: bool
    _name = field_validator('display_name')(UserInput.name_valid.__func__)
    _roles = field_validator('roles')(UserInput.roles_valid.__func__)
    @field_validator('email')
    @classmethod
    def email_valid(cls,value):
        return UserInput.email_valid(value) if value is not None else None

class ProfileUpdate(BaseModel):
    display_name: str = Field(min_length=1,max_length=120)
    _name = field_validator('display_name')(UserInput.name_valid.__func__)

class PasswordChange(BaseModel):
    current_password: str = Field(min_length=1,max_length=128)
    new_password: str = Field(min_length=12,max_length=128)

def router_for(db, identity, permitted, bearer, audit):
    router=APIRouter(prefix='/api')

    def current_user(subject=Depends(identity),conn=Depends(db)):
        row=conn.execute('SELECT id FROM app_users WHERE subject=%s AND active',(subject,)).fetchone()
        if not row: raise HTTPException(401,'Session is no longer valid')
        return row['id']

    @router.post('/auth/login')
    def login(body:LoginInput,response:Response,conn=Depends(db)):
        email=body.email.strip().lower()
        key=token_hash(email)
        conn.execute("DELETE FROM login_attempts WHERE window_started_at<now()-interval '1 day'")
        conn.execute("INSERT INTO login_attempts(identifier_hash) VALUES(%s) ON CONFLICT DO NOTHING",(key,))
        attempt=conn.execute('SELECT * FROM login_attempts WHERE identifier_hash=%s FOR UPDATE',(key,)).fetchone()
        elapsed=(datetime.now(timezone.utc)-attempt['window_started_at']).total_seconds()
        if elapsed>=900:
            conn.execute('UPDATE login_attempts SET attempts=0,window_started_at=now() WHERE identifier_hash=%s',(key,))
        elif attempt['attempts']>=5:
            raise HTTPException(429,'Too many attempts. Try again in 15 minutes.')
        user=conn.execute('''SELECT u.id,u.active,p.password_hash FROM app_users u JOIN user_passwords p ON p.user_id=u.id WHERE lower(u.email)=%s''',(email,)).fetchone()
        valid=verify_password(body.password,user['password_hash'] if user else DUMMY_HASH)
        if not valid or not user or not user['active']:
            conn.execute('UPDATE login_attempts SET attempts=attempts+1 WHERE identifier_hash=%s',(key,))
            conn.commit() # Persist throttle counters even though the request returns an error.
            raise HTTPException(401,'Email or password is incorrect')
        conn.execute('DELETE FROM login_attempts WHERE identifier_hash=%s',(key,))
        conn.execute('DELETE FROM auth_sessions WHERE expires_at<now()')
        token=new_session_token()
        conn.execute("INSERT INTO auth_sessions(token_hash,user_id,expires_at) VALUES(%s,%s,now()+interval '1 hour')",(token_hash(token),user['id']))
        audit(conn,user['id'],'user.login','app_user',user['id'])
        response.headers['Cache-Control']='no-store'
        return {'access_token':token,'token_type':'bearer','expires_in':3600,'user':public_user(conn,user['id'])}

    @router.get('/auth/me')
    def me(response:Response,actor=Depends(current_user),conn=Depends(db)):
        response.headers['Cache-Control']='no-store'
        return public_user(conn,actor)

    @router.post('/auth/logout',status_code=204)
    def logout(credentials=Depends(bearer),actor=Depends(current_user),conn=Depends(db)):
        if credentials: conn.execute('DELETE FROM auth_sessions WHERE token_hash=%s',(token_hash(credentials.credentials),))
        audit(conn,actor,'user.logout','app_user',actor)

    @router.post('/auth/password',status_code=204)
    def change_password(body:PasswordChange,actor=Depends(current_user),conn=Depends(db)):
        row=conn.execute('SELECT password_hash FROM user_passwords WHERE user_id=%s FOR UPDATE',(actor,)).fetchone()
        if not row or not verify_password(body.current_password,row['password_hash']): raise HTTPException(400,'Current password is incorrect')
        if body.new_password==body.current_password: raise HTTPException(422,'Choose a different password')
        conn.execute('UPDATE user_passwords SET password_hash=%s,must_change_password=false,updated_at=now() WHERE user_id=%s',(hash_password(body.new_password),actor))
        conn.execute('DELETE FROM auth_sessions WHERE user_id=%s',(actor,))
        audit(conn,actor,'user.password_changed','app_user',actor)

    @router.get('/users')
    def users(actor=Depends(permitted('users:manage')),conn=Depends(db)):
        audit(conn,actor,'users.read','app_user',None)
        return [public_user(conn,r['id']) for r in conn.execute('SELECT id FROM app_users ORDER BY created_at DESC LIMIT 500').fetchall()]

    @router.patch('/auth/profile')
    def profile(body:ProfileUpdate,actor=Depends(current_user),conn=Depends(db)):
        conn.execute('UPDATE app_users SET display_name=%s WHERE id=%s',(body.display_name,actor))
        audit(conn,actor,'user.profile_updated','app_user',actor)
        return public_user(conn,actor)

    @router.post('/users/{user_id}/revoke-sessions',status_code=204)
    def revoke_sessions(user_id:UUID,actor=Depends(permitted('users:manage')),conn=Depends(db)):
        public_user(conn,user_id)
        conn.execute('DELETE FROM auth_sessions WHERE user_id=%s',(user_id,))
        audit(conn,actor,'user.sessions_revoked','app_user',user_id)

    @router.delete('/users/{user_id}',status_code=204)
    def delete_user(user_id:UUID,actor=Depends(permitted('users:manage')),conn=Depends(db)):
        conn.execute('SELECT pg_advisory_xact_lock(72026002)')
        previous=public_user(conn,user_id)
        if user_id==actor: raise HTTPException(409,'You cannot delete your own account')
        if previous['active'] and 'administrator' in previous['roles']:
            count=conn.execute("SELECT count(*) AS n FROM app_users u JOIN user_roles ur ON ur.user_id=u.id JOIN roles r ON r.id=ur.role_id WHERE u.active AND r.code='administrator'").fetchone()['n']
            if count<=1: raise HTTPException(409,'At least one active administrator is required')
        conn.execute('UPDATE app_users SET active=false,deleted_at=now() WHERE id=%s',(user_id,))
        conn.execute('DELETE FROM auth_sessions WHERE user_id=%s',(user_id,))
        audit(conn,actor,'user.deleted','app_user',user_id)

    @router.post('/users/{user_id}/restore')
    def restore_user(user_id:UUID,actor=Depends(permitted('users:manage')),conn=Depends(db)):
        public_user(conn,user_id)
        conn.execute('UPDATE app_users SET deleted_at=NULL WHERE id=%s',(user_id,))
        audit(conn,actor,'user.restored','app_user',user_id)
        return public_user(conn,user_id)

    @router.get('/roles')
    def roles(actor=Depends(permitted('users:manage')),conn=Depends(db)):
        return conn.execute('''SELECT r.code,array_agg(p.code ORDER BY p.code) FILTER(WHERE p.code IS NOT NULL) AS permissions
          FROM roles r LEFT JOIN role_permissions rp ON rp.role_id=r.id LEFT JOIN permissions p ON p.id=rp.permission_id GROUP BY r.id ORDER BY r.code''').fetchall()

    @router.post('/users',status_code=201)
    def create_user(body:UserInput,actor=Depends(permitted('users:manage')),conn=Depends(db)):
        try:
            row=conn.execute('INSERT INTO app_users(subject,email,display_name) VALUES(%s,%s,%s) RETURNING id',('local:'+body.email,body.email,body.display_name)).fetchone()
            user_id=row['id']
            conn.execute('INSERT INTO user_passwords(user_id,password_hash) VALUES(%s,%s)',(user_id,hash_password(body.password)))
            for role in body.roles: conn.execute('INSERT INTO user_roles SELECT %s,id FROM roles WHERE code=%s',(user_id,role))
            audit(conn,actor,'user.created','app_user',user_id)
            return public_user(conn,user_id)
        except psycopg.errors.UniqueViolation: raise HTTPException(409,'An account with this email already exists')

    @router.patch('/users/{user_id}')
    def update_user(user_id:UUID,body:UserUpdate,actor=Depends(permitted('users:manage')),conn=Depends(db)):
        conn.execute('SELECT pg_advisory_xact_lock(72026002)')
        previous=public_user(conn,user_id)
        if previous['deleted_at']: raise HTTPException(409,'Restore this user before editing')
        if body.email and body.email!=previous['email']:
            if previous['auth_method']!='password': raise HTTPException(409,'Directory email must be changed in Microsoft Entra ID')
            try:
                conn.execute('UPDATE app_users SET email=%s WHERE id=%s',(body.email,user_id))
            except psycopg.errors.UniqueViolation: raise HTTPException(409,'An account with this email already exists')
        if user_id==actor and (not body.active or 'administrator' not in body.roles):
            raise HTTPException(409,'You cannot disable your own account or remove your own administrator access')
        if 'administrator' in previous['roles'] and previous['active'] and (not body.active or 'administrator' not in body.roles):
            count=conn.execute("""SELECT count(*) AS n FROM app_users u JOIN user_roles ur ON ur.user_id=u.id
              JOIN roles r ON r.id=ur.role_id WHERE u.active AND r.code='administrator'""").fetchone()['n']
            if count<=1: raise HTTPException(409,'At least one active administrator is required')
        conn.execute('UPDATE app_users SET display_name=%s,active=%s WHERE id=%s',(body.display_name,body.active,user_id))
        conn.execute('DELETE FROM user_roles WHERE user_id=%s',(user_id,))
        for role in body.roles: conn.execute('INSERT INTO user_roles SELECT %s,id FROM roles WHERE code=%s',(user_id,role))
        conn.execute('DELETE FROM auth_sessions WHERE user_id=%s',(user_id,))
        audit(conn,actor,'user.updated','app_user',user_id)
        return public_user(conn,user_id)

    return router
