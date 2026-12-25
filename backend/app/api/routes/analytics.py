"""Forecasting and department-level predictive analytics endpoints."""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from ...db import get_db
from ...models import Department, Item, User
from ...security import current_user, require_roles
from ...services.forecasting import forecast_departments, forecast_item
from ...services.records import require

router = APIRouter()


@router.post("/api/analytics")
def analytics(
    school_id: int | None = None,
    department_id: int | None = None,
    item_id: int | None = None,
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    require_roles(user, "Administrator", "HOD")
    if user.role != "Administrator":
        if department_id is not None and department_id != user.department_id:
            raise HTTPException(404, "Record not found")
        department = require(db, Department, user.department_id)
        if school_id is not None and school_id != department.school_id:
            raise HTTPException(404, "Record not found")
        school_id = department.school_id
        department_id = user.department_id
    query = select(Item)
    for column, value in ((Item.school_id, school_id), (Item.id, item_id)):
        if value is not None:
            query = query.where(column == value)
    return [forecast_item(db, item) for item in db.scalars(query)]


@router.get("/api/analytics/departments")
def department_forecasts(
    school_id: int | None = None,
    department_id: int | None = None,
    item_id: int | None = None,
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    require_roles(user, "Administrator", "HOD")
    if user.role != "Administrator":
        if department_id is not None and department_id != user.department_id:
            raise HTTPException(404, "Record not found")
        department_id = user.department_id
    return forecast_departments(db, school_id, department_id, item_id)
