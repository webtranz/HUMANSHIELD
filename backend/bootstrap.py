"""Idempotent schema setup and optional one-time admin provisioning from runtime secrets."""
import os
from pathlib import Path
import psycopg
from security import hash_password

def initialize():
    if not os.getenv('DATABASE_URL'):
        return
    schema_dir = Path(os.getenv('SCHEMA_DIR', str(Path(__file__).resolve().parent.parent / 'database')))
    with psycopg.connect(os.environ['DATABASE_URL'], connect_timeout=10) as conn:
        conn.execute('SELECT pg_advisory_xact_lock(72026001)')
        conn.execute('CREATE TABLE IF NOT EXISTS schema_migrations(version text PRIMARY KEY, applied_at timestamptz NOT NULL DEFAULT now())')
        if not conn.execute("SELECT to_regclass('public.app_users')").fetchone()[0]:
            sql = (schema_dir / '001_schema.sql').read_text(encoding='utf-8')
            conn.execute(sql.replace('BEGIN;', '').replace('COMMIT;', ''))
        if not conn.execute("SELECT 1 FROM schema_migrations WHERE version='002_user_management'").fetchone():
            conn.execute((schema_dir / '002_user_management.sql').read_text(encoding='utf-8'))
            conn.execute("INSERT INTO schema_migrations(version) VALUES('002_user_management')")
        if not conn.execute("SELECT 1 FROM schema_migrations WHERE version='003_account_lifecycle'").fetchone():
            conn.execute((schema_dir / '003_account_lifecycle.sql').read_text(encoding='utf-8'))
            conn.execute("INSERT INTO schema_migrations(version) VALUES('003_account_lifecycle')")
        email = os.getenv('BOOTSTRAP_ADMIN_EMAIL', '').strip().lower()
        password = os.getenv('BOOTSTRAP_ADMIN_PASSWORD', '')
        if not email or not password:
            return
        if '@' not in email or len(password) < 7 or len(password) > 128:
            raise ValueError('Invalid bootstrap administrator configuration')
        # Never reset an existing user or silently elevate an existing account.
        if conn.execute('SELECT 1 FROM app_users WHERE lower(email)=%s', (email,)).fetchone():
            return
        # Bootstrap is allowed only before any active administrator exists.
        if conn.execute("""SELECT 1 FROM app_users u JOIN user_roles ur ON ur.user_id=u.id
          JOIN roles r ON r.id=ur.role_id WHERE u.active AND r.code='administrator' LIMIT 1""").fetchone():
            return
        user_id = conn.execute("INSERT INTO app_users(subject,email,display_name) VALUES(%s,%s,%s) RETURNING id",
                               ('local:' + email,email,'System Administrator')).fetchone()[0]
        conn.execute('INSERT INTO user_passwords(user_id,password_hash,must_change_password) VALUES(%s,%s,true)',(user_id,hash_password(password)))
        conn.execute("INSERT INTO user_roles SELECT %s,id FROM roles WHERE code='administrator'",(user_id,))
        conn.execute("INSERT INTO audit_logs(actor_id,action,entity_type,entity_id) VALUES(%s,'user.bootstrap','app_user',%s)",(user_id,user_id))
