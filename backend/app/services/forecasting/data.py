"""Database-backed consumption retrieval and monthly history preparation."""

from collections import defaultdict
from datetime import date, datetime, time
from math import isfinite

import pandas as pd
from sqlalchemy import func, select

from ...models import Item, Ledger, MonthlyConsumption


def month_window(today=None, latest=None):
    end = pd.Timestamp((today or date.today()).replace(day=1))
    if latest is not None:
        next_month = (
            pd.Timestamp(latest).to_period("M").to_timestamp()
            + pd.DateOffset(months=1)
        )
        end = min(end, next_month)
    start = end - pd.DateOffset(months=12)
    return start, end, pd.date_range(start, periods=12, freq="MS")


def assemble_history(index, monthly_totals, ledger_totals):
    history = []
    for month in index:
        if month in monthly_totals:
            actual, source = monthly_totals[month], "monthly_consumption"
        elif month in ledger_totals:
            actual, source = ledger_totals[month], "stock_ledger"
        else:
            actual, source = None, None
        if actual is not None and not isfinite(actual):
            raise ValueError("Consumption must be finite and non-negative")
        history.append({
            "month": month.strftime("%Y-%m"),
            "actual": actual,
            "source": source,
        })
    missing_months = [point["month"] for point in history if point["actual"] is None]
    return history, missing_months


def _latest_item_month(db, school_id, item_id, department_id, current_month):
    monthly_filters = [
        MonthlyConsumption.school_id == school_id,
        MonthlyConsumption.item_id == item_id,
        MonthlyConsumption.consumption_month < current_month,
    ]
    ledger_filters = [
        Ledger.school_id == school_id,
        Ledger.item_id == item_id,
        Ledger.kind == "OUT",
        Ledger.timestamp < datetime.combine(current_month, time.min),
    ]
    if department_id is not None:
        monthly_filters.append(MonthlyConsumption.department_id == department_id)
        ledger_filters.append(Ledger.department_id == department_id)
    latest_month = db.scalar(
        select(func.max(MonthlyConsumption.consumption_month)).where(*monthly_filters)
    )
    latest_ledger = db.scalar(select(func.max(Ledger.timestamp)).where(*ledger_filters))
    latest_ledger_month = latest_ledger.date() if latest_ledger is not None else None
    candidates = [month for month in (latest_month, latest_ledger_month) if month is not None]
    return max(candidates) if candidates else None


def item_history(db, school_id, item_id, department_id=None, today=None):
    today = today or date.today()
    current_month = today.replace(day=1)
    latest = _latest_item_month(db, school_id, item_id, department_id, current_month)
    start, end, index = month_window(today, latest)

    monthly_filters = [
        MonthlyConsumption.school_id == school_id,
        MonthlyConsumption.item_id == item_id,
        MonthlyConsumption.consumption_month >= start.date(),
        MonthlyConsumption.consumption_month < end.date(),
    ]
    ledger_filters = [
        Ledger.school_id == school_id,
        Ledger.item_id == item_id,
        Ledger.kind == "OUT",
        Ledger.timestamp >= start.to_pydatetime(),
        Ledger.timestamp < end.to_pydatetime(),
    ]
    if department_id is not None:
        monthly_filters.append(MonthlyConsumption.department_id == department_id)
        ledger_filters.append(Ledger.department_id == department_id)

    monthly_totals = defaultdict(float)
    monthly_query = select(
        MonthlyConsumption.consumption_month, MonthlyConsumption.quantity_used
    ).where(*monthly_filters)
    for month, quantity in db.execute(monthly_query):
        if quantity < 0:
            raise ValueError("Consumption must be finite and non-negative")
        monthly_totals[pd.Timestamp(month).to_period("M").to_timestamp()] += float(quantity)

    ledger_totals = defaultdict(float)
    for timestamp, quantity in db.execute(
        select(Ledger.timestamp, Ledger.quantity).where(*ledger_filters)
    ):
        if quantity <= 0:
            raise ValueError("Stock-out ledger quantities must be positive")
        ledger_totals[pd.Timestamp(timestamp).to_period("M").to_timestamp()] += float(quantity)

    history, missing_months = assemble_history(index, monthly_totals, ledger_totals)
    return history, missing_months, latest, end


