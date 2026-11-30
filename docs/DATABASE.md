# Relational model and normalization

The screenshots contain layouts, not database tables. This is a new schema derived from the project requirements, rather than a normalization of an existing uploaded schema. It targets one organization per deployment.

## Normal forms

**1NF:** Each row has a primary key and scalar fields. Employee lists and department lists are not stored as comma-separated strings or JSON. Recipients, targets, user roles and evidence use bridge tables.

**2NF:** Every non-key attribute depends on its complete candidate key. `user_roles`, `role_permissions`, `campaign_target_departments`, `assessment_evidence` and `employee_achievements` describe individual relationships. A campaign cannot enroll the same employee twice.

**3NF:** Department names are stored in departments, employee attributes in employees, permission names in permissions, and template and lesson content in their version tables. Reports do not copy these descriptive attributes into operational rows. Rates and campaign event totals are computed by `campaign_metrics`, using distinct recipients to avoid join fan-out and repeated-event inflation.

Risk assessment scores are intentional historical analytical facts, tied to a model version, evidence and time window. The department at enrollment is also an intentional historical fact, preserving campaign attribution when an employee changes departments. These differ from duplicate copies of current employee data.

## Relationships

```mermaid
erDiagram
    DEPARTMENTS ||--o{ EMPLOYEES : contains
    EMPLOYEES ||--o| APP_USERS : maps_to
    APP_USERS ||--o{ USER_ROLES : assigned
    ROLES ||--o{ USER_ROLES : grants
    ROLES ||--o{ ROLE_PERMISSIONS : includes
    PERMISSIONS ||--o{ ROLE_PERMISSIONS : defines
    SIMULATION_TEMPLATES ||--o{ TEMPLATE_VERSIONS : versions
    TEMPLATE_VERSIONS ||--o{ CAMPAIGNS : used_by
    APP_USERS ||--o{ CAMPAIGNS : creates
    CAMPAIGNS ||--o{ CAMPAIGN_TARGET_DEPARTMENTS : targets
    DEPARTMENTS ||--o{ CAMPAIGN_TARGET_DEPARTMENTS : selected
    CAMPAIGNS ||--o{ CAMPAIGN_APPROVALS : authorized_by
    CAMPAIGNS ||--o{ CAMPAIGN_RECIPIENTS : enrolls
    EMPLOYEES ||--o{ CAMPAIGN_RECIPIENTS : receives
    CAMPAIGN_RECIPIENTS ||--o{ INTERACTION_EVENTS : produces
    EMPLOYEES ||--o{ RISK_ASSESSMENTS : evaluated
    RISK_MODELS ||--o{ RISK_ASSESSMENTS : applies
    RISK_MODELS ||--o{ RISK_MODEL_WEIGHTS : defines
    RISK_ASSESSMENTS ||--o{ ASSESSMENT_EVIDENCE : supported_by
    INTERACTION_EVENTS ||--o{ ASSESSMENT_EVIDENCE : cites
    TRAINING_MODULES ||--o{ TRAINING_VERSIONS : versions
    TRAINING_VERSIONS ||--o{ TRAINING_ASSIGNMENTS : assigned
    EMPLOYEES ||--o{ TRAINING_ASSIGNMENTS : learns
    TRAINING_ASSIGNMENTS ||--o{ TRAINING_ATTEMPTS : attempted
    APP_USERS ||--o{ AUDIT_LOGS : acts
    APP_USERS ||--o{ NOTIFICATIONS : receives
    EMPLOYEES ||--o{ EMPLOYEE_ACHIEVEMENTS : earns
    ACHIEVEMENTS ||--o{ EMPLOYEE_ACHIEVEMENTS : awarded
```

## Constraints and important decisions

- UUID entity keys; composite keys on relationship tables; bigint sequential audit keys.
- Canonical lowercase email with a case-insensitive unique index. Entra object IDs and employee numbers are independently unique when supplied.
- Foreign keys reject orphan records and preserve campaign evidence. Cascade delete is limited to structural bridges; employee deletion is restricted by historical facts.
- Unique source/event ID prevents re-ingesting the same webhook event. Repeat legitimate interactions are allowed but report metrics count unique recipients.
- Only one unfinished assignment per employee and exact training version. Retakes and completed historical assignments remain possible.
- Scores are constrained to 0–100, date ranges are checked, and enumerated states have database constraints.
- Templates and lessons support a locale and numbered version. Make version rows immutable through a production service role; never edit content used in historic campaigns.
- Audit UPDATE and DELETE are rejected by a trigger. A database owner could disable that trigger: use a restricted runtime role and a separate tamper-resistant audit sink in production.
- No passwords, raw reply content, message bodies or IP addresses are stored in interaction events. Template bodies contain simulation content, never employee credentials.
- There is no tenant column because the scope is explicitly one organization. Introducing multi-tenancy requires tenant-scoped keys, constraints, row-level security and cross-tenant isolation tests.

## Application-level invariants still required

The schema is a normalized foundation; it is not a substitute for workflow authorization. Production services must prevent cyclic department ancestry, enforce separation of campaign creator and approver, reject expired/revoked approvals, freeze approved recipient scope and content, make state changes atomic, and ensure assessment evidence belongs to its employee and time window. Enforce role scope for individual-level results, validate webhook authenticity and distinguish scanner clicks from human actions. The included API does not enable sending and therefore does not pretend these delivery gates are implemented.

Retention cannot simply delete referenced event rows. Implement a reviewed sequence to remove assessment-evidence links, retire dependent assessments, minimize identifying links, archive permitted aggregate metrics and expire records according to approved policies. Audit retention requires a controlled privileged process separate from the application user.
