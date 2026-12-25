import os
import subprocess
import sys
from pathlib import Path

import pytest


def test_inventory_movements_and_reconciliation_in_isolated_sqlite():
    check = r"""
import sys
import types

from sqlalchemy import BigInteger, create_engine, func, select
from sqlalchemy.ext.compiler import compiles
from sqlalchemy.orm import DeclarativeBase, Session

db_module = types.ModuleType("app.db")

class Base(DeclarativeBase):
    pass

db_module.Base = Base
db_module.get_db = lambda: None
sys.modules["app.db"] = db_module

@compiles(BigInteger, "sqlite")
def compile_bigint_for_sqlite(type_, compiler, **kwargs):
    return "INTEGER"

from app.models import (
    Category,
    Department,
    Item,
    Ledger,
    MonthlyConsumption,
    Order,
    OrderLine,
    Receipt,
    Request,
    RequestItem,
    School,
    Supplier,
    User,
)
from app.inventory import InventoryError, available, record_movement, reconciliation
from app.main import change_balance

engine = create_engine("sqlite://")
tables = [
    School.__table__,
    Department.__table__,
    Category.__table__,
    Supplier.__table__,
    User.__table__,
    Item.__table__,
    Ledger.__table__,
    MonthlyConsumption.__table__,
    Request.__table__,
    RequestItem.__table__,
    Order.__table__,
    OrderLine.__table__,
    Receipt.__table__,
]
Base.metadata.create_all(engine, tables=tables)

with Session(engine, expire_on_commit=False) as db:
    db.add_all([
        School(id=1, name="Test School"),
        School(id=2, name="Other School"),
        Category(id=1, school_id=1, name="Supplies"),
        Department(id=1, school_id=1, name="Science"),
        Department(id=2, school_id=2, name="Other school"),
    ])
    db.flush()
    stock_item = Item(
        id=1, name="Paper", school_id=1, category_id=1, unit="ream",
        on_hand=10, reserved=2,
    )
    opening_item = Item(
        id=2, name="Pencils", school_id=1, category_id=1, unit="box",
        on_hand=5, reserved=0,
    )
    unknown_item = Item(
        id=3, name="Markers", school_id=1, category_id=1, unit="box",
        on_hand=4, reserved=0,
    )
    db.add_all([stock_item, opening_item, unknown_item])
    db.commit()

    change_balance(db, item_id=1, reserve=2)
    db.commit()
    assert db.get(Item, 1).reserved == 4
    assert available(db.get(Item, 1)) == 6

    incoming = record_movement(
        db, item_id=1, quantity=3, kind="IN", user_id=10,
        department_id=1, notes="delivery",
    )
    assert incoming.kind == "IN"
    assert incoming.notes == "delivery"
    db.commit()
    assert db.get(Item, 1).on_hand == 13
    assert available(db.get(Item, 1)) == 9

    outgoing = record_movement(
        db, item_id=1, quantity=7, kind="OUT", user_id=10,
        department_id=1,
    )
    db.commit()
    assert outgoing.kind == "OUT"
    assert db.get(Item, 1).on_hand == 6
    assert available(db.get(Item, 1)) == 2
    assert db.scalar(select(func.count()).select_from(Ledger)) == 2

    try:
        record_movement(db, item_id=1, quantity=5, kind="OUT", user_id=10)
    except InventoryError as error:
        assert "Insufficient" in str(error)
        db.rollback()
    else:
        raise AssertionError("An overdrawn stock-out was accepted")
    assert db.get(Item, 1).on_hand == 6
    assert available(db.get(Item, 1)) >= 0
    assert db.scalar(select(func.count()).select_from(Ledger)) == 2

    try:
        record_movement(
            db, item_id=1, quantity=1, kind="IN", user_id=10,
            department_id=2,
        )
    except InventoryError as error:
        assert "school" in str(error)
        db.rollback()
    else:
        raise AssertionError("A cross-school department movement was accepted")

    db.add(Ledger(
        id=900, school_id=1, item_id=3, kind="ADJUSTMENT",
        quantity=1, user_id=10,
    ))
    db.commit()

    result = {row["item_id"]: row for row in reconciliation(db)}
    assert result[1]["ledger_in"] == 3
    assert result[1]["ledger_out"] == 7
    assert result[1]["difference"] == 10
    assert result[1]["potential_missing_opening_balance_history"] is True
    assert result[1]["consistent"] is False
    assert result[2]["potential_missing_opening_balance_history"] is True
    assert result[3]["unknown_movements"] == [
        {"kind": "ADJUSTMENT", "quantity": 1}
    ]
    assert result[3]["potential_missing_opening_balance_history"] is False
    assert result[3]["consistent"] is False
"""
    backend = Path(__file__).resolve().parents[1]
    result = subprocess.run(
        [sys.executable, "-c", check],
        cwd=backend,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr


@pytest.mark.skipif(
    not os.environ.get("TEST_DATABASE_URL"),
    reason="Set TEST_DATABASE_URL to the school_inventory_test PostgreSQL database",
)
def test_postgresql_concurrent_stock_outs_are_serialized():
    check = r"""
import os
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from uuid import uuid4

from sqlalchemy import create_engine, select, func, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session
from sqlalchemy.orm import DeclarativeBase
import sys
import types

url = make_url(os.environ["TEST_DATABASE_URL"])
assert url.get_backend_name() == "postgresql"
assert url.database == "school_inventory_test", (
    "TEST_DATABASE_URL must target the school_inventory_test database"
)
production_url = os.environ.get("DATABASE_URL")
if production_url:
    production = make_url(production_url)
    assert (url.host, url.port, url.database) != (
        production.host, production.port, production.database
    ), "TEST_DATABASE_URL must not identify the DATABASE_URL database"

db_module = types.ModuleType("app.db")
class Base(DeclarativeBase):
    pass
db_module.Base = Base
sys.modules["app.db"] = db_module
from app.models import Category, Department, Item, Ledger, School
from app.inventory import InventoryError, record_movement

schema = "inventory_test_" + uuid4().hex
admin_engine = create_engine(url)
with admin_engine.connect() as connection:
    actual_database = connection.execute(text("SELECT current_database()")).scalar_one()
assert actual_database == "school_inventory_test", (
    "Connected PostgreSQL database is not school_inventory_test"
)
with admin_engine.begin() as connection:
    connection.execute(text(f'CREATE SCHEMA "{schema}"'))
engine = admin_engine.execution_options(schema_translate_map={None: schema})
tables = [
    School.__table__,
    Department.__table__,
    Category.__table__,
    Item.__table__,
    Ledger.__table__,
]
try:
    Base.metadata.create_all(engine, tables=tables)
    with Session(engine) as db:
        db.add(School(id=1, name="Test School"))
        db.flush()
        db.add(Category(id=1, school_id=1, name="Supplies"))
        db.add(Department(id=1, school_id=1, name="Science"))
        db.flush()
        db.add(Item(
            id=1, name="Paper", school_id=1, category_id=1, unit="ream",
            on_hand=10, reserved=0,
        ))
        db.commit()

    barrier = Barrier(2)
    def try_stock_out():
        with Session(engine) as db:
            barrier.wait()
            try:
                record_movement(
                    db, item_id=1, quantity=7, kind="OUT", user_id=10
                )
                db.commit()
                return "committed"
            except InventoryError:
                db.rollback()
                return "rejected"

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(lambda _: try_stock_out(), range(2)))
    assert sorted(results) == ["committed", "rejected"]
    with Session(engine) as db:
        assert db.scalar(select(Item.on_hand).where(Item.id == 1)) == 3
        assert db.scalar(select(func.count()).select_from(Ledger)) == 1
finally:
    with admin_engine.begin() as connection:
        connection.execute(text(f'DROP SCHEMA "{schema}" CASCADE'))
    admin_engine.dispose()
"""
    backend = Path(__file__).resolve().parents[1]
    result = subprocess.run(
        [sys.executable, "-c", check],
        cwd=backend,
        env=os.environ.copy(),
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
