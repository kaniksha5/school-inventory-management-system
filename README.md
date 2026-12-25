# School Inventory and Resource Planning

A FastAPI and React application for school stock, requests, procurement and demand planning.

## Scope and limitations

The application includes transactional business workflows, Argon2 password hashing, signed HttpOnly session cookies, CSRF protection, and server-side role/department authorization. Login uses the existing school-scoped `users` table and email identity. Registration loads schools and departments from PostgreSQL and allows self-registration as Teacher, HOD, or Administrator without invitation codes. Teacher and HOD accounts require a department; Administrator accounts may omit it. **Administrator self-registration grants global administrative permissions to anyone who can reach the registration page; do not expose this flow to an untrusted audience.** Since the existing schema has no session table, logout clears the browser cookie and password changes invalidate all issued sessions, but individual server-side session revocation is unavailable.

## Stack

React, TypeScript, Tailwind CSS, Recharts and Vite on the client. FastAPI, SQLAlchemy, and PostgreSQL on the server. Argon2-cffi hashes passwords. Pandas and Statsmodels provide forecasting, and Celery uses Redis for scheduled jobs.

## Environment and local startup

The backend reads `DATABASE_URL`, `AUTH_SECRET_KEY`, and optional environment settings from `backend\.env` or the process environment (process variables take precedence). `.env` and `.env.*` files are ignored by Git; the checked-in [`backend/.env.example`](backend/.env.example) contains placeholders only. Copy it to `backend\.env`, replace every placeholder locally, and never put backend secrets in frontend variables or source files. Generate a unique signing key with `python -c "import secrets; print(secrets.token_urlsafe(48))"`. Public Administrator self-registration is enabled by this requirement and grants global privileges; protect registration from untrusted access before deployment.

Install Python 3.12 or newer, Node.js 22.13 or newer, PostgreSQL, and (for background jobs) Redis. Preserve the existing database configuration and data: do not run migrations or seed scripts against the existing database. From the repository root in PowerShell, create the Python environment, install dependencies, and configure Redis for local background work:

```powershell
if (!(Test-Path .venv)) { python -m venv .venv }
.\.venv\Scripts\python.exe -m pip install -r backend/requirements.txt
npm.cmd install --prefix frontend
$env:REDIS_URL = "redis://localhost:6379/0"
if (!(Test-Path backend\.env)) { Copy-Item backend\.env.example backend\.env }
# Edit backend\.env locally: set DATABASE_URL and generate AUTH_SECRET_KEY.
Set-Location backend
..\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```

The PostgreSQL URL must use the existing PostgreSQL database and the `postgresql+psycopg` driver. The backend refuses to start without `DATABASE_URL` and does not fall back to SQLite. Set `AUTH_SECRET_KEY` to a unique random value of at least 32 bytes. Keep `ENVIRONMENT=development` and `AUTH_COOKIE_SECURE=false` for local HTTP; configure `FRONTEND_ORIGIN` for the frontend origin(s) you use.

Do not run migrations or seed scripts against the existing database. Public Administrator self-registration is the normal account-creation path. The optional bootstrap command below writes a user record and is only for controlled provisioning when needed; it prompts for the password and requires an existing school ID. Do not run it as part of read-only authentication testing:

```powershell
Set-Location backend
..\.venv\Scripts\python.exe -m app.provision_admin --full-name "School Administrator" --email admin@school.edu --school-id 1
```

The command securely prompts for a password (12-128 characters); no credentials are hardcoded.

In a second terminal from the repository root

```powershell
npm.cmd run dev --prefix frontend
```

Open http://localhost:5173. The frontend uses `/api` and Vite proxies it to
`http://127.0.0.1:8000`; API documentation is at http://localhost:8000/docs.

For optional background forecasting, start Redis or the installed Redis-compatible service. The worker reads the same PostgreSQL configuration from `backend\.env`. In another terminal from the repository root

```powershell
$env:REDIS_URL = "redis://localhost:6379/0"
Set-Location backend
..\.venv\Scripts\python.exe -m celery -A app.worker:celery worker --pool=solo
```

See [LOCAL_DEVELOPMENT.md](LOCAL_DEVELOPMENT.md) for further setup and the postponed PostgreSQL integration phase. See [PROJECT_STATUS.md](PROJECT_STATUS.md) for the submission summary.

## Data model

| Tables | Purpose |
| --- | --- |
| schools, departments, categories, suppliers | School directory and department assignments |
| items | School-owned item metadata and on_hand/reserved balances |
| item_suppliers | Item-to-supplier links and unit prices |
| stock_ledger | Append-only stock-in and stock-out history |
| monthly_consumption | Departmental monthly consumption observations |
| resource_requests, request_items | Multi-item requests, approval state, reservations and issuance |
| purchase_orders, po_items, receipts | Purchase orders and partial deliveries |
| users | Existing accounts with ADMIN, HOD or TEACHER roles |

Available stock is `items.on_hand - items.reserved`; departments do not own items. Issuing an approved request releases its reservation and records stock-out in one transaction. PostgreSQL row locks serialize stock updates. Read-only reconciliation compares the recorded on-hand balance with net ledger movement and checks approved request reservations separately. Positive differences may indicate missing opening-balance or stock-in history; reconciliation never repairs balances or fabricates ledger entries. Receipt and request references are checked for missing, duplicated or inconsistent ledger entries where source records allow it.

## Authentication architecture

