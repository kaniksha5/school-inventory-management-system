from fastapi import HTTPException
from sqlalchemy import func, select
from ..models import (
    Category, Department, Item, ItemSupplier, Order, OrderLine, School, Supplier,
)
from .records import require

masters = {"schools":School,"departments":Department,"categories":Category,"suppliers":Supplier}

master_name_limits = {"schools":150,"departments":100,"categories":100,"suppliers":150}

def normalized_name(value: str) -> str:
    name = value.strip()
    if not name:
        raise HTTPException(422, "Name is required")
    return name

def ensure_unique_master_name(db, kind, name, school_id, exclude_id=None):
    model = masters[kind]
    conditions = [func.lower(model.name) == name.lower()]
    if kind != "schools":
        conditions.append(model.school_id == school_id)
    if exclude_id is not None:
        conditions.append(model.id != exclude_id)
    if db.scalar(select(model.id).where(*conditions).limit(1)):
        raise HTTPException(409, "A record with this name already exists in the selected scope")

def validate_master_name(kind, value):
    name = normalized_name(value)
    if len(name) > master_name_limits[kind]:
        raise HTTPException(422, f"Name must be at most {master_name_limits[kind]} characters")
    return name

def validate_item_suppliers(db, school_id, suppliers):
    if suppliers is None:
        return
    supplier_ids = [line.supplier_id for line in suppliers]
    if len(set(supplier_ids)) != len(supplier_ids):
        raise HTTPException(422, "Each item supplier may be linked only once")
    if not supplier_ids:
        return
    valid_ids = set(db.scalars(select(Supplier.id).where(
        Supplier.school_id == school_id, Supplier.id.in_(supplier_ids)
    )))
    if valid_ids != set(supplier_ids):
        raise HTTPException(422, "Every supplier must belong to the item's school")

def set_item_suppliers(db, item, suppliers):
    if suppliers is None:
        return
    validate_item_suppliers(db, item.school_id, suppliers)
    desired = {line.supplier_id: line.unit_price for line in suppliers}
    existing = {
        link.supplier_id: link
        for link in db.scalars(select(ItemSupplier).where(ItemSupplier.item_id == item.id))
    }
    for supplier_id, link in existing.items():
        if supplier_id not in desired:
            used_by_order = db.scalar(
                select(OrderLine.id)
                .join(Order, Order.id == OrderLine.order_id)
                .where(OrderLine.item_id == item.id, Order.supplier_id == supplier_id)
                .limit(1)
            )
            if used_by_order:
                raise HTTPException(409, "A supplier linked to a purchase order cannot be removed")
            db.delete(link)
    for supplier_id, price in desired.items():
        if supplier_id in existing:
            existing[supplier_id].unit_price = price
        else:
            db.add(ItemSupplier(item_id=item.id, supplier_id=supplier_id, unit_price=price))

def validate_item(db,data,exclude_id=None):
    require(db, School, data.school_id)
    category = db.scalar(select(Category).where(
        Category.id == data.category_id,
        Category.school_id == data.school_id,
    ))
    if category is None:
        raise HTTPException(400, "Category must belong to the item's school")
    name = normalized_name(data.name)
    unit = normalized_name(data.unit)
    duplicate = db.scalar(select(Item.id).where(
        Item.school_id == data.school_id,
        Item.category_id == data.category_id,
        func.lower(Item.name) == name.lower(),
        func.lower(Item.unit) == unit.lower(),
        *([Item.id != exclude_id] if exclude_id is not None else []),
    ).limit(1))
    if duplicate:
        raise HTTPException(409, "An item with this name and unit already exists in the category")
    validate_item_suppliers(db, data.school_id, data.suppliers)

def validate_user_school(db, user, school_id):
    if user.role != "Administrator":
        department = require(db, Department, user.department_id)
        if department.school_id != school_id:
            raise HTTPException(403, "Item must belong to your school")
