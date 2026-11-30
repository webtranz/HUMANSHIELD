# Recommendations for a production-ready HumanShield AI

The useful next milestone is a controlled internal pilot, not enabling every feature at once. These recommendations are engineering proposals, not a compliance certification.

## 1. Complete the identity and data path

Connect the React screens to FastAPI through a typed API client, Microsoft Entra sign-in, server-validated access tokens, and a role-specific navigation layer. Enforce MFA and access policies in Entra. Provision users and role mappings server-side. Add pagination, validation and accessible error states. Keep synthetic demo data isolated from production data.

Acceptance: an unauthenticated request fails; employees cannot read others' results; analysts see only permitted aggregate reports; every sensitive read/export is audited; no database owner credential is used by the running API.

## 2. Make simulation approval enforceable

Use a separate approver, a documented authorization reference, expiration, an allowlisted domain/sender and immutable approved content and recipients. Add schedule validation, exclusion groups, rate limits, a pause/kill switch and a transactional outbox with idempotent delivery retries. Require reapproval if the approved scope changes.

Acceptance: an unapproved campaign, expired authorization, external recipient or altered template cannot send; retrying a job cannot send the same message twice. Test these rules against the actual approved mail infrastructure in a non-production tenant.

## 3. Measure meaningful behavior

Treat opens as noisy diagnostics. Separate security-scanner clicks from likely human interactions. Verify incoming webhook authenticity, reject replays and deduplicate provider events. Use signed, expiring tracking tokens that do not expose employee identifiers. Record reply events without storing message bodies. Implement the Outlook add-in, its deployment manifest and a secure report endpoint; it is not included in this version.

Acceptance: bounce and scanner handling is tested; reporting-rate denominators use delivered recipients; delayed/out-of-order events do not corrupt campaign state; reporting remains available without requiring real passwords.

## 4. Deliver useful training in both languages

Finish Arabic translation with a native reviewer, including module content, quiz choices, error messages, accessibility labels and generated reports. Provide employee-only views, due dates, reminders and an accessible mobile experience. Reward reporting and learning improvement; avoid public individual risk rankings.

Acceptance: keyboard navigation, screen reader announcements, dialog focus management, RTL table reading order and mobile widths pass manual QA; quiz answers are checked server-side and attempts are tied to the authenticated learner.

## 5. Introduce AI with explainability

Begin with transparent, versioned rules and baseline comparisons. When adding an approved AI provider, send minimized aggregate signals where possible, require structured validated output, exclude simulation content from executable instructions, record model/prompt versions and provide human review. Do not let generated text trigger campaigns, discipline employees or override access controls.

Acceptance: AI failure leaves the deterministic workflow available; recommendations cite their source signals; approved data processing arrangements cover any external provider; biased and misleading recommendations are assessed before rollout.

## 6. Validate security, privacy and operations

Prepare a data inventory, purpose and access matrix, approved retention schedule, incident response process, backup/restore test and operational monitoring. Use TLS, encrypted storage and backups, managed secrets, least privilege and restricted network access. Evaluate applicable controls against the deployed infrastructure and actual organizational scope. Do not equate a feature list with compliance.

Official references checked on 30 November 2026:

- [NCA Essential Cybersecurity Controls](https://nca.gov.sa/en/regulatory-documents/controls-list/ecc/) identifies ECC 2-2024 as the published control set. Use the official control text and applicability assessment for your organization.
- [SDAIA personal data protection knowledge center](https://dgp.sdaia.gov.sa/wps/portal/pdp/knowledgecenter/) provides the PDPL, implementing guidance, controller/processor material and data minimization guidance. Have the organization's privacy owner validate the processing purpose, employee notices, retention, access and any cross-border processing.

## Current delivery boundaries

| Capability | Delivered | Remaining |
| --- | --- | --- |
| Web experience | React demo, responsive layout, Arabic/RTL navigation | Complete localization and browser/accessibility QA |
| Campaigns | Local draft/active/completed demo and authenticated draft API | Approval service, queue, delivery connector, tracking ingestion |
| Database | 3NF-oriented PostgreSQL DDL, constraints and aggregate view | Deployment migration process and operational hardening |
| Identity | Entra JWT validation and server-side permission checks in API | Frontend sign-in, provisioning and tenant MFA policy |
| Training | Local assignments, lessons and checks; assignment API | Authenticated employee portal and server-side assessment |
| Analysis | Explainable demo risk functions and recommendations | Evidence-backed scoring jobs, trends and AI provider |
| Integrations | Setup guidance and schema placeholders | Entra sync, Outlook add-in, Microsoft 365 delivery, Teams |
| Operations | Docker development stack and initial tests | Production infrastructure, monitoring and disaster recovery |

There is intentionally no real employee import, password form or email sending in the hosted preview.
