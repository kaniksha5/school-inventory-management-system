# Local development

PostgreSQL remains the default database. SQLite is available through an explicit development connection URL. The development database lives in the project folder and is separate from the PostgreSQL cluster.

Install the Python and frontend dependencies using the commands in [README.md](README.md) before starting.

## Start the development environment

From the repository root, in PowerShell

```powershell
$env:DATABASE_URL = "sqlite:///school-development.db"
$env:REDIS_URL = "redis://localhost:6379/0"
Set-Location backend
..\.venv\Scripts\python.exe -m alembic upgrade head
```

For a new, empty development database only, add sample data with

```powershell
..\.venv\Scripts\python.exe -m app.seed
```

Start the API

```powershell
..\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8765
```

In another terminal from the repository root

```powershell
$env:VITE_API_URL = "http://localhost:8765/api"
npm.cmd run dev --prefix frontend
```

For the worker, open another terminal from the repository root and use the same database and Redis URLs as the API

```powershell
$env:DATABASE_URL = "sqlite:///school-development.db"
$env:REDIS_URL = "redis://localhost:6379/0"
Set-Location backend
..\.venv\Scripts\python.exe -m celery -A app.worker:celery worker --pool=solo
```

Open http://localhost:5173. The existing local preview uses the separate school-development.db file. The workspace selector changes the displayed workflow. It does not authenticate a person or enforce access restrictions.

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

## PostgreSQL integration phase

Use the existing PostgreSQL installation after it has been repaired. Set DATABASE_URL to the intended PostgreSQL connection string in every process. No automatic fallback is configured.

PostgreSQL validation still needs to cover

- Alembic migrations and foreign keys on PostgreSQL.
- Row-level locking during concurrent approvals, stock movements and receipts.
- The append-only ledger trigger and balance constraints.
- Concurrent transaction rollback and reconciliation.
- The PostgreSQL service integration test using a dedicated TEST_DATABASE_URL.

SQLite tests exercise the business workflows. SQLite does not establish PostgreSQL row-lock behavior. The PostgreSQL data directory was not modified during development.

## Remaining work

The role views support local workflow demonstrations. Authentication, backend authorization, account management and access-control validation remain unimplemented. The application should not be deployed for operational use until those requirements are addressed.

The historical peak and unusual-month indicators use monthly consumption values. Forecast uncertainty is represented by holdout error. PostgreSQL concurrency and production integration remain unverified.

