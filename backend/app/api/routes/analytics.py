"""Forecasting and department-level predictive analytics endpoints."""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from ...db import get_db
from ...models import Department, Item, User
from ...security import current_user, require_roles
from ...services.forecasting import forecast_departments, forecast_item
from ...services.forecasting.evaluation import aggregate_forecast_metrics
from ...services.forecasting.synthetic_preview import synthetic_demand_trend
from ...services.records import require

router = APIRouter()


@router.get("/api/analytics/synthetic/{item_id}")
def synthetic_trend(
    item_id: int,
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    require_roles(user, "Administrator", "HOD")
    item = require(db, Item, item_id)
    if user.role == "HOD":
        department = require(db, Department, user.department_id)
        if item.school_id != department.school_id:
            raise HTTPException(404, "Record not found")
    return synthetic_demand_trend(item.id, item.name)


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
    results = [forecast_item(db, item) for item in db.scalars(query)]
    aggregate_metrics = aggregate_forecast_metrics(results)
    for result in results:
        result["aggregate_metrics"] = aggregate_metrics
    return results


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
    results = forecast_departments(db, school_id, department_id, item_id)
    aggregate_metrics = aggregate_forecast_metrics(results)
    for result in results:
        result["aggregate_metrics"] = aggregate_metrics
    return results
