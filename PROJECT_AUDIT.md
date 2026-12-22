# Project audit

## Summary

The local demonstration application works for the tested inventory, request, procurement and forecasting workflows. It is not production-ready. PostgreSQL and Redis were unavailable from the audit environment, and role-specific functionality remains incomplete.

## Modules

| Module | Status | Evidence |
| --- | --- | --- |
| Inventory | Functional in SQLite tests | Create, read, edit, delete unused items, stock-in and stock-out |
| Requests | Functional business workflow | Approval reserves stock, insufficient stock is rejected, issuance records an outflow |
| Procurement | Functional business workflow | Multiple order lines supported, partial and full receipts tested |
| Ledger | Functional in tested flows | Reconciliation passed; PostgreSQL append-only trigger migration exists |
| Forecasting | Functional | Ledger-derived monthly series, moving average and exponential smoothing, holdout scoring and reorder calculations |
| Dashboard | Partial | Seven navigation views and live overview metrics rendered; live forecast chart rendered |
| Background jobs | Partial | Celery task executed directly with an isolated database; broker delivery and scheduling unverified |
| Authentication and roles | Incomplete | No role-specific dashboards or account management were present in the prior implementation. Access-control testing was outside this audit's permitted scope. |

## Execution results

- Backend: 8 pytest tests passed. Added isolated HTTP workflow, forecast and migration tests. SQLite foreign keys were enabled for the HTTP tests.
- Frontend: TypeScript no-emit check and Vite production build passed.
- Frontend unit tests and ESLint were unavailable. No test or lint scripts are configured.
- Browser: overview displayed 18 items, 630 available units, 6 pending requests and 6 active orders. Forecast results and chart rendered from the API. Multi-line order entry was checked without saving.
- Migration: Alembic head 002. Fresh SQLite migration, table presence, foreign key definitions and the balance check constraint passed.
- PostgreSQL: configured default connection failed with OperationalError. PostgreSQL migrations, trigger execution, concurrent row locking and live transactions remain unverified.
- Redis: connection timed out. Broker delivery and Celery Beat execution remain unverified. The task's forecasting computation passed when invoked directly.
- Browser preview uses the existing SQLite demo database. It is not evidence of PostgreSQL connectivity.

## Fixes

- Corrected multi-line order entry so a saved line does not require an extra line.
- Restricted department choices to the selected school and corrected decimal price entry.
- Added item selection and holdout scores to the forecast chart, respecting active filters.
- Converted database integrity conflicts to HTTP 409 responses.
- Added HTTP workflow, migration and direct worker execution checks.
- Added service connectivity and forecast evaluation scripts.

## Forecast evaluation

Calculated on the current demonstration database across 18 items. Values are unweighted means of per-item holdout metrics, using ten training months and two test months.

| Model | Mean MAE | Mean WAPE |
| --- | --- | --- |
| Moving average | 4.046 | 21.34% |
| Exponential smoothing | 4.166 | 21.96% |

The model selection chose moving average for 8 items and exponential smoothing for 10. Results vary with the data. LightGBM is not implemented. Each item has only 12 monthly observations, so the existing dataset is limited for a separate tree model.

## Remaining gaps

- Role-specific dashboards, user management and authentication remain unimplemented.
- Department consumption charts, anomaly detection, seasonal peak reporting, date-range chart filtering and a full notification interface are incomplete.
- Forecasts provide holdout error and a lead-time shortage estimate. They do not provide probabilistic uncertainty intervals or time-phased incoming-stock simulation.
- Directory records can be added and listed, but editing and deletion are incomplete.
- The first migration uses live model metadata. Future schema changes should use explicit versioned migration operations.
- PostgreSQL and Redis require live verification before deployment.
- The frontend bundle exceeds Vite's default size warning threshold.

## Local URLs

- Frontend [School Inventory](http://localhost:5173/)
- Backend [API documentation](http://localhost:8765/docs)

These URLs refer to the running local preview. The standard setup in README.md uses port 8000.

## Reproduce

From the backend directory, run the virtual environment's Python with `-m pytest -v`, `check_services.py` and `evaluate_forecasts.py`. Set DATABASE_URL and REDIS_URL for the desired environment. Forecast evaluation rolls back generated records.

From the repository root, run `npm.cmd run build --prefix frontend`.

