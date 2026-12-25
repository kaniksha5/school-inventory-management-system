# PostgreSQL and Redis validation

## Findings

PostgreSQL 19 is installed on Windows. Service `postgresql-x64-19` is stopped and configured for automatic startup. The installed configuration specifies port 5432. The application connection to localhost:5432 was refused. An attempted service start failed because this process could not open the Windows service. The underlying reason the service stopped is unknown.

Memurai is installed and running on port 6379. The host-side Redis client and Celery worker connected successfully. The restricted command environment timed out, which explains the earlier misleading Redis result.

The API currently uses PostgreSQL at `localhost:5432/school_inventory` and the Redis-compatible service at `localhost:6379/0`. There is no automatic SQLite fallback. Existing demo files were preserved and are not used by the running API.

## Start PostgreSQL

Open PowerShell as Administrator and run

```powershell
Get-Service -Name postgresql-x64-19
Start-Service -Name postgresql-x64-19
Get-Service -Name postgresql-x64-19
```

If startup fails, inspect the PostgreSQL service and its startup logs in Windows Event Viewer or the installed PostgreSQL data directory. Do not reinitialize the existing data directory. Resolve the service startup error before continuing.

Use the installed psql command to check whether the application database already exists

```powershell
psql -h localhost -p 5432 -U postgres -d postgres -c "SELECT datname FROM pg_database WHERE datname = 'school_inventory';"
```

If the database is absent, create it with your approved database owner. For an existing installation, use its existing database and owner. The connection URL must match those values.

From the repository root, set the application environment variables in each terminal

```powershell
$env:DATABASE_URL = "postgresql+psycopg://USER:PASSWORD@localhost:5432/school_inventory"
$env:REDIS_URL = "redis://localhost:6379/0"
```

Replace the placeholders with the actual connection details. URL-encode special characters in the password. Avoid committing connection strings.

From the backend directory run

```powershell
..\.venv\Scripts\python.exe check_services.py
..\.venv\Scripts\python.exe -m alembic current
..\.venv\Scripts\python.exe -m alembic upgrade head
..\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```

Review and back up any existing operational database before applying migrations. The demo seed is optional and requires an empty database.

Start the worker and scheduler in separate terminals with the same environment variables

```powershell
..\.venv\Scripts\python.exe -m celery -A app.worker:celery worker --pool=solo
..\.venv\Scripts\python.exe -m celery -A app.worker:celery beat
```

From the frontend directory run

```powershell
npm.cmd run dev
```

Vite proxies the central frontend API path `/api` to `http://127.0.0.1:8000`.

## Verification

The standard test suite includes isolated SQLite unit tests inherited from the project. They do not establish PostgreSQL behavior.

For PostgreSQL integration testing, set `TEST_DATABASE_URL` to a dedicated PostgreSQL test database with permission to create schemas. The test creates its schema inside a transaction and rolls it back. For Redis testing, start the worker and set `TEST_REDIS_URL` to its Redis URL.

```powershell
$env:TEST_DATABASE_URL = "postgresql+psycopg://USER:PASSWORD@localhost:5432/school_inventory_test"
$env:TEST_REDIS_URL = $env:REDIS_URL
..\.venv\Scripts\python.exe -m pytest -v
..\.venv\Scripts\python.exe check_jobs.py --forecast
```

The forecast job writes forecast and recommendation records to the configured application database. Run it against the intended environment. The API provides POST /api/jobs/forecasts and GET /api/jobs/{job_id} for queueing and status. The Forecasting page exposes the same workflow.

## Results from this development pass

- PostgreSQL connection refused. Alembic upgrade failed before applying migrations.
- Windows service startup was denied by the operating system.
- Redis-compatible worker ping passed on the host.
- A real forecast task reached the worker and returned FAILURE because PostgreSQL was unavailable.
- The frontend displayed the failed job status and database-unavailable message.
- Eight existing tests passed. The opt-in Redis integration test passed on the host. The PostgreSQL integration test was skipped.
- TypeScript and the frontend build passed.
- Role-based functionality, authentication and access-control testing remain incomplete. These security-related implementation and testing tasks were outside the permitted scope of this pass.

