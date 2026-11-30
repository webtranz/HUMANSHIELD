-- HumanShield AI: single-organization deployment, PostgreSQL 16+, 3NF core.
BEGIN;
CREATE TABLE departments (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(), name text NOT NULL UNIQUE CHECK(length(trim(name))>0),
 parent_id uuid REFERENCES departments(id) ON DELETE RESTRICT, CHECK(parent_id IS DISTINCT FROM id)
);
CREATE TABLE employees (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(), entra_object_id uuid UNIQUE,
 employee_number text UNIQUE, display_name text NOT NULL CHECK(length(trim(display_name))>0),
 email text NOT NULL CHECK(email=lower(email)), department_id uuid NOT NULL REFERENCES departments(id) ON DELETE RESTRICT,
 locale text NOT NULL DEFAULT 'en' CHECK(locale IN ('en','ar')),
 active boolean NOT NULL DEFAULT true, created_at timestamptz NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX employees_email_unique ON employees(lower(email));
CREATE TABLE app_users (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(), subject text NOT NULL UNIQUE,
 employee_id uuid UNIQUE REFERENCES employees(id) ON DELETE SET NULL,
 active boolean NOT NULL DEFAULT true
);
CREATE TABLE roles (id smallint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, code text NOT NULL UNIQUE);
CREATE TABLE permissions (id smallint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, code text NOT NULL UNIQUE);
CREATE TABLE user_roles (user_id uuid REFERENCES app_users(id) ON DELETE CASCADE,role_id smallint REFERENCES roles(id) ON DELETE CASCADE,PRIMARY KEY(user_id,role_id));
CREATE TABLE role_permissions (role_id smallint REFERENCES roles(id) ON DELETE CASCADE,permission_id smallint REFERENCES permissions(id) ON DELETE CASCADE,PRIMARY KEY(role_id,permission_id));
CREATE TABLE simulation_templates (id uuid PRIMARY KEY DEFAULT gen_random_uuid(),code text NOT NULL UNIQUE,category text NOT NULL);
CREATE TABLE template_versions (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(),template_id uuid NOT NULL REFERENCES simulation_templates(id),
 version integer NOT NULL CHECK(version>0),locale text NOT NULL CHECK(locale IN ('en','ar')),
 subject text NOT NULL,body_text text NOT NULL,created_at timestamptz NOT NULL DEFAULT now(),
 UNIQUE(template_id,version,locale)
);
CREATE TABLE campaigns (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(),name text NOT NULL CHECK(length(trim(name)) BETWEEN 1 AND 120),
 template_version_id uuid NOT NULL REFERENCES template_versions(id),created_by uuid NOT NULL REFERENCES app_users(id),
 status text NOT NULL DEFAULT 'draft' CHECK(status IN ('draft','approved','active','paused','completed','cancelled')),
 scheduled_at timestamptz,created_at timestamptz NOT NULL DEFAULT now(),ends_at timestamptz,
 CHECK(ends_at IS NULL OR scheduled_at IS NULL OR ends_at>scheduled_at)
);
CREATE TABLE campaign_target_departments (
 campaign_id uuid REFERENCES campaigns(id) ON DELETE CASCADE,department_id uuid REFERENCES departments(id),
 PRIMARY KEY(campaign_id,department_id)
);
CREATE TABLE campaign_approvals (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(),campaign_id uuid NOT NULL REFERENCES campaigns(id),
 approver_id uuid NOT NULL REFERENCES app_users(id),scope_reference text NOT NULL CHECK(length(trim(scope_reference))>0),
 approved_at timestamptz NOT NULL DEFAULT now(),expires_at timestamptz NOT NULL,
 revoked_at timestamptz,CHECK(expires_at>approved_at),UNIQUE(campaign_id,approver_id)
);
CREATE TABLE campaign_recipients (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(),campaign_id uuid NOT NULL REFERENCES campaigns(id),
 employee_id uuid NOT NULL REFERENCES employees(id),
 department_at_enrollment_id uuid NOT NULL REFERENCES departments(id),
 delivery_state text NOT NULL DEFAULT 'pending' CHECK(delivery_state IN ('pending','sent','delivered','bounced','excluded')),
 provider_message_id text UNIQUE,sent_at timestamptz,
 UNIQUE(campaign_id,employee_id)
);
CREATE TABLE interaction_events (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(),recipient_id uuid NOT NULL REFERENCES campaign_recipients(id),
 kind text NOT NULL CHECK(kind IN ('opened','clicked','replied','reported')),
 occurred_at timestamptz NOT NULL DEFAULT now(),source text NOT NULL CHECK(source IN ('mail_gateway','outlook','tracking','demo')),
 source_event_id text NOT NULL, UNIQUE(source,source_event_id)
 -- Do not store passwords, reply bodies, message bodies, raw IPs or user agents.
);
CREATE INDEX events_recipient_time ON interaction_events(recipient_id,occurred_at);
CREATE INDEX recipients_employee ON campaign_recipients(employee_id);
CREATE TABLE risk_models (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(),version text NOT NULL UNIQUE,
 base_points smallint NOT NULL CHECK(base_points BETWEEN 0 AND 100),created_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE risk_model_weights (model_id uuid REFERENCES risk_models(id),event_kind text CHECK(event_kind IN ('clicked','replied','reported')),points smallint NOT NULL,PRIMARY KEY(model_id,event_kind));
CREATE TABLE risk_assessments (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(),employee_id uuid NOT NULL REFERENCES employees(id),model_id uuid NOT NULL REFERENCES risk_models(id),
 window_start timestamptz NOT NULL,window_end timestamptz NOT NULL,score smallint NOT NULL CHECK(score BETWEEN 0 AND 100),
 assessed_at timestamptz NOT NULL DEFAULT now(),CHECK(window_end>window_start),UNIQUE(employee_id,model_id,window_start,window_end)
);
CREATE TABLE assessment_evidence (assessment_id uuid REFERENCES risk_assessments(id) ON DELETE CASCADE,event_id uuid REFERENCES interaction_events(id),PRIMARY KEY(assessment_id,event_id));
CREATE TABLE training_modules (id uuid PRIMARY KEY DEFAULT gen_random_uuid(),code text NOT NULL UNIQUE,category text NOT NULL,duration_minutes smallint NOT NULL CHECK(duration_minutes>0));
CREATE TABLE training_versions (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(),module_id uuid NOT NULL REFERENCES training_modules(id),
 version integer NOT NULL CHECK(version>0),locale text NOT NULL CHECK(locale IN ('en','ar')),title text NOT NULL,content text NOT NULL,
 UNIQUE(module_id,version,locale)
);
CREATE TABLE training_assignments (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(),employee_id uuid NOT NULL REFERENCES employees(id),training_version_id uuid NOT NULL REFERENCES training_versions(id),
 assigned_by uuid NOT NULL REFERENCES app_users(id),assessment_id uuid REFERENCES risk_assessments(id),
 assigned_at timestamptz NOT NULL DEFAULT now(),due_at timestamptz NOT NULL,completed_at timestamptz,
 CHECK(due_at>=assigned_at),CHECK(completed_at IS NULL OR completed_at>=assigned_at)
);
CREATE UNIQUE INDEX one_open_assignment ON training_assignments(employee_id,training_version_id) WHERE completed_at IS NULL;
CREATE TABLE training_attempts (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(),assignment_id uuid NOT NULL REFERENCES training_assignments(id),
 score smallint NOT NULL CHECK(score BETWEEN 0 AND 100),passed boolean NOT NULL,attempted_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE notifications (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(),user_id uuid NOT NULL REFERENCES app_users(id),
 event_id uuid REFERENCES interaction_events(id),category text NOT NULL,created_at timestamptz NOT NULL DEFAULT now(),read_at timestamptz
);
CREATE TABLE achievements(id uuid PRIMARY KEY DEFAULT gen_random_uuid(),code text NOT NULL UNIQUE,name text NOT NULL);
CREATE TABLE employee_achievements(employee_id uuid REFERENCES employees(id),achievement_id uuid REFERENCES achievements(id),awarded_at timestamptz NOT NULL DEFAULT now(),PRIMARY KEY(employee_id,achievement_id));
CREATE TABLE integration_connections (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(),provider text NOT NULL UNIQUE,secret_reference text,
 enabled boolean NOT NULL DEFAULT false,last_synced_at timestamptz
 -- Secret reference only; actual credentials belong in a secret manager.
);
CREATE TABLE retention_policies (record_type text PRIMARY KEY,retention_days integer NOT NULL CHECK(retention_days>0),approved_by uuid NOT NULL REFERENCES app_users(id),approved_at timestamptz NOT NULL DEFAULT now());
CREATE TABLE audit_logs (
 id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,actor_id uuid REFERENCES app_users(id),
 action text NOT NULL,entity_type text NOT NULL,entity_id uuid,occurred_at timestamptz NOT NULL DEFAULT now(),
 request_id uuid NOT NULL DEFAULT gen_random_uuid()
);
CREATE INDEX audit_time ON audit_logs(occurred_at);
CREATE FUNCTION reject_audit_mutation() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN RAISE EXCEPTION 'Audit records are append-only'; END $$;
CREATE TRIGGER audit_immutable BEFORE UPDATE OR DELETE ON audit_logs FOR EACH ROW EXECUTE FUNCTION reject_audit_mutation();
CREATE VIEW campaign_metrics AS
 SELECT c.id,c.name,c.status,count(DISTINCT r.id) AS recipients,
 count(DISTINCT r.id) FILTER(WHERE r.delivery_state='delivered') AS delivered,
 count(DISTINCT e.recipient_id) FILTER(WHERE e.kind='opened') AS opened,
 count(DISTINCT e.recipient_id) FILTER(WHERE e.kind='clicked') AS clicked,
 count(DISTINCT e.recipient_id) FILTER(WHERE e.kind='replied') AS replied,
 count(DISTINCT e.recipient_id) FILTER(WHERE e.kind='reported') AS reported
 FROM campaigns c LEFT JOIN campaign_recipients r ON r.campaign_id=c.id LEFT JOIN interaction_events e ON e.recipient_id=r.id GROUP BY c.id;
INSERT INTO roles(code) VALUES('administrator'),('analyst'),('training_manager'),('employee');
INSERT INTO permissions(code) VALUES('employees:read'),('campaigns:write'),('reports:read'),('training:write'),('audit:read');
INSERT INTO role_permissions SELECT r.id,p.id FROM roles r CROSS JOIN permissions p WHERE r.code='administrator';
INSERT INTO role_permissions SELECT r.id,p.id FROM roles r CROSS JOIN permissions p WHERE (r.code='analyst' AND p.code='reports:read') OR (r.code='training_manager' AND p.code IN ('employees:read','training:write'));
COMMIT;
