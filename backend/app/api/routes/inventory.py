from collections import defaultdict
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session
from ...db import get_db
from ...inventory import available
from ...models import (
    Department, Item, ItemSupplier, Ledger, MonthlyConsumption, OrderLine,
    RequestItem, User,
)
from ...security import current_user, require_roles
from ...schemas.inventory import ItemInput, Movement
from ...services.directory import (
    normalized_name, set_item_suppliers, validate_item, validate_user_school,
)
from ...services.records import require, serialize
from ...services.stock_helpers import move

router = APIRouter()

def item_payload(db, item, links=None):
    if links is None:
        links = db.scalars(select(ItemSupplier).where(ItemSupplier.item_id == item.id))
    return {
        **serialize(item),
        "available": available(item),
        "suppliers": [
            {"supplier_id": link.supplier_id, "unit_price": link.unit_price}
            for link in links
        ],
    }

@router.get("/api/items")
def items(user: User = Depends(current_user), db: Session = Depends(get_db)):
    query = select(Item)
    if user.role != "Administrator":
        require_roles(user, "HOD", "Teacher")
        department = require(db, Department, user.department_id)
        query = query.where(Item.school_id == department.school_id)
    records = list(db.scalars(query))
    links_by_item = defaultdict(list)
    if records:
        for link in db.scalars(
            select(ItemSupplier).where(ItemSupplier.item_id.in_([item.id for item in records]))
        ):
            links_by_item[link.item_id].append(link)
    return [
        item_payload(db, item, links_by_item[item.id])
        for item in records
    ]

@router.post("/api/items")
def add_item(data: ItemInput, user: User = Depends(current_user), db: Session = Depends(get_db)):
    require_roles(user, "Administrator", "HOD")
    validate_user_school(db, user, data.school_id)
    validate_item(db,data)
    values = data.model_dump(exclude={"suppliers"})
    values["name"] = normalized_name(data.name)
    values["unit"] = normalized_name(data.unit)
    obj = Item(**values, on_hand=0, reserved=0)
    db.add(obj)
    db.flush()
    set_item_suppliers(db, obj, data.suppliers)
    db.commit()
    return item_payload(db, obj)

@router.put("/api/items/{id}")
def edit_item(id: int, data: ItemInput, user: User = Depends(current_user), db: Session = Depends(get_db)):
    require_roles(user, "Administrator", "HOD")
    obj = require(db,Item,id)
    validate_user_school(db, user, obj.school_id)
    validate_item(db,data,id)
    if obj.school_id != data.school_id:
        raise HTTPException(409, "Items cannot be reassigned to another school")
    values = data.model_dump(exclude={"suppliers"})
    values["name"] = normalized_name(data.name)
    values["unit"] = normalized_name(data.unit)
    for k,v in values.items():
        setattr(obj,k,v)
    set_item_suppliers(db, obj, data.suppliers)
    db.commit()
    return item_payload(db, obj)

@router.delete("/api/items/{id}")
def delete_item(id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    require_roles(user, "Administrator")
    obj = require(db,Item,id,True)
    has_history = (
        db.scalar(select(Ledger.id).where(Ledger.item_id == id).limit(1))
        or db.scalar(select(MonthlyConsumption.id).where(
            MonthlyConsumption.item_id == id
        ).limit(1))
        or db.scalar(select(RequestItem.id).where(RequestItem.item_id == id).limit(1))
        or db.scalar(select(OrderLine.id).where(OrderLine.item_id == id).limit(1))
        or db.scalar(select(ItemSupplier.id).where(ItemSupplier.item_id == id).limit(1))
    )
    if has_history or obj.on_hand != 0 or obj.reserved != 0:
        raise HTTPException(409,"Items with history cannot be deleted")
    db.delete(obj)
    db.commit()
    return {"deleted":id}

@router.post("/api/movements")
def movement(data: Movement, user: User = Depends(current_user), db: Session = Depends(get_db)):
    require_roles(user, "Administrator")
    move(
        db, data.item_id, data.quantity, data.kind, user.id,
        department_id=data.department_id, notes=data.notes,
    )
    db.commit()
    return {"status":"recorded"}

@router.get("/api/ledger")
def ledger(limit: int = Query(1000, ge=1, le=1000), offset: int = Query(0, ge=0), user: User = Depends(current_user), db: Session = Depends(get_db)):
    require_roles(user, "Administrator", "HOD")
    query = select(Ledger).order_by(Ledger.id.desc())
    if user.role != "Administrator":
        query = query.where(Ledger.department_id == user.department_id)
    return [serialize(x) for x in db.scalars(query.offset(offset).limit(limit))]
