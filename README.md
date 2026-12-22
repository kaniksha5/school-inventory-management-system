# School Inventory and Resource Planning

A FastAPI and React application for school stock, requests, procurement and demand planning.

## Scope and limitations

The application includes transactional business workflows and a demonstration dataset. User authentication and role-based access are not implemented. The API exposes all operations to its callers, so this build is unsuitable for public or operational deployment. PostgreSQL row-lock behavior and Redis scheduling have not been verified against running services in this environment.

## Stack

React, TypeScript, Tailwind CSS, Recharts and Vite on the client. FastAPI, SQLAlchemy, PostgreSQL and Alembic on the server. Pandas and Statsmodels provide forecasting, and Celery uses Redis for scheduled jobs.

## Run locally

For the submission demonstration, use the separate SQLite development database. PostgreSQL remains the default for other environments.

Install Python 3.12 or newer and Node.js 22.13 or newer. From the repository root in PowerShell

```powershell
if (!(Test-Path .venv)) { python -m venv .venv }
.\.venv\Scripts\python.exe -m pip install -r backend/requirements.txt
npm.cmd install --prefix frontend
$env:DATABASE_URL = "sqlite:///school-development.db"
$env:REDIS_URL = "redis://localhost:6379/0"
Set-Location backend
..\.venv\Scripts\python.exe -m alembic upgrade head
..\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8765
```

The existing development database contains demo data. For a new, empty database only, run `..\.venv\Scripts\python.exe -m app.seed` from the backend directory before starting the API.

In a second terminal from the repository root

```powershell
$env:VITE_API_URL = "http://localhost:8765/api"
npm.cmd run dev --prefix frontend
```

Open http://localhost:5173. API documentation is at http://localhost:8765/docs.

For optional background forecasting, start Redis or the installed Redis-compatible service. In another terminal from the repository root

```powershell
$env:DATABASE_URL = "sqlite:///school-development.db"
$env:REDIS_URL = "redis://localhost:6379/0"
Set-Location backend
..\.venv\Scripts\python.exe -m celery -A app.worker:celery worker --pool=solo
```

See [LOCAL_DEVELOPMENT.md](LOCAL_DEVELOPMENT.md) for further setup and the postponed PostgreSQL integration phase. See [PROJECT_STATUS.md](PROJECT_STATUS.md) for the submission summary.

## Data model

| Tables | Purpose |
| --- | --- |
| schools, departments, categories, suppliers | Inventory directory |
| items, balances | Item metadata and current stock |
| stock_transactions | Append-only application ledger |
| resource_requests | Single-item requests and approval state |
| purchase_orders, purchase_order_items, goods_receipts | Orders and partial deliveries |
| forecast_results, reorder_recommendations | Saved forecast outputs and recommendations |

The balance stores cumulative stock-in as on_hand and cumulative stock-out as used. Available stock is on_hand minus used minus reserved. Issuing an approved request releases its reservation and records stock-out in one transaction. PostgreSQL row locks serialize balance updates. Reconciliation compares balances with ledger totals and approved requests. Ledger entries have no update or delete API.

## API

| Method | Path | Purpose |
| --- | --- | --- |
| GET | /api/health, /api/summary | Database availability and dashboard totals |
| GET, POST | /api/masters, /api/masters/{kind} | List or add directory records |
| GET, POST | /api/items | List or create items |
| PUT, DELETE | /api/items/{id} | Edit or delete items without history |
| POST | /api/movements | Record stock-in or stock-out |
| GET | /api/ledger, /api/reconciliation | History and balance reconciliation |
| GET, POST | /api/requests | List or submit requests |
| POST | /api/requests/{id}/decision | Approve, reject or issue |
| GET, POST | /api/orders | List or create confirmed orders |
| POST | /api/receipts | Receive a quantity against an order line |
| GET | /api/consumption | Monthly and departmental usage, with optional start and end dates |
| POST | /api/analytics | Calculate and save forecasts, with optional school_id, department_id and item_id |

Directory kinds are schools, departments, categories and suppliers.

## Forecasting

The engine aggregates stock-out quantities over the last 12 complete months. It trains on the first ten months and evaluates on the final two without shuffling. A three-month moving average is compared with additive-trend exponential smoothing when at least four training months have usage. MAE selects the model. WAPE is undefined when actual demand sums to zero. Sparse data falls back to the moving average. LightGBM is omitted because twelve monthly observations per item provide limited training data.

Lead-time demand is derived from the monthly estimate. Confirmed and partially received orders count only when their expected dates fall within the relevant horizon. Suggested quantities include a month of coverage, lead-time demand and safety stock, less available and incoming stock, subject to minimum order size. Underutilisation compares three months of consumption against 20% of stock currently held. The forecast error metrics describe the holdout period.

For demo item 1, the observed moving-average holdout MAE was 4.00 and WAPE 22.22%. Exponential smoothing scored MAE 4.29 and WAPE 23.82%. Results depend on the seed date.

## Verification

Run backend tests from the backend directory

```powershell
..\.venv\Scripts\python.exe -m pytest
```

Run the frontend build from the root

```powershell
npm.cmd run build --prefix frontend
```

The previous development pass recorded nine passing backend tests, two passing frontend tests, and successful lint, TypeScript and build checks. A live Celery forecast completed for 18 items using Redis and the separate SQLite development database. PostgreSQL integration and concurrency remain unverified. Today's submission check covered screen visibility only.

