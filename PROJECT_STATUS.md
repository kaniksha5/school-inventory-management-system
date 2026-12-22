# School Inventory and Predictive Resource Planning

## Problem statement

Schools need a consistent way to track departmental stock, requests, approvals and purchase deliveries. Manual records make it difficult to identify shortages and plan replenishment.

## Proposed solution

A centralized web application records stock movements and reservations, manages purchase orders and uses historical consumption to estimate demand and recommend replenishment.

## Technology stack

- Frontend — React, TypeScript, Tailwind CSS, Recharts and Vite
- Backend — FastAPI, SQLAlchemy and Alembic
- Data — SQLite for the local demonstration, with PostgreSQL as the intended integration database
- Forecasting — Pandas, Statsmodels, moving average, MAE and WAPE
- Background jobs — Celery and Redis-compatible Memurai

## System architecture

The React dashboard calls FastAPI REST endpoints. SQLAlchemy stores inventory, requests, receipts, ledger entries and forecast results in the configured database. The forecasting module reads ledger history and calculates recommendations. Celery can run forecasts through Redis and report job status to the dashboard.

## Implemented modules

- Inventory directory, item management, stock levels and low-stock indicators
- Append-only application ledger for stock-in and stock-out
- Teacher requests, HOD decisions, automatic reservations and staff issuance
- Purchase orders, partial receipts and completion tracking
- Forecast comparison, holdout metrics, shortage estimates and reorder suggestions
- Administrator, HOD, Teacher and Staff workspace views
- Departmental consumption charts and background forecast status

## Current limitations

- The workspace selector is a local demonstration feature. User login and backend permission enforcement are incomplete.
- PostgreSQL installation repair and live PostgreSQL integration are postponed. The demonstration uses a separate SQLite database.
- PostgreSQL row locking and concurrent transactions remain unverified. Forecasts are estimates based on available history.
- This submission-day check confirmed screen visibility and workspace navigation. No automated test suite was run today.

## Tomorrow's testing plan

1. Run backend tests and frontend tests, lint, TypeScript and the production build.
2. Exercise inventory changes, stock movements, request approval and issuance, and partial purchase receipts.
3. Check forecasting metrics, shortage recommendations and Celery job completion.
4. Record failures and rerun affected checks after fixes.
5. Track PostgreSQL integration and authentication as separate outstanding work.
