# School Inventory — FSD and AI/ML acceptance

## Decision

**Acceptance pending.** Isolated application and forecasting checks passed. Live PostgreSQL data coverage, PostgreSQL concurrency and the Redis/Celery forecast round trip remain unverified. No live records, schema, authentication or configuration were changed. No migrations or seed scripts were run.

Status labels below distinguish isolated test evidence from live verification. An isolated pass does not establish production database correctness.

## Functional requirements

| Requirement | Status | Evidence and limits |
|---|---|---|
| ADMIN, HOD, TEACHER and school/department/item/category/supplier management | IMPLEMENTED AND TESTED | Isolated HTTP/workflow tests passed, including role restrictions and master-data operations. Live records not checked. |
| Item lead time, safety stock, reorder level, minimum order quantity; available = on hand − reserved | IMPLEMENTED AND TESTED | Isolated inventory and forecast tests passed. |
| Stock-in/out, append-only ledger and reconciliation | IMPLEMENTED, LIVE VERIFICATION PENDING | Service locks item rows and appends movements; isolated tests passed. PostgreSQL concurrent IN/OUT and ledger consistency remain unverified. |
| Multi-item requests, HOD approval/rejection, reservation and issue | IMPLEMENTED, LIVE VERIFICATION PENDING | Service locks request and item rows and checks availability before reserving. Isolated workflow tests passed; PostgreSQL atomic concurrent reservation remains unverified. |
| Purchase orders, partial deliveries, receipt ledger and pending quantities | IMPLEMENTED, LIVE VERIFICATION PENDING | Isolated partial-receipt workflow passed. PostgreSQL receipt concurrency and ledger checks remain pending. |
| Staff authorises purchase orders | NEEDS MENTOR CONFIRMATION | No STAFF role in the current role mapping or model constraint. See authorization below. |

## Procurement authorization decision

In `backend/app/api/routes/procurement.py`, Administrator creates orders and records receipts. Administrator and HOD may approve orders. HOD approval is scoped using the HOD's department school. Teachers receive an empty order list and cannot approve or receive. The Administrator path does not restrict approval to one school. No Staff role is supported by `UserRole` or the model's role constraint in `backend/app/models.py`.

**Mentor decision required:** confirm whether the current Administrator/HOD approval policy is acceptable or approve a separate Staff role and its authorization/schema design. No permissions or constraints were changed.

## Sample dataset

- Target: up to five schools, twelve consecutive completed months per relevant item/department series, first ten months for training and last two for testing.
- `backend/app/sample_consumption.py` previews twelve months for one explicitly selected school/item/department, requires `--apply` to insert, and refuses overlapping months. It does not establish complete five-school coverage.
- `backend/app/seed.py` contains legacy assumptions including `School.demo`, item-level department and ledger actor fields that do not match the current models. Do not run it against the existing database.
- **INCOMPLETE:** the legacy multi-school generator is incompatible with the current mappings. The single-series preview utility does not generate full coverage. The school creation route in `backend/app/api/routes/masters.py` checks the five-school limit.
- Read-only live inspection attempted through the configured SQLAlchemy engine failed with `OperationalError`. Database identity, school count, item/department coverage, missing months and actual quantities could not be verified. No records were inserted.
- Status: **IMPLEMENTED, LIVE VERIFICATION PENDING** for actual coverage. The sample generator alone does not prove the dataset is complete.
- Safe next step: after approval, prepare a separate disposable PostgreSQL database and a fixture generator using the current mapped columns. Generate twelve distinct consecutive completed months per selected school/item/department, validate school ownership, check duplicates and gaps, and keep generated records out of the live database. Do not run the legacy seed script.

## Forecasting and evaluation

| Requirement | Status | Evidence |
|---|---|---|
| Historical preprocessing and missing-month handling | IMPLEMENTED AND TESTED | Isolated tests passed. Monthly consumption is preferred; stock-out ledger fills missing months without double counting. Missing months remain unknown. |
| Moving Average baseline and Statsmodels | IMPLEMENTED AND TESTED | Three-month moving average and additive-trend Statsmodels exponential smoothing. The first ten observations train the holdout model; the last two are held out. |
| MAE, WAPE and model comparison | IMPLEMENTED AND TESTED | Isolated tests passed. WAPE is a ratio and is undefined when actual demand sums to zero. Best model is selected by MAE. |
| Shortages, reorder, MOQ and incoming orders | IMPLEMENTED AND TESTED | Isolated tests passed for confirmed/partial outstanding deliveries within lead time and minimum order quantity. Live dataset results pending. |
| Underutilisation | IMPLEMENTED AND TESTED | Tests cover the strict three-month consumption threshold below 20% of on-hand stock and stale-history handling. |
| Real dataset accuracy and non-improvement | IMPLEMENTED, LIVE VERIFICATION PENDING | Live database unavailable for this check. No live MAE/WAPE or model superiority can be reported. |

