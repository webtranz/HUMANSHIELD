# HumanShield AI

A React application inspired by the supplied cobalt-blue intranet screenshots, with a normalized PostgreSQL schema, real account management, and a FastAPI API foundation. The awareness workflows remain demonstrations; this is **not a completed production security platform**.

New: email/password login and role-based user management. See [user management and administrator setup](docs/USER_MANAGEMENT.md). The frontend now requires a running API and database to sign in; local Vite forwards `/api` to port 8000.

## Run the web app

Requires Node.js 22 or later.

```powershell
npm ci
npm run dev
```

Open the local URL printed by Vite. `npm run build` creates `dist/`. `npm test` checks scoring, audience selection, input validation and CSV safety.

## What works in the preview

- Dashboard with dataset-derived metrics and department charts.
- Campaign creation, draft/active/completed demo transitions, details and search.
- Employee directory, department filtering and training assignment.
- Three learning modules with knowledge checks and assignment completion.
- CSV exports, local audit entries, notifications and department standings.
- Arabic navigation and RTL layout; English remains in some labels and lesson bodies.
- Integration cards explicitly show that services are not connected.
- Browser-local persistence with a reset option. All employee data is fictional.

The awareness screens use `src/domain.mjs` and browser storage. Login, accounts, role assignments and account disabling use the real FastAPI/PostgreSQL service. Hosting static assets alone does not deploy that backend. Rules-based recommendations are labeled accordingly; no LLM integration is active.

## Backend foundation

`backend/app.py` provides Entra JWT validation, database-backed permissions, employee reads, campaign draft creation with frozen recipient enrollment, aggregate campaign metrics, training assignment and audit reads. JWTs must have the configured tenant, issuer, audience, signature, subject and expiry. Users must be provisioned in `app_users` with roles. Configure an Entra v2 access token audience for this API; enforce MFA in your tenant's Conditional Access policy.

Live activation deliberately returns HTTP 409 until an approval-enforcing mail delivery implementation is installed. No password collection, reply body storage or email sending exists. The API has not been executed in the available host because Python and Docker are unavailable.

## Docker development deployment

For **Dokploy with one Application and an existing database**, use `Dockerfile.dokploy`, domain container port **80**, and the runtime environment described in [the Dokploy deployment guide](docs/DOKPLOY.md). The default Dockerfile below expects the separate API service provided by Compose.

Install Docker, copy `.env.example` to `.env`, and set a URL-safe random database password, Entra tenant UUID and API audience. Do not commit `.env`.

```powershell
docker compose up --build
```

Web: `http://127.0.0.1:8080`. API documentation: `http://127.0.0.1:8000/docs`. Database initializes from `database/001_schema.sql` on the **first empty volume only**. Existing volumes require a reviewed migration; do not erase real data to reinitialize. The API is authenticated and fails closed when Entra is unconfigured. Provision organization-specific departments, templates, users, role memberships and training versions before using writes. The database schema is single-organization; use a separate deployment per organization.

This compose file is for local development. Before production, replace the database owner credential with a least-privilege runtime role, terminate HTTPS, remove direct API exposure, configure encrypted backups and restore tests, use a secret manager, and self-host fonts. API CORS is not opened; the nginx `/api/` proxy preserves a same-origin deployment path. The current frontend must still be connected to the authenticated API, with token acquisition and error handling.

## Project guide

| File | Purpose |
| --- | --- |
| `src/main.jsx` | Interactive React application |
| `src/styles.css` | Responsive cobalt intranet design and RTL |
| `src/domain.mjs` | Synthetic fixtures and pure scoring/export rules |
| `database/001_schema.sql` | Relational schema, constraints, views and role seeds |
| `docs/DATABASE.md` | Normalization decisions and relationship diagram |
| `docs/ROADMAP.md` | Recommendations, acceptance criteria and deployment gaps |
| `backend/app.py` | Authenticated API foundation |
| `compose.yaml` | Web, API and PostgreSQL development services |

## Verification

The Vite production build and seven automated tests passed on this host. Browser inspection confirmed desktop layout, campaign creation, training knowledge-check completion and Arabic RTL switching after the local network isolation was resolved. Mobile and comprehensive accessibility QA remain outstanding. Python/Docker integration tests are supplied but were not run here. SQL validation results are recorded in `docs/VERIFICATION.md`.

No claim of NCA or PDPL compliance is made. Evaluate the deployed system against applicable controls with your organization's security and privacy owners; see the official references in the roadmap.
