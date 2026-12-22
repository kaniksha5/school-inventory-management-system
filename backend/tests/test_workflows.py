import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session
from fastapi import HTTPException
from app.db import Base
from app.models import School, Department, Category, Supplier, Item, Balance, Request, Order, OrderLine, Ledger, User
from app.main import move, decide, Decision, receive, Receive

@pytest.fixture
def db():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    with Session(engine, expire_on_commit=False) as session:
        session.add_all([School(id=1,name="School"),Category(id=1,name="Books"),Supplier(id=1,name="Supplier")])
        session.flush()
        session.add(Department(id=1,school_id=1,name="Department"))
        session.flush()
        session.add(Item(id=1,sku="B1",name="Book",school_id=1,department_id=1,category_id=1,supplier_id=1))
        session.flush()
        session.add(Balance(item_id=1,on_hand=20,reserved=0,used=0))
        session.commit()
        yield session

def test_movement(db):
    move(db,1,5,"OUT","Staff")
    db.commit()
    assert db.get(Balance,1).used == 5
    with pytest.raises(HTTPException):
        move(db,1,16,"OUT","Staff")
    assert len(db.scalars(select(Ledger)).all()) == 1

def test_reservations(db):
    admin = User(id=99,username="admin",email="admin@example.test",password_hash="unused",role="Administrator",is_active=True)
    db.add_all([Request(id=n,teacher="Teacher",department_id=1,item_id=1,quantity=15,reason="Class") for n in (1,2)])
    db.commit()
    decide(1,Decision(action="Approve"),db,user=admin)
    with pytest.raises(HTTPException):
        decide(2,Decision(action="Approve"),db,user=admin)
    db.rollback()
    decide(1,Decision(action="Issue"),db,user=admin)
    assert db.get(Balance,1).reserved == 0
    assert db.get(Balance,1).used == 15

def test_partial_receipts(db):
    from datetime import date
    admin = User(id=99,username="admin",email="admin@example.test",password_hash="unused",role="Administrator",is_active=True)
    db.add(Order(id=1,supplier_id=1,expected=date.today()))
    db.flush()
    db.add(OrderLine(id=1,order_id=1,item_id=1,quantity=100,received=0))
    db.commit()
    receive(Receive(line_id=1,quantity=40),db,user=admin)
    assert db.get(Order,1).status == "Partial"
    receive(Receive(line_id=1,quantity=60),db,user=admin)
    assert db.get(Order,1).status == "Completed"
    assert db.get(Balance,1).on_hand == 120