### Isolated numerical checks

These are computed from synthetic input, **not school data**. WAPE is shown as a percentage here.

| Twelve observations | Holdout actual | Moving average MAE / WAPE | Statsmodels MAE / WAPE | Result |
|---|---|---|---|---|
| 10 through 21 | 20, 21 | 2.5 / 12.20% | 0 / 0% | Statsmodels better |
| 10 through 19, then 18, 18 | 18, 18 | 0 / 0% | 2.5 / 13.89% | Moving average better |
| Twelve values of 10 | 10, 10 | 0 / 0% | 0 / 0% | Tie |

The service suppresses forecasts for missing months and falls back to the baseline if there are fewer than four nonzero training months or a fitting error. A two-month holdout is limited evidence of future accuracy.

## PostgreSQL integration

**NOT VERIFIED.** The configured engine returned `OperationalError` during a read-only connection attempt. `TEST_DATABASE_URL` was not configured. No live database writes were attempted.

Existing opt-in tests cover PostgreSQL transactions and concurrent stock-outs. They do not by themselves establish concurrent stock-in plus stock-out, concurrent HOD reservations or concurrent partial receipts. Extend isolated PostgreSQL coverage for these cases, verify nonnegative available stock and reconcile ledger, receipt and outstanding quantities before acceptance.

Configure a separate database named `school_inventory_test` with a distinct test user. Set `TEST_DATABASE_URL` in the test shell to a PostgreSQL SQLAlchemy URL using that user. Keep the password out of source control and logs. Confirm `current_database()` is `school_inventory_test` and that the URL cannot target `school_inventory` before running opt-in tests. Some tests create schemas and test tables; authorize these only in the disposable test database.

## Redis and Celery

**NOT VERIFIED.** Redis PING returned `TimeoutError`. No Celery forecast job was submitted. `TEST_REDIS_URL` was not configured, so the worker round-trip test was skipped.

`backend/app/worker.py` calls the shared `forecast_item` service. Its task opens a session and reads items; no stock or purchase-order update is present in that task. The job routes require Administrator and report pending/success/failure. End-to-end worker completion, status, results and absence of side effects need live verification.

Restore Redis connectivity and start a worker on the `school_inventory` queue. Use a separately authorized test Redis database and isolated PostgreSQL test configuration for worker tests. Verify the worker points to the intended test database before submitting forecast jobs.

## Tests actually executed

| Command scope | Result |
|---|---|
| `backend/tests/test_forecast_planning.py`, `backend/tests/test_forecasting.py` | 10 passed |
| `backend/tests/test_workflows.py`, `backend/tests/test_inventory_workflows.py`, `backend/tests/test_requirement_workflows.py` | 8 passed, 1 skipped, 1 deprecation warning |
| PostgreSQL tests in `test_service_integration.py` and `test_inventory_workflows.py`, selected explicitly | 2 skipped |
| Redis worker round trip in `test_service_integration.py` | 1 skipped |

Totals across invocations are **18 passed, 0 failed, 4 skipped**. One PostgreSQL test was selected twice, so there are **3 distinct skipped tests**. Passing workflow fixtures use isolated SQLite; they do not prove PostgreSQL locking. The separate forecasting numerical checks above also ran successfully.

## Remaining tasks and mentor approval

1. Restore access to the intended PostgreSQL database and run read-only identity and coverage checks. Confirm twelve consecutive months, school/department consistency and item coverage; document gaps.
2. Confirm the Staff authorization discrepancy with the mentor before changing roles or permissions.
3. Configure the disposable PostgreSQL test database and run the opt-in tests. Add the missing concurrent mixed-movement, reservation and partial-receipt cases.
4. Restore Redis and verify worker submission, execution, status and results against isolated services.
5. Run read-only evaluation on the verified dataset and record per-model held-out MAE/WAPE and cases of non-improvement.
6. Review the evidence and approve only after the pending checks pass.

## Inspection scope

Inspected `backend/app/models.py`, `db.py`, `inventory.py`, `resource_requests.py`, `procurement.py`, `api/routes/procurement.py`, `api/routes/requests.py`, `api/routes/analytics.py`, `api/routes/jobs.py`, `worker.py`, `sample_consumption.py`, `seed.py`, `evaluate_forecasts.py`, `check_services.py`, `check_jobs.py`, the Python files under `backend/app/services/forecasting/`, and the test files listed above. The only project file added for this review is this report.
