"""Opt-in tests against real services. No substitute database or broker is used."""
import os
from uuid import uuid4
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.schema import CreateSchema
from app.db import Base
from app.models import School, Department, Category, Supplier, Item, Balance
from app.main import move, decide, Decision
from app.models import Request

@pytest.mark.skipif(not os.environ.get("TEST_DATABASE_URL"), reason="Set TEST_DATABASE_URL to a PostgreSQL test database")
def test_postgresql_transactions():
    engine = create_engine(os.environ["TEST_DATABASE_URL"], connect_args={"connect_timeout":5})
    assert engine.dialect.name == "postgresql"
    schema = "inventory_test_" + uuid4().hex
    try:
        with engine.connect() as connection:
            transaction = connection.begin()
            try:
                connection.execute(CreateSchema(schema))
                scoped = connection.execution_options(schema_translate_map={None:schema})
                Base.metadata.create_all(scoped)
                with Session(bind=scoped, join_transaction_mode="create_savepoint", expire_on_commit=False) as db:
                    db.add_all([School(id=1,name="Test"),Category(id=1,name="Test"),Supplier(id=1,name="Test")])
                    db.flush()
                    db.add(Department(id=1,school_id=1,name="Test"))
                    db.flush()
                    db.add(Item(id=1,sku="TEST",name="Test",school_id=1,department_id=1,category_id=1,supplier_id=1))
                    db.flush()
                    db.add(Balance(item_id=1,on_hand=0,reserved=0,used=0))
                    db.commit()
                    move(db,1,20,"IN","Test")
                    db.commit()
                    db.add(Request(id=1,teacher="Test",department_id=1,item_id=1,quantity=12,reason="Test"))
                    db.commit()
                    decide(1,Decision(action="Approve"),db)
                    decide(1,Decision(action="Issue"),db)
                    assert db.get(Balance,1).used == 12
                    assert db.get(Balance,1).reserved == 0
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
