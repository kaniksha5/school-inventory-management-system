from datetime import date

import pytest
from fastapi import HTTPException
from sqlalchemy import BigInteger, create_engine, select
from sqlalchemy.ext.compiler import compiles
from sqlalchemy.orm import Session

from app.db import Base
from app.main import RequestLineInput, move
from app.models import (
    Category,
    Department,
    Item,
    ItemSupplier,
    Ledger,
    Order,
    OrderLine,
    School,
    Supplier,
    User,
)
from app.procurement import receive_order
from app.resource_requests import RequestError, create_request, decide_request


@compiles(BigInteger, "sqlite")
def compile_bigint_for_sqlite(type_, compiler, **kwargs):
    return "INTEGER"


@pytest.fixture
def db():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    with Session(engine, expire_on_commit=False) as session:
        school = School(id=1, name="School")
        category = Category(id=1, school_id=1, name="Books")
        supplier = Supplier(id=1, school_id=1, name="Supplier")
        session.add_all([school, category, supplier])
        session.flush()
        department = Department(id=1, school_id=school.id, name="Department")
        user = User(
            id=1,
            school_id=school.id,
            username="admin",
            email="admin@example.test",
            password_hash="unused",
            role="Administrator",
            department_id=department.id,
        )
        item = Item(
            id=1,
            name="Book",
            school_id=school.id,
            category_id=category.id,
            unit="book",
            on_hand=20,
            reserved=0,
        )
        session.add_all([department, user, item])
        session.flush()
        session.add(ItemSupplier(item_id=item.id, supplier_id=supplier.id, unit_price=1))
        session.commit()
        yield session
    engine.dispose()


def test_movement(db):
    move(db, 1, 5, "OUT", 1, department_id=1)
    db.commit()
    item = db.get(Item, 1)
    assert item.on_hand == 15
    assert item.reserved == 0

    with pytest.raises(HTTPException):
        move(db, 1, 16, "OUT", 1, department_id=1)
    db.rollback()
    ledger = list(db.scalars(select(Ledger)))
    assert [(entry.kind, entry.quantity) for entry in ledger] == [("OUT", 5)]


def test_reservations(db):
    first = create_request(
        db,
        department_id=1,
        user_id=1,
        reason="Class",
        lines=[RequestLineInput(item_id=1, quantity=15)],
    )
    second = create_request(
        db,
        department_id=1,
        user_id=1,
        reason="Class",
        lines=[RequestLineInput(item_id=1, quantity=15)],
    )
    db.commit()

    decide_request(db, first.id, "Approve", 1)
    db.commit()
    with pytest.raises(RequestError):
        decide_request(db, second.id, "Approve", 1)
    db.rollback()

    decide_request(db, first.id, "Issue", 1)
    db.commit()
    item = db.get(Item, 1)
    assert item.on_hand == 5
    assert item.reserved == 0
    ledger = list(db.scalars(select(Ledger)))
    assert [(entry.kind, entry.quantity) for entry in ledger] == [("OUT", 15)]


def test_partial_receipts(db):
    order = Order(
        id=1,
        school_id=1,
        supplier_id=1,
        created_by=1,
        status="Confirmed",
        order_date=date.today(),
        expected=date.today(),
    )
    db.add(order)
    db.flush()
    line = OrderLine(id=1, order_id=order.id, item_id=1, quantity=100, received=0)
    db.add(line)
    db.commit()

    receive_order(db, line_id=line.id, quantity=40, user_id=1, school_id=1)
    db.commit()
    assert db.get(Order, order.id).status == "Partial"

    receive_order(db, line_id=line.id, quantity=60, user_id=1, school_id=1)
    db.commit()
    assert db.get(Order, order.id).status == "Completed"
    assert db.get(Item, 1).on_hand == 120
    ledger = list(db.scalars(select(Ledger).order_by(Ledger.id)))
    assert [(entry.kind, entry.quantity) for entry in ledger] == [("IN", 40), ("IN", 60)]


def test_teacher_can_edit_and_delete_only_own_pending_request(db):
    from types import SimpleNamespace
    from app.api.routes.requests import delete_request, edit_request
    from app.schemas.requests import RequestInput, RequestLineInput

    teacher = SimpleNamespace(id=1, school_id=1, department_id=1, role="Teacher")
    other = SimpleNamespace(id=2, school_id=1, department_id=1, role="Teacher")
    request = create_request(db, department_id=1, user_id=1, reason="Class",
                             lines=[RequestLineInput(item_id=1, quantity=2)])
    db.commit()
    data = RequestInput(reason="Updated", items=[RequestLineInput(item_id=1, quantity=4)])
    with pytest.raises(HTTPException) as denied:
        edit_request(request.id, data, other, db)
    assert denied.value.status_code == 404
    result = edit_request(request.id, data, teacher, db)
    assert result["reason"] == "Updated"
    assert result["items"][0]["requested_quantity"] == 4
    decide_request(db, request.id, "Approve", 1)
    db.commit()
    with pytest.raises(HTTPException) as approved:
        delete_request(request.id, teacher, db)
    assert approved.value.status_code == 409

    pending = create_request(db, department_id=1, user_id=1, reason="Another",
                             lines=[RequestLineInput(item_id=1, quantity=1)])
    db.commit()
    assert delete_request(pending.id, teacher, db) == {"deleted": True}


def test_teacher_can_change_one_pending_item_quantity(db):
    from types import SimpleNamespace
    from app.api.routes.requests import edit_request_quantity
    from app.schemas.requests import RequestLineInput, RequestQuantityInput

    teacher = SimpleNamespace(id=1, school_id=1, department_id=1, role="Teacher")
    other = SimpleNamespace(id=2, school_id=1, department_id=1, role="Teacher")
    request = create_request(db, department_id=1, user_id=1, reason="Class",
                             lines=[RequestLineInput(item_id=1, quantity=2)])
    db.commit()
    data = RequestQuantityInput(quantity=4)
    with pytest.raises(HTTPException) as denied:
        edit_request_quantity(request.id, 1, data, other, db)
    assert denied.value.status_code == 404
    result = edit_request_quantity(request.id, 1, data, teacher, db)
    assert result["items"][0]["requested_quantity"] == 4
    assert result["reason"] == "Class"
    decide_request(db, request.id, "Approve", 1)
    db.commit()
    with pytest.raises(HTTPException) as approved:
        edit_request_quantity(request.id, 1, data, teacher, db)
    assert approved.value.status_code == 409
