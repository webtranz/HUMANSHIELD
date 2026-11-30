ALTER TABLE app_users ADD COLUMN IF NOT EXISTS email text;
ALTER TABLE app_users ADD COLUMN IF NOT EXISTS display_name text;
ALTER TABLE app_users ADD COLUMN IF NOT EXISTS created_at timestamptz NOT NULL DEFAULT now();
CREATE UNIQUE INDEX IF NOT EXISTS app_users_email_unique ON app_users(lower(email)) WHERE email IS NOT NULL;
CREATE TABLE IF NOT EXISTS user_passwords (
 user_id uuid PRIMARY KEY REFERENCES app_users(id) ON DELETE CASCADE,
 password_hash text NOT NULL,
 must_change_password boolean NOT NULL DEFAULT true,
 updated_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS auth_sessions (
 token_hash text PRIMARY KEY,
 user_id uuid NOT NULL REFERENCES app_users(id) ON DELETE CASCADE,
 created_at timestamptz NOT NULL DEFAULT now(),
 expires_at timestamptz NOT NULL
);
CREATE INDEX IF NOT EXISTS auth_sessions_user ON auth_sessions(user_id);
CREATE TABLE IF NOT EXISTS login_attempts (
 identifier_hash text PRIMARY KEY,
 attempts integer NOT NULL DEFAULT 0,
 window_started_at timestamptz NOT NULL DEFAULT now()
);
INSERT INTO roles(code) VALUES('campaign_manager') ON CONFLICT(code) DO NOTHING;
INSERT INTO permissions(code) VALUES('users:manage'),('campaigns:read'),('training:self') ON CONFLICT(code) DO NOTHING;
INSERT INTO role_permissions(role_id,permission_id)
 SELECT r.id,p.id FROM roles r CROSS JOIN permissions p WHERE
 r.code='administrator'
 OR (r.code='campaign_manager' AND p.code IN ('employees:read','campaigns:read','campaigns:write'))
 OR (r.code='analyst' AND p.code IN ('reports:read','campaigns:read'))
 OR (r.code='employee' AND p.code='training:self')
 ON CONFLICT DO NOTHING;
