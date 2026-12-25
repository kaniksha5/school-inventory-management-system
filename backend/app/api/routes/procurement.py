from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session
from ... import procurement
from ...db import get_db
from ...inventory import InventoryError
from ...models import Department, Order, User
from ...security import current_user, require_roles
from ...schemas.procurement import OrderInput, Receive
from ...services.records import serialize

router = APIRouter()

def order_payload(order):
    return {**serialize(order), "lines": [
        {**serialize(line), "pending": line.quantity - line.received} for line in order.lines
    ]}

def procurement_school(db, user):
    if user.role == "Administrator":
        return None
    department = db.get(Department, user.department_id) if user.department_id is not None else None
    if department is None:
        raise HTTPException(409, "A school department is required for this workspace")
    return department.school_id

@router.post("/api/orders")
def create_order(data: OrderInput, user: User = Depends(current_user), db: Session = Depends(get_db)):
    require_roles(user, "Administrator")
    try:
        order = procurement.create_order(db, school_id=data.school_id, supplier_id=data.supplier_id,
                                         expected=data.expected, lines=data.lines, user_id=user.id)
    except procurement.ProcurementError as exc:
        raise HTTPException(409, str(exc)) from exc
    db.commit()
    return order_payload(order)

@router.get("/api/orders")
def orders(user: User = Depends(current_user), db: Session = Depends(get_db)):
    if user.role == "Teacher":
        return []
    require_roles(user, "Administrator", "HOD")
    school_id = procurement_school(db, user)
    query = select(Order).order_by(Order.id.desc())
    if school_id is not None:
        query = query.where(Order.school_id == school_id)
    return [order_payload(order) for order in db.scalars(query)]

@router.post("/api/orders/{id}/approve")
def approve_order(id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    require_roles(user, "Administrator", "HOD")
    try:
        order = procurement.approve_order(db, id, procurement_school(db, user))
    except procurement.ProcurementError as exc:
        raise HTTPException(409, str(exc)) from exc
    db.commit()
    return order_payload(order)

@router.post("/api/receipts")
def receive(data: Receive, db: Session = Depends(get_db), user: User = Depends(current_user)):
    require_roles(user, "Administrator")
    try:
        order, receipt = procurement.receive_order(
            db, line_id=data.line_id, quantity=data.quantity, user_id=user.id,
            school_id=procurement_school(db, user), notes=data.notes)
    except (procurement.ProcurementError, InventoryError) as exc:
        raise HTTPException(409, str(exc)) from exc
    db.commit()
    return {**order_payload(order), "receipt": serialize(receipt)}
