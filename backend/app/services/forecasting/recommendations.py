"""Read-only lead-time, shortage, reorder and utilisation recommendations."""

from datetime import date, timedelta
from math import ceil

import pandas as pd
from sqlalchemy import select

from ...inventory import available as inventory_available
from ...models import Order, OrderLine
from .data import history_status


def item_result(db, item, department_id, history, missing_months, latest, end,
                best, monthly, metrics, predictions, limitation, today=None,
                future_predictions=None):
    today = today or date.today()
    sufficient = history_status(history) == "sufficient"
    stock_available = inventory_available(item)
    lead = max(0, item.lead_days)
    horizon = today + timedelta(days=lead)
    incoming_rows = db.execute(
        select(OrderLine.quantity, OrderLine.received)
        .join(Order, OrderLine.order_id == Order.id)
        .where(
            Order.school_id == item.school_id,
            OrderLine.item_id == item.id,
            Order.status.in_(["Confirmed", "Partial"]),
            Order.expected >= today,
            Order.expected <= horizon,
        )
    )
    incoming = sum(max(0, ordered - received) for ordered, received in incoming_rows)
    demand = monthly * lead / 30.44 if sufficient else None
    shortage = max(0, ceil(demand - stock_available - incoming)) if demand is not None else None
    quantity = max(0, ceil(demand + item.safety - stock_available - incoming)) if demand is not None else None
    if quantity:
        quantity = max(quantity, item.minimum)

    recent_points = history[-3:]
    recent_complete = (
        end.date() == today.replace(day=1)
        and all(point["actual"] is not None for point in recent_points)
    )
    recent = sum(point["actual"] for point in recent_points) if recent_complete else None
    underused = recent is not None and item.on_hand > 0 and recent < 0.2 * item.on_hand
    if latest is not None and end.date() < today.replace(day=1):
        limitation += " History ends before the latest completed month; demand may be stale."
    observed = [point for point in history if point["actual"] is not None]
    values = [point["actual"] for point in observed]
    mean_usage = sum(values) / len(values) if values else 0
    spread = pd.Series(values, dtype=float).std(ddof=0) if values else 0
    peak = max(observed, key=lambda point: point["actual"])["month"] if mean_usage > 0 else None
    unusual = [
        {"month": point["month"], "quantity": point["actual"]}
        for point in observed
        if spread > 0 and point["actual"] > mean_usage + 2 * spread
    ]
    if not recent_complete:
        underutilisation_reason = "Insufficient recorded history to assess the latest three months."
    elif underused:
        underutilisation_reason = (
            f"Three-month consumption ({recent:g}) is below 20% of on-hand stock ({item.on_hand})."
        )
    else:
        underutilisation_reason = None

    holdout = history[10:12]
    holdout_actual = [
        point["actual"] for point in holdout
        if point["actual"] is not None
    ]
    holdout_actual_total = (
        sum(float(value) for value in holdout_actual)
        if len(holdout_actual) == 2
        else None
    )
    zero_demand = holdout_actual_total == 0 if holdout_actual_total is not None else None
    low_demand = (
        0 < holdout_actual_total <= 10
        if holdout_actual_total is not None
        else None
    )

    return {
        "item_id": item.id, "department_id": department_id,
        "model": best, "metrics": metrics,
        "monthly_demand": round(monthly, 2) if monthly is not None else None,
        "lead_demand": round(demand, 2) if demand is not None else None,
        "available": stock_available,
        "incoming": incoming, "lead_incoming": incoming, "shortage": shortage,
        "shortage_flag": shortage > 0 if shortage is not None else None,
        "risk": "High" if shortage else "Low" if shortage is not None else "Unknown",
        "period_days": lead,
        "reorder_point": round(demand + item.safety, 2) if demand is not None else None,
        "quantity": quantity,
        "underutilised": underused,
        "underutilisation_reason": underutilisation_reason,
        "forecast_error_mae": metrics.get(best, {}).get("mae"),
        "peak_month": peak, "unusual_months": unusual,
        "shortage_period_days": lead if shortage else None,
        "history": history,
        "history_status": history_status(history),
        "observed_months": len(history) - len(missing_months),
        "required_months": 12,
        "missing_months": missing_months,
        "test_predictions": predictions.get(best, []),
        "model_predictions": predictions,
        "future_predictions": future_predictions or [],
        "holdout_actual_total": holdout_actual_total,
        "zero_demand_holdout": zero_demand,
        "low_demand_holdout": low_demand,
        "limitation": limitation.strip(),
        "explanation": "Lead-time demand plus safety stock less available stock and confirmed incoming deliveries due within lead time.",
    }
