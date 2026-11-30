# Dokploy: one Application plus an existing PostgreSQL database

Use `Dockerfile.dokploy` for this topology. It builds the React app and runs nginx (port 80) plus FastAPI (loopback port 8000) in the same container. The original `Dockerfile` and `compose.yaml` remain the separate-service local development setup.

## Application settings

1. Git repository: `https://github.com/webtranz/HUMANSHIELD.git`, branch `main`.
2. Build type: **Dockerfile**, not Nixpacks or Static.
3. Dockerfile path: `Dockerfile.dokploy`; build context: repository root (`.`).
4. Domain container port: **80**. No host port publication is required for domain routing.
5. Save environment variables, then redeploy. Environment changes alone do not update an already running container.

## Application runtime environment

Paste these into the Application's Environment settings. Replace placeholders locally; do not commit secrets to the public repository.

```dotenv
DATABASE_URL=postgresql://humanshield:<DATABASE_PASSWORD>@<DOKPLOY_INTERNAL_DATABASE_HOST>:5432/humanshield
ENTRA_TENANT_ID=
ENTRA_AUDIENCE=
BOOTSTRAP_ADMIN_EMAIL=admin@humanai.com
BOOTSTRAP_ADMIN_PASSWORD=<enter the initial password privately>
```

Use the actual internal connection URL shown by the existing Dokploy PostgreSQL service. Preserve the database user, password, host and database name. Percent-encode special characters in the username/password portion of a URL. The app and database must share the appropriate internal Dokploy network. Do not change the database password environment variable as a way to alter an already-initialized PostgreSQL user's password: use the database's supported credential management procedure.

`ENTRA_TENANT_ID` is the Microsoft Entra tenant UUID. `ENTRA_AUDIENCE` is the audience configured for this API's access tokens. Until both are configured, protected API requests intentionally return **503**, while the demo UI remains accessible. Entra user provisioning and permissions are still required after configuring the token audience. Do not invent placeholder UUIDs to bypass this check.

There is no `VITE_DATABASE_URL`, `NEXT_PUBLIC_DATABASE_URL`, `PORT=3000`, or public database connection setting. Database credentials are backend-only runtime secrets. This build listens on port 80 regardless of a `PORT` variable.

## Existing database initialization

Version 0.2 initializes a fresh database at API startup and applies the additive user-management migration once to an existing core schema. It does not drop existing tables or reset existing passwords. See [user management](USER_MANAGEMENT.md) for initial administrator provisioning. Separate the migration owner from the production runtime database role before production hardening.

## Verification and failure diagnosis

- Domain `/healthz` should return `ok`. This checks web routing only.
- In the application container terminal: `python -c "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8000/health').status)"` should print `200`.
- The image health check requires both web and API health endpoints to respond; neither health endpoint proves database connectivity or schema readiness.
- A secret-safe database connection check from the application terminal:

```sh
python -c "import os,psycopg; c=psycopg.connect(os.environ['DATABASE_URL'],connect_timeout=5); print(c.execute('select 1').fetchone()); c.close()"
```

Do not paste connection errors containing passwords into public issues. Check the runtime logs for `api` and `web` startup messages. If nginx logs `host not found in upstream "api"`, the old multi-service Dockerfile is still being used. If both processes are healthy but the domain gives 502, verify the domain targets port 80 and the application is attached to Dokploy's routing network. Do not point the web domain to PostgreSQL port 5432.

Login and user management use the real API/database. The campaign, training and employee sample screens still use browser-local synthetic data; connecting the database does not convert those workflows into live integrations.

## Validation scope

The frontend build and existing seven tests pass. Docker is unavailable on the authoring host, so this container has not been executed here. Confirm deployment logs, image health, domain routing and database connectivity on Dokploy before considering the incident resolved.

References: [Dokploy domains troubleshooting](https://docs.dokploy.com/docs/core/troubleshooting/domains), [domain container ports](https://docs.dokploy.com/docs/core/domains), [Application deployment model](https://docs.dokploy.com/docs/core/applications).
