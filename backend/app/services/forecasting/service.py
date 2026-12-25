"""Application-facing forecasting service used by HTTP routes and Celery."""

from datetime import date

import pandas as pd

from ...models import Item
from .data import department_histories, history_status, incomplete_history_message, item_history
from .models.fit import fit_forecast
from .recommendations import item_result


def forecast_item(db, item, department_id=None):
    today = date.today()
    history, missing_months, latest, end = item_history(
        db, item.school_id, item.id, department_id, today
    )
    if history_status(history) == "sufficient":
        series = pd.Series([point["actual"] for point in history], dtype=float)
        best, monthly, metrics, predictions, limitation = fit_forecast(series)
    else:
        best, monthly, metrics, predictions = "Unavailable", None, {}, {}
        limitation = incomplete_history_message(missing_months)
    return item_result(
        db, item, department_id, history, missing_months, latest, end,
        best, monthly, metrics, predictions, limitation, today,
    )


def forecast_departments(db, school_id=None, department_id=None, item_id=None):
    results = []
    for school, department, item, history, missing_months in department_histories(
        db, school_id, department_id, item_id
    ):
        if not missing_months:
            series = pd.Series([point["actual"] for point in history], dtype=float)
            best, monthly, metrics, _, limitation = fit_forecast(series)
            monthly_demand = round(monthly, 2)
        else:
            best, metrics = "Unavailable", {}
            monthly_demand = None
            limitation = incomplete_history_message(missing_months)
        results.append({
            "school_id": school, "department_id": department, "item_id": item,
            "model": best, "monthly_demand": monthly_demand, "metrics": metrics,
            "history_status": "sufficient" if not missing_months else "insufficient",
            "observed_months": len(history) - len(missing_months),
            "required_months": 12, "missing_months": missing_months,
            "limitation": limitation, "history": history,
        })
    return results
