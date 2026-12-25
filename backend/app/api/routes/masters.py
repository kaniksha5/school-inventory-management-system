from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from ...db import get_db
from ...models import (
    Category, Department, Item, ItemSupplier, Ledger, MonthlyConsumption,
    Order, Request, School, Supplier, User,
)
from ...security import current_user, require_roles
from ...schemas.inventory import MasterInput
from ...services.directory import (
    ensure_unique_master_name, masters, validate_master_name,
)
from ...services.records import require, serialize

router = APIRouter()

@router.get("/api/masters")
def list_masters(user: User = Depends(current_user), db: Session = Depends(get_db)):
    if user.role == "Administrator":
        return {
            kind: [serialize(record) for record in db.scalars(select(model)).all()]
            for kind, model in masters.items()
        }
    department = db.get(Department, user.department_id) if user.department_id else None
    school = db.get(School, department.school_id) if department else None
    if school is None:
        return {"schools": [], "departments": [], "categories": [], "suppliers": []}
    return {
        "schools": [serialize(school)],
        "departments": [serialize(department)],
        "categories": [
            serialize(category)
            for category in db.scalars(
                select(Category).where(Category.school_id == school.id)
            )
        ],
        "suppliers": [
            serialize(supplier)
            for supplier in db.scalars(
                select(Supplier).where(Supplier.school_id == school.id)
            )
        ],
    }

@router.post("/api/masters/{kind}")
def add_master(kind: str, data: MasterInput, user: User = Depends(current_user), db: Session = Depends(get_db)):
    require_roles(user, "Administrator")
    if kind not in masters:
        raise HTTPException(404)
    name = validate_master_name(kind, data.name)
    if kind == "schools" and db.scalar(select(func.count()).select_from(School)) >= 5:
        raise HTTPException(409, "This project supports up to five schools")
    values = {"name":name}
    if kind in ("departments", "categories", "suppliers"):
        if data.school_id is None:
            raise HTTPException(400, "School required")
        require(db, School, data.school_id)
        values["school_id"] = data.school_id
    ensure_unique_master_name(db, kind, name, data.school_id)
    obj = masters[kind](**values)
    db.add(obj)
    db.commit()
    return serialize(obj)

@router.put("/api/masters/{kind}/{id}")
def edit_master(kind: str, id: int, data: MasterInput, user: User = Depends(current_user), db: Session = Depends(get_db)):
    require_roles(user, "Administrator")
    if kind not in masters:
        raise HTTPException(404)
    obj = require(db, masters[kind], id)
    name = validate_master_name(kind, data.name)
    school_id = data.school_id if kind != "schools" else None
    if kind in ("departments", "categories", "suppliers"):
        if school_id is None:
            raise HTTPException(400, "School required")
        require(db, School, school_id)
    ensure_unique_master_name(db, kind, name, school_id, id)
    if kind == "departments":
        if obj.school_id != school_id:
            has_history = (
                db.scalar(select(Ledger.id).where(Ledger.department_id == id).limit(1))
                or db.scalar(select(MonthlyConsumption.id).where(
                    MonthlyConsumption.department_id == id
                ).limit(1))
                or db.scalar(select(Request.id).where(
                    Request.department_id == id
                ).limit(1))
                or db.scalar(select(User.id).where(User.department_id == id).limit(1))
            )
            if has_history:
                raise HTTPException(409, "A department with inventory history or requests cannot move schools")
        obj.school_id = school_id
    if kind in ("categories", "suppliers"):
        if school_id != obj.school_id:
            raise HTTPException(409, "Record cannot be moved to another school")
    obj.name = name
    db.commit()
    return serialize(obj)

@router.delete("/api/masters/{kind}/{id}")
def delete_master(kind: str, id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    require_roles(user, "Administrator")
    if kind not in ("departments", "categories", "suppliers"):
        raise HTTPException(404)
    obj = require(db, masters[kind], id, True)
    if kind == "departments":
        has_history = (
            db.scalar(select(User.id).where(User.department_id == id).limit(1))
            or db.scalar(select(Ledger.id).where(Ledger.department_id == id).limit(1))
            or db.scalar(select(MonthlyConsumption.id).where(
                MonthlyConsumption.department_id == id
            ).limit(1))
            or db.scalar(select(Request.id).where(Request.department_id == id).limit(1))
        )
    elif kind == "categories":
        has_history = db.scalar(select(Item.id).where(Item.category_id == id).limit(1))
    else:
        has_history = (
            db.scalar(select(ItemSupplier.id).where(ItemSupplier.supplier_id == id).limit(1))
            or db.scalar(select(Order.id).where(Order.supplier_id == id).limit(1))
        )
    if has_history:
        raise HTTPException(409, "Record is referenced by existing users, inventory or transactions")
    db.delete(obj)
    db.commit()
    return {"deleted": id}
