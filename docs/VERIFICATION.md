# Verification record — 30 November 2026

## User-management update

- Eleven Python tests passed: salted password hashing, token generation, input validation, expired/revoked session rejection, permission gating, unauthenticated API rejection, fail-closed database configuration, and bootstrap preservation of existing accounts.
- Seven JavaScript/database tests passed; the PostgreSQL test now also applies the user-management migration twice, verifies role permissions, rejects duplicate case-insensitive account emails and checks session expiry filtering.
- React/Vite production build passed with the login and user-management modules.
- Local browser QA for this update was blocked by a stale preview tab and a webview attachment timeout. Real first-login and user administration workflows still require live acceptance testing after initial account provisioning.
- These checks do not prove a requested administrator account has been created. Creation requires the private runtime bootstrap password and a successful server startup.

## Passed

- Production React/Vite build.
- Six pure-domain tests: event deduplication in scoring, open-event neutrality, reporting offsets, risk boundaries, audience derivation, invalid campaign input and safe CSV quoting/formula neutralization.
- One PostgreSQL schema integration test using PGlite: all 28 tables created; orphan employees and duplicate emails rejected; duplicate recipients rejected; repeated provider event IDs rejected; distinct-recipient campaign metrics remain correct despite multiple clicks; duplicate open training assignments rejected; audit UPDATE/DELETE rejected.
- Desktop browser visual inspection of the dashboard and Arabic RTL learning screen.
- Browser-created campaign appeared in the campaign table as a draft.
- Correct training answer changed the assignment to Completed and the dashboard completion metric from 33% to 67%.
- Browser language toggle changed navigation and mirrored the layout; restored English after testing.

## Limits

- PGlite exercises PostgreSQL semantics in a WebAssembly runtime; it does not validate production deployment, network security, PostgreSQL 16 server administration, concurrency under load or backups.
- Python and Docker are unavailable on this host. FastAPI authentication tests and Docker startup were not executed.
- No live Microsoft tenant, email provider, Outlook add-in, Teams webhook or AI provider was configured or tested.
- No real emails were sent; no real employee credentials or employee data were used.
- Mobile viewport, full keyboard/focus behavior, screen reader testing, export download in-browser and full localization need additional acceptance testing.
- Local preview initially failed due to network isolation, then worked after restarting the server with host-local network access.

To reproduce automated checks, run `npm ci`, `npm test`, and `npm run build`. For the Python tests in a configured Python environment, install `backend/requirements.txt`, change into `backend`, then run `pytest`.
