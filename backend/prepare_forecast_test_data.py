"""Prepare one synthetic forecasting example in school_inventory_test only.

Run with --check-imports to check dependencies without connecting.
Run with --apply to create the isolated example. No migrations or workers are used.
"""
import argparse
import os
import sys
import types
from datetime import date
from pathlib import Path

import psycopg
from dotenv import dotenv_values
from sqlalchemy import create_engine, inspect, select, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import DeclarativeBase, Session, configure_mappers
from sqlalchemy.pool import NullPool


class TestBase(DeclarativeBase):
    pass


def load_models():
    # Import the current mappings without constructing the application's live engine.
    db_module = types.ModuleType("app.db")
    db_module.Base = TestBase
    sys.modules["app.db"] = db_module
    from app import models
    from app.services.forecasting import forecast_item

    configure_mappers()
    return models, forecast_item


def test_database_url():
    local = dotenv_values(Path(__file__).resolve().parent / ".env")
    raw = os.environ.get("TEST_DATABASE_URL") or local.get("TEST_DATABASE_URL")
    if raw:
        url = make_url(raw)
        if url.database != "school_inventory_test":
            raise ValueError("Invalid test database name")
    else:
        raw = os.environ.get("DATABASE_URL") or local.get("DATABASE_URL")
        if not raw:
            raise ValueError("Database configuration missing")
        url = make_url(raw).set(database="school_inventory_test")
    if url.get_backend_name() != "postgresql" or not url.host or not url.username:
        raise ValueError("Explicit PostgreSQL host and user required")
    allowed = {"sslmode", "sslrootcert", "sslcert", "sslkey", "application_name"}
    if set(url.query) - allowed:
        raise ValueError("Unsupported connection options")
    return url


def test_connection():
    url = test_database_url()

    def connect():
        connection = psycopg.connect(
            host=url.host, port=url.port or 5432, user=url.username,
            password=url.password, dbname="school_inventory_test",
            connect_timeout=5, **dict(url.query),
        )
        try:
            with connection.cursor() as cursor:
                cursor.execute("SELECT current_database()")
                if cursor.fetchone()[0] != "school_inventory_test":
                    raise RuntimeError("Database identity mismatch")
            connection.rollback()
            return connection
        except BaseException:
            connection.close()
            raise

    return create_engine("postgresql+psycopg://", creator=connect, poolclass=NullPool)


def prepare(models, forecast_item, apply):
    engine = test_connection()
    try:
        with engine.begin() as connection:
            if connection.scalar(text("SELECT current_database()")) != "school_inventory_test":
                raise RuntimeError("Database identity mismatch")
            print("Database identity verified: school_inventory_test")
            tables = [
                models.School.__table__, models.Department.__table__,
                models.Category.__table__, models.Item.__table__,
                models.MonthlyConsumption.__table__, models.Ledger.__table__,
                models.Supplier.__table__, models.Order.__table__, models.OrderLine.__table__,
            ]
            existing = {table.name for table in tables if inspect(connection).has_table(table.name)}
            if not apply:
                print("Preview only. Required tables missing:", len(tables) - len(existing))
                print("Run with --apply to create the synthetic example.")
                return
            TestBase.metadata.create_all(connection, tables=tables)
            if connection.scalar(text("SELECT current_database()")) != "school_inventory_test":
                raise RuntimeError("Database identity mismatch")
            with Session(bind=connection) as db:
                marker = "Synthetic Forecast Demo - Test Only"
                if db.scalar(select(models.School.id).where(models.School.name == marker)) is not None:
                    raise RuntimeError("Synthetic school already exists; no changes made")
                school = models.School(name=marker)
                db.add(school)
                db.flush()
                department = models.Department(school_id=school.id, name="Synthetic Science")
                category = models.Category(school_id=school.id, name="Synthetic Supplies")
                db.add_all([department, category])
                db.flush()
                item = models.Item(
                    school_id=school.id, category_id=category.id, name="Synthetic Lab Kits",
                    unit="kits", on_hand=20, reserved=2, lead_days=30,
                    safety=8, reorder=10, minimum=10,
                )
                db.add(item)
                db.flush()
                today = date.today()
                current = today.year * 12 + today.month - 1
                quantities = [14, 16, 18, 17, 20, 19, 22, 21, 23, 24, 22, 25]
                for offset, quantity in zip(range(12, 0, -1), quantities):
                    year, month = divmod(current - offset, 12)
                    db.add(models.MonthlyConsumption(
                        school_id=school.id, department_id=department.id, item_id=item.id,
                        consumption_month=date(year, month + 1, 1), quantity_used=quantity,
                    ))
                db.flush()
                result = forecast_item(db, item)
                if result["observed_months"] != 12 or result["history_status"] != "sufficient":
                    raise RuntimeError("Forecast history validation failed")
                school_id, item_id = school.id, item.id
                db.commit()
        print("Synthetic example committed. School ID:", school_id, "Item ID:", item_id)
        print("Verified 12 months, with 10 training and 2 holdout observations.")
    finally:
        engine.dispose()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check-imports", action="store_true")
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    try:
        models, forecast_item = load_models()
        if args.check_imports:
            print("Model mappings and forecasting imports validated.")
            return 0
        prepare(models, forecast_item, args.apply)
        return 0
    except Exception as exc:
        # Connection and SQL errors can contain credentials or connection details.
        print("Stopped safely:", type(exc).__name__, "(no connection details displayed)")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
