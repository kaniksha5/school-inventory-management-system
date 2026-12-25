# Local development

**Current database requirement:** PostgreSQL is mandatory. Set DATABASE_URL to
a PostgreSQL SQLAlchemy URL before starting the API, worker or Alembic.
SQLite fallback is disabled. The older SQLite instructions below are historical
and no longer start the application. Do not run migrations until the intended
PostgreSQL server and database have been verified.

The backend loads `DATABASE_URL` and `AUTH_SECRET_KEY` from the existing `backend\.env`. Keep the verified PostgreSQL URL unchanged, generate a unique signing key with `python -c "import secrets; print(secrets.token_urlsafe(48))"` if one is not present, and store it only in the ignored local `.env` file. Do not run migrations or seed scripts against the existing database.

Install the Python and frontend dependencies using the commands in [README.md](README.md) before starting.

## Start the development environment

From the repository root, in PowerShell

```powershell
$env:REDIS_URL = "redis://localhost:6379/0"
Set-Location backend
```

For a new, empty development database only, add sample data with

```powershell
..\.venv\Scripts\python.exe -m app.seed
```

Start the API

```powershell
..\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```

In another terminal from the repository root

```powershell
npm.cmd run dev --prefix frontend
```

For the worker, open another terminal from the repository root and use the same database and Redis URLs as the API

```powershell
$env:REDIS_URL = "redis://localhost:6379/0"
Set-Location backend
..\.venv\Scripts\python.exe -m celery -A app.worker:celery worker --pool=solo
```

Open http://localhost:5173. Vite proxies the frontend's same-origin `/api` requests to `http://127.0.0.1:8000`. Registration loads schools and school-scoped departments from PostgreSQL and allows Teacher, HOD, and Administrator self-registration without invitation codes. Teacher and HOD accounts require a department; Administrator accounts may omit it. **Administrator self-registration grants global administrative permissions to any registrant. Do not expose this flow to an untrusted audience.** The signed session cookie is stateless: logout clears the current browser cookie, and password changes invalidate existing tokens; individual server-side session revocation is not available because the existing database has no session table.

Public registration can create Administrator accounts, so this bootstrap command is not required for normal registration. It remains an optional one-time provisioning path, writes a user record, and refuses to run if an Administrator already exists. Do not run it for read-only authentication testing. From the repository root, in PowerShell:

```powershell
Set-Location backend
..\.venv\Scripts\python.exe -m app.provision_admin --full-name "School Administrator" --email admin@school.edu --school-id 1
```

The command prompts for the password without echoing it. Use a unique password of at least 12 characters.

To reset a local user's password without entering it on the command line, run:

```powershell
Set-Location backend
..\.venv\Scripts\python.exe -m app.reset_password --identity admin@school.edu
```

Replace the email with the account email. The command prompts for a new password twice; the password change invalidates all previously issued signed cookies.

Start the backend from the backend directory without changing the verified database configuration:

```powershell
Set-Location backend
..\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```

In another terminal from the repository root:

```powershell
npm.cmd run dev --prefix frontend
```

The frontend API client uses `/api` only; Vite proxies those requests to `http://127.0.0.1:8000`, avoiding stale `VITE_API_URL` values and browser cross-origin preflights. For direct local cross-origin requests, the backend allows `http://localhost:5173`, `http://127.0.0.1:5173`, and the corresponding Vite fallback origins on port `5174`. Override `FRONTEND_ORIGIN` with a comma-separated list when needed. Private-network preflights are enabled outside production and disabled in production. Set `AUTH_COOKIE_SECURE=true` only when serving the API over HTTPS; it defaults on in `ENVIRONMENT=production` and off for local HTTP development. Keep `AUTH_SECRET_KEY` private, stable across backend restarts, and identical across all API workers.

## Checks

From the repository root

```powershell
npm.cmd run lint --prefix frontend
npm.cmd run test --prefix frontend
npm.cmd run typecheck --prefix frontend
npm.cmd run build --prefix frontend
```

From the backend directory

```powershell
..\.venv\Scripts\python.exe -m pytest -v
..\.venv\Scripts\python.exe check_jobs.py --forecast
```

The forecast job writes results to the configured development database.

## PostgreSQL validation status

The configured PostgreSQL database was verified read-only for connectivity and the documented auth-table layout. No migrations, DDL changes, seed scripts, or record changes were performed. SQLite tests are isolated test fixtures only; SQLite and PostgreSQL are not interchangeable.

PostgreSQL workflow validation still needs a dedicated, approved test database to cover row-level locking, append-only ledger behavior, concurrent rollback, and reconciliation. Do not point these tests at the existing application database.

## Remaining work

The role views support workflow demonstrations. Production deployment hardening remains unverified. Review allowed origins, HTTPS-only cookies, secrets/configuration, backups, and PostgreSQL concurrency behavior before production. Existing user accounts use email and the roles `ADMIN`, `HOD`, and `TEACHER`.

The historical peak and unusual-month indicators use monthly consumption values. Forecast uncertainty is represented by holdout error. PostgreSQL concurrency and production integration remain unverified.


## PostgreSQL configuration

The API, Alembic and Celery load the configured `DATABASE_URL` from `backend\.env`
(process environment variables take precedence). The template in
`backend\.env.postgresql.example` is a reference only and is not loaded
automatically. Do not change the verified database URL or run migrations against
the existing database without explicit authorization. A separate, isolated
PostgreSQL test database is required for integration tests.

`AUTH_SECRET_KEY` must be a unique, persistent secret in `backend\.env`; keep it
private and use the same value across API workers. The auth session is a signed
stateless cookie because the existing schema has no session table. Logout clears
the current browser cookie, and password changes invalidate previously issued
cookies; individual session revocation is not available.