The existing authentication system uses the school-scoped `users` table, Argon2 password hashes, HMAC-signed HttpOnly session cookies, a CSRF cookie/header pair for mutations, origin checks, and server-side role and department authorization. The frontend restores the current session through `/api/auth/me`; API authorization remains on the backend, independent of frontend visibility. No session schema or replacement authentication provider is introduced.

## Security configuration

FastAPI responses set `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, `Permissions-Policy`, and a restrictive CSP. FastAPI's interactive documentation paths omit the CSP so Swagger UI and ReDoc continue to work. Vite development and preview responses set the matching browser headers and a CSP allowing same-origin scripts/assets, the Vite HMR WebSocket in development, and the inline styles required by chart components. The app's HTML requests `noindex, noarchive`; this is appropriate because the SPA contains authenticated school administration views.

HSTS is emitted by FastAPI only when `ENVIRONMENT=production` (or `prod`) and the request is HTTPS. For TLS-terminating reverse proxies, configure HSTS at the trusted proxy or configure Uvicorn to trust forwarded headers only from that proxy; do not trust arbitrary forwarded-protocol headers. Production frontend hosting is not configured in this repository: serve the built `frontend/dist` behind HTTPS and configure the hosting/reverse-proxy layer with the same security headers, CSP and HSTS policy. Do not use Vite's development server or preview server as production hosting.

## Development versus production

For development, use local origins, `ENVIRONMENT=development`, and HTTP-only local cookie settings; Vite proxies `/api` to the backend and its HMR connection is allowed by its development CSP. For production, provide secrets through the backend deployment environment, use a strong unique signing key, set `ENVIRONMENT=production`, set `AUTH_COOKIE_SECURE=true`, allow only the deployed frontend origin in `FRONTEND_ORIGIN`, and serve the frontend and API over HTTPS. Public Administrator self-registration grants global privileges; do not expose it to untrusted access. Do not expose `DATABASE_URL`, `AUTH_SECRET_KEY`, or other backend credentials through `VITE_*` variables: Vite intentionally exposes only variables with that prefix to built frontend code, and `VITE_*` values are public.

## API

| Method | Path | Purpose |
| --- | --- | --- |
| GET | /api/health, /api/summary | Database availability and dashboard totals |
| GET | /api/auth/schools | List schools for account registration |
| GET | /api/auth/schools/{school_id}/departments | List registration departments for one school |
| POST | /api/auth/register | Register by selected school, department and authorized role |
| POST | /api/auth/login | Verify email/password and set signed HttpOnly session/CSRF cookies |
| GET | /api/auth/me | Restore the authenticated user |
| POST | /api/auth/logout | Clear the signed session and CSRF cookies |
| GET, POST, PATCH | /api/users | Administrator-only user management and role/department assignment |
| GET, POST, PUT, DELETE | /api/masters, /api/masters/{kind} | List and manage directory records; deletion is limited to unreferenced departments, categories and suppliers |
| GET, POST | /api/items | List or create items and supplier links |
| PUT, DELETE | /api/items/{id} | Edit or delete items without history |
| POST | /api/movements | Record stock-in or stock-out |
| GET | /api/ledger, /api/reconciliation | History and balance reconciliation |
| GET, POST | /api/requests | List or submit requests |
| POST | /api/requests/{id}/decision | Approve, reject or issue |
| GET, POST | /api/orders | List or create purchase orders |
| POST | /api/orders/{id}/approve | Approve a pending order as an Administrator or HOD |
| POST | /api/receipts | Receive a quantity against an order line |
| GET | /api/consumption | Stock movements and monthly departmental consumption, with optional filters |
| POST | /api/analytics | Calculate item forecasts, with optional school_id, department_id and item_id |

Directory kinds are schools, departments, categories and suppliers. Master-data writes are Administrator-only; deletion is rejected when dependent records exist. Items can be associated with school-scoped suppliers through `item_suppliers`.

Authenticated API requests require the signed session cookie. Mutating requests also require the CSRF cookie value in `X-CSRF-Token`. The API enforces roles and department restrictions independently of the frontend. The existing database supports `ADMIN`, `HOD`, and `TEACHER` roles; it has no account-active flag or per-session revocation table.

## Forecasting

The engine uses the last 12 completed monthly periods. For each month it prefers `monthly_consumption`; when that month has no monthly record, recorded stock-out ledger movements provide evidence. A month with neither source remains unknown, not zero. Forecasts, holdout metrics, shortage flags and reorder quantities are withheld until all 12 periods are observed. With sufficient history, the first ten months train the models and the final two are the chronological holdout. A shared three-month moving-average baseline is compared with additive-trend exponential smoothing when at least four training months have nonzero usage. MAE selects the model; WAPE is undefined when held-out demand sums to zero. LightGBM is omitted because twelve monthly observations per item provide limited training data.

Lead-time demand is derived from the selected monthly estimate. Confirmed and partially received orders count only when their expected dates fall within the lead-time horizon. Suggested quantities use lead-time demand plus safety stock, less available and incoming stock, subject to minimum order size. Underutilisation is measured as the latest three recorded months of consumption compared with 20% of current on-hand stock; incomplete recent coverage is not treated as zero.

## Verification

Run backend tests from the backend directory

```powershell
..\.venv\Scripts\python.exe -m pytest
```

Run the frontend build from the root

```powershell
npm.cmd run build --prefix frontend
```

Focused isolated tests cover registration and role access, schema mappings, master-data CRUD and supplier links, reconciliation, historical-data sufficiency, and forecasting. PostgreSQL row-lock concurrency and live-database reconciliation remain unverified without an approved dedicated test database. Do not point write tests at the existing application database.

