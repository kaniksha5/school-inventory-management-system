"""Opt-in tests against real services. No substitute database or broker is used."""
import os
from uuid import uuid4
import pytest
from sqlalchemy import create_engine, select, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session
from sqlalchemy.schema import CreateSchema
from app.db import Base
from app.models import School, Department, Category, Item, Ledger, User
from app.main import RequestLineInput, move
from app.resource_requests import create_request, decide_request

@pytest.mark.skipif(
    not os.environ.get("TEST_DATABASE_URL"),
    reason="Set TEST_DATABASE_URL to the school_inventory_test PostgreSQL database",
)
def test_postgresql_transactions():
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
    engine = create_engine(url, connect_args={"connect_timeout":5})
    assert engine.dialect.name == "postgresql"
    schema = "inventory_test_" + uuid4().hex
    try:
        with engine.connect() as connection:
            actual_database = connection.execute(text("SELECT current_database()")).scalar_one()
            assert actual_database == "school_inventory_test", (
                "Connected PostgreSQL database is not school_inventory_test"
            )
            connection.rollback()
            transaction = connection.begin()
            try:
                connection.execute(CreateSchema(schema))
                scoped = connection.execution_options(schema_translate_map={None:schema})
                Base.metadata.create_all(scoped)
                with Session(bind=scoped, join_transaction_mode="create_savepoint", expire_on_commit=False) as db:
                    db.add_all([
                        School(id=1,name="Test"),
                        Category(id=1,school_id=1,name="Test"),
                    ])
                    db.flush()
                    department = Department(id=1,school_id=1,name="Test")
                    user = User(
                        id=1,school_id=1,username="Test Administrator",
                        email="test-admin@example.test",password_hash="unused",
                        role="Administrator",department_id=1,
                    )
                    db.add_all([department,user])
                    db.flush()
                    db.add(Item(
                        id=1,name="Test item",school_id=1,category_id=1,unit="unit",
                        on_hand=0,reserved=0,
                    ))
                    db.flush()
                    db.commit()
                    move(db,1,20,"IN",user.id,department_id=department.id)
                    db.commit()
                    request = create_request(
                        db,department_id=department.id,user_id=user.id,reason="Test",
                        lines=[RequestLineInput(item_id=1,quantity=12)],
                    )
                    db.commit()
                    decide_request(db,request.id,"Approve",user.id)
                    db.commit()
                    decide_request(db,request.id,"Issue",user.id)
                    db.commit()
                    item = db.get(Item,1)
                    assert item.on_hand == 8
                    assert item.reserved == 0
                    ledger = list(db.scalars(
                        select(Ledger).where(Ledger.item_id == item.id).order_by(Ledger.id)
                    ))
                    assert [(entry.kind,entry.quantity) for entry in ledger] == [
                        ("IN",20),("OUT",12)
                    ]
            finally:
                transaction.rollback()
    finally:
        engine.dispose()

@pytest.mark.skipif(not os.environ.get("TEST_REDIS_URL"), reason="Set TEST_REDIS_URL and start the inventory worker")
def test_redis_worker_round_trip():
    from celery import Celery
    url = os.environ["TEST_REDIS_URL"]
    client = Celery("inventory-test", broker=url, backend=url)
    result = client.send_task("inventory.ping", queue="school_inventory")
    assert result.get(timeout=20) == {"status":"ready"}
