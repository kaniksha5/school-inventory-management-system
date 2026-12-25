"""Operational summary, reconciliation and consumption report endpoints."""

from datetime import date

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ...db import get_db
from ...inventory import reconciliation
from ...models import Department, User
from ...security import current_user, require_roles
from ...services.records import require
from ...services.reporting import consumption as get_consumption
from ...services.reporting import summary as get_summary

router = APIRouter()


@router.get("/api/summary")
def summary(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return get_summary(db, user)


@router.get("/api/reconciliation")
def reconcile(user: User = Depends(current_user), db: Session = Depends(get_db)):
    require_roles(user, "Administrator")
    return reconciliation(db)


@router.get("/api/consumption")
def consumption(
    start: date | None = None,
    end: date | None = None,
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
    return get_consumption(
        db,
        start=start,
        end=end,
        school_id=school_id,
        department_id=department_id,
        item_id=item_id,
    )