def department_histories(db, school_id=None, department_id=None, item_id=None):
    query = select(
        MonthlyConsumption.school_id,
        MonthlyConsumption.department_id,
        MonthlyConsumption.item_id,
        MonthlyConsumption.consumption_month,
        MonthlyConsumption.quantity_used,
    )
    filters = []
    for column, value in (
        (MonthlyConsumption.school_id, school_id),
        (MonthlyConsumption.department_id, department_id),
        (MonthlyConsumption.item_id, item_id),
    ):
        if value is not None:
            filters.append(column == value)

    current_month = date.today().replace(day=1)
    monthly_latest = db.scalar(
        select(func.max(MonthlyConsumption.consumption_month)).where(
            MonthlyConsumption.consumption_month < current_month, *filters
        )
    )
    ledger_latest_query = select(func.max(Ledger.timestamp)).join(
        Item, Item.id == Ledger.item_id
    ).where(
        Ledger.kind == "OUT",
        Ledger.timestamp < datetime.combine(current_month, time.min),
        Ledger.school_id == Item.school_id,
        *([Item.school_id == school_id] if school_id is not None else []),
        *([Ledger.department_id == department_id] if department_id is not None else []),
        *([Ledger.item_id == item_id] if item_id is not None else []),
    )
    ledger_latest = db.scalar(ledger_latest_query)
    latest_ledger_month = ledger_latest.date() if ledger_latest is not None else None
    candidates = [month for month in (monthly_latest, latest_ledger_month) if month is not None]
    latest = max(candidates) if candidates else None
    start, end, index = month_window(latest=latest)

    monthly_rows = db.execute(query.where(
        *filters,
        MonthlyConsumption.department_id.is_not(None),
        MonthlyConsumption.consumption_month >= start.date(),
        MonthlyConsumption.consumption_month < end.date(),
    ))
    ledger_records = select(
        Item.school_id, Ledger.department_id, Ledger.item_id, Ledger.timestamp, Ledger.quantity
    ).join(Item, Item.id == Ledger.item_id).where(
        Ledger.kind == "OUT",
        Ledger.school_id == Item.school_id,
        Ledger.department_id.is_not(None),
        Ledger.timestamp >= start.to_pydatetime(),
        Ledger.timestamp < end.to_pydatetime(),
        *([Item.school_id == school_id] if school_id is not None else []),
        *([Ledger.department_id == department_id] if department_id is not None else []),
        *([Ledger.item_id == item_id] if item_id is not None else []),
    )

    monthly_groups = defaultdict(lambda: defaultdict(float))
    for school, department, item, month, quantity in monthly_rows:
        if quantity < 0:
            raise ValueError("Consumption must be finite and non-negative")
        key = (school, department, item)
        stamp = pd.Timestamp(month).to_period("M").to_timestamp()
        monthly_groups[key][stamp] += float(quantity)
    ledger_groups = defaultdict(lambda: defaultdict(float))
    for school, department, item, timestamp, quantity in db.execute(ledger_records):
        if quantity <= 0:
            raise ValueError("Stock-out ledger quantities must be positive")
        key = (school, department, item)
        stamp = pd.Timestamp(timestamp).to_period("M").to_timestamp()
        ledger_groups[key][stamp] += float(quantity)

    result = []
    for school, department, item in sorted(set(monthly_groups) | set(ledger_groups)):
        history, missing_months = assemble_history(
            index, monthly_groups[(school, department, item)], ledger_groups[(school, department, item)]
        )
        result.append((school, department, item, history, missing_months))
    return result


def history_status(history):
    return "sufficient" if all(point["actual"] is not None for point in history) else "insufficient"


def incomplete_history_message(missing_months):
    return (
        "Insufficient historical data; no forecast or reorder recommendation was generated. Missing months: "
        + ", ".join(missing_months)
        + "."
    )
