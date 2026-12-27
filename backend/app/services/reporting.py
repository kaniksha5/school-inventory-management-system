"""Read-only inventory and department reporting queries."""

from collections import defaultdict
from datetime import timedelta

from sqlalchemy import func, select

from ..inventory import available
from ..models import (
    Department, Item, Ledger, MonthlyConsumption, Order, Request,
)
from .records import require


def summary(db, user):
    item_query = select(Item)
    request_query = select(func.count()).select_from(Request).where(Request.status == "Pending")
    order_query = select(func.count()).select_from(Order).where(
        Order.status.in_(["Confirmed", "Partial"])
    )
    if user.role != "Administrator":
        department = require(db, Department, user.department_id)
        item_query = item_query.where(Item.school_id == department.school_id)
        request_query = request_query.where(Request.department_id == user.department_id)
        order_query = order_query.where(Order.school_id == department.school_id)
    items = list(db.scalars(item_query))
    return {
        "items": len(items),
        "available": sum(available(item) for item in items),
        "low": sum(available(item) <= item.reorder for item in items),
        "pending": db.scalar(request_query),
        "orders": db.scalar(order_query),
    }


def consumption(db, *, start=None, end=None, school_id=None, department_id=None, item_id=None):
    movement_query = select(Ledger, Item).join(Item, Item.id == Ledger.item_id)
    for column, value in (
        (Item.school_id, school_id),
        (Ledger.department_id, department_id),
        (Item.id, item_id),
    ):
        if value is not None:
            movement_query = movement_query.where(column == value)
    if start:
        movement_query = movement_query.where(Ledger.timestamp >= start)
    if end:
        movement_query = movement_query.where(Ledger.timestamp < end + timedelta(days=1))

    monthly_totals = defaultdict(int)
    department_totals = defaultdict(int)
    item_totals = defaultdict(int)
    movement_totals = defaultdict(int)
    for movement, item in db.execute(movement_query):
        month = movement.timestamp.strftime("%Y-%m")
        monthly_totals[(month, movement.kind)] += movement.quantity
        movement_totals[(month, item.id, movement.department_id, movement.kind)] += movement.quantity
        if movement.kind == "OUT":
            if movement.department_id is not None:
                department_totals[movement.department_id] += movement.quantity
            item_totals[item.id] += movement.quantity

    consumption_query = select(
        MonthlyConsumption.school_id,
        MonthlyConsumption.department_id,
        MonthlyConsumption.item_id,
        MonthlyConsumption.consumption_month,
        MonthlyConsumption.quantity_used,
    )
    for column, value in (
        (MonthlyConsumption.school_id, school_id),
        (MonthlyConsumption.department_id, department_id),
        (MonthlyConsumption.item_id, item_id),
    ):
        if value is not None:
            consumption_query = consumption_query.where(column == value)
    if start:
        consumption_query = consumption_query.where(
            MonthlyConsumption.consumption_month >= start
        )
    if end:
        consumption_query = consumption_query.where(
            MonthlyConsumption.consumption_month < end + timedelta(days=1)
        )

    consumption_monthly = defaultdict(int)
    consumption_departments = defaultdict(int)
    for _, department, _, month, quantity in db.execute(consumption_query):
        consumption_monthly[month.strftime("%Y-%m")] += quantity
        consumption_departments[department] += quantity

    return {
        "monthly": [
            {"month": month, "kind": kind, "quantity": quantity}
            for (month, kind), quantity in sorted(monthly_totals.items())
        ],
        "departments": [
            {"department_id": key, "quantity": quantity}
            for key, quantity in sorted(department_totals.items())
        ],
        "items": [
            {"item_id": key, "quantity": quantity}
            for key, quantity in sorted(
                item_totals.items(), key=lambda entry: entry[1], reverse=True
            )
        ],
        "movements": [
            {
                "month": month,
                "item_id": current_item_id,
                "department_id": movement_department_id,
                "kind": kind,
                "quantity": quantity,
            }
            for (month, current_item_id, movement_department_id, kind), quantity
            in sorted(
                movement_totals.items(),
                key=lambda entry: (
                    entry[0][0],
                    entry[0][1],
                    entry[0][2] is not None,
                    entry[0][2] or 0,
                    entry[0][3],
                ),
            )
        ],
        "consumption_monthly": [
            {"month": month, "quantity": quantity}
            for month, quantity in sorted(consumption_monthly.items())
        ],
        "consumption_departments": [
            {"department_id": key, "quantity": quantity}
            for key, quantity in sorted(
                consumption_departments.items(),
                key=lambda entry: (entry[0] is not None, entry[0] or 0),
            )
        ],
    }
