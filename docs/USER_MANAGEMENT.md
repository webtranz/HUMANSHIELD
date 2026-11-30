# User management

Version 0.2 adds real PostgreSQL-backed accounts and a login gate. Campaign, employee and learning sample screens remain demonstrations; the user-management screen is connected to the server.

| Role | Access |
| --- | --- |
| Administrator | Manage users and roles; employee, campaign, training, report and audit access |
| Campaign manager | Read employees and campaigns; manage campaign drafts |
| Security analyst | Read campaign results and aggregate reports |
| Training manager | Read employees; assign training |
| Employee | Learning interface and own account |

Roles are additive. All API authorization is checked server-side on every request. Account disabling and role changes invalidate existing local sessions. Users cannot disable themselves, remove their own administrator role, or remove the final active administrator. Accounts can be disabled rather than deleted so that historical audit references survive. No arbitrary permission or role creation is exposed.

## Initial administrator

Add these **runtime** variables to the Dokploy application environment, preserving `DATABASE_URL`:

```dotenv
BOOTSTRAP_ADMIN_EMAIL=admin@humanai.com
BOOTSTRAP_ADMIN_PASSWORD=<enter the initial password privately>
```

Redeploy once. Startup initializes an empty database with the core schema or applies additive migration `002_user_management.sql` to an existing schema, recording the migration. A transaction-level advisory lock serializes migration and bootstrap operations. Before an active administrator exists, bootstrap creates the requested account with a salted PBKDF2-SHA256 password hash and administrator role. It never resets an existing account or elevates an existing user. Remove both bootstrap variables after successful provisioning and redeploy to remove the initial secret from the running environment.

Initial passwords (minimum seven characters for compatibility with the requested bootstrap credential) are temporary. On first sign-in the user must choose a different password of at least twelve characters. Passwords and plaintext session tokens are never stored in PostgreSQL or committed to Git. Sessions last one hour, are represented by random opaque bearer tokens, and are kept only in browser memory; refresh requires sign-in again. Database records hold only token hashes. Password changes revoke every session for that account.

The login endpoint limits each normalized account identifier to five failed attempts within fifteen minutes. Unknown accounts perform a dummy password hash check and return the same invalid-credential message. Configure edge-level rate limiting for broad credential-spray traffic before production use.

## Administrator workflow

1. Sign in, change the initial password, and sign in again.
2. Open **User management**.
3. Choose **Add user**, enter a name, email, temporary password and one or more roles.
4. Use **Manage access** to change roles or disable an account. Saving changes revokes that user's sessions. Editing your own account signs you out.

Creation, access changes, login/logout, password changes and user-directory reads are audited. Responses never include password hashes or stored token hashes. Existing Entra identities remain supported by the API; the current web login is email/password. Browser-based Entra login and employee-specific server-backed learning are not included in this change.

## Deployment notes

`Dockerfile.dokploy` includes backend modules and SQL migrations. The local Compose API mounts the migration directory read-only. The migration connection currently uses `DATABASE_URL`; split migration-owner and restricted runtime credentials before production hardening.

Use HTTPS before entering production account credentials. The current sslip.io HTTP deployment does not encrypt login traffic. This release does not claim MFA for local password accounts or replace organizational identity policy.

Checks: `npm test`, `npm run build`, and `python -m pytest backend` (with backend dependencies installed). Live account provisioning requires the initial password to be supplied privately in the deployment environment.
# Account lifecycle update

Administrators can edit names, local-account email addresses, roles and active status; delete and restore accounts; revoke sessions; and read the latest 200 immutable audit records. Delete is a reversible soft deletion: it disables access and retains audit references. Restore leaves the account disabled until an administrator reviews its roles and enables it. Deleted email addresses remain reserved. Self-deletion and removal of the final active administrator are blocked. Entra email changes remain directory-managed.

Every role has My account for its own display name and password. Password changes require the current password, at least 12 characters, and revoke all sessions. Only administrators can manage another user's access. Campaign managers retain campaign authoring and audience access; analysts have report/export and campaign read access; training managers manage assignments; employees access learning. Campaign/training/report screens still use the explicitly labeled demo dataset, while account management and the new Audit log page use PostgreSQL.

Migration `003_account_lifecycle.sql` runs automatically at API startup. Validation: 20 Python tests, 7 JavaScript/database tests, and the Vite production build passed.

