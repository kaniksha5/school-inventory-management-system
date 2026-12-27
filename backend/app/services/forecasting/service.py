"""Application-facing forecasting service used by HTTP routes and Celery."""

from datetime import date

import pandas as pd

from ...models import Item
from .data import department_histories, history_status, incomplete_history_message, item_history
from .models.fit import fit_forecast, forecast_future
from .recommendations import item_result


def future_forecast_from_history(history):
    observations = [float(point["actual"]) for point in history if point["actual"] is not None]
    if len(history) == 12 and all(point["actual"] is not None for point in history):
        return "full_history", None, "Selected model"
    if len(observations) >= 3:
        baseline = sum(observations[-3:]) / 3
        return "limited_history", [baseline] * 3, "Moving Average"
    return "insufficient_history", [], "Unavailable"


def forecast_item(db, item, department_id=None):
    today = date.today()
    history, missing_months, latest, end = item_history(
        db, item.school_id, item.id, department_id, today
    )
    if history_status(history) == "sufficient":
        series = pd.Series([point["actual"] for point in history], dtype=float)
        best, monthly, metrics, predictions, limitation = fit_forecast(series)
        future_predictions = forecast_future(series, best, 3)
        forecast_type, _, _ = future_forecast_from_history(history)
        future_model = best
    else:
        best, monthly, metrics, predictions = "Unavailable", None, {}, {}
        forecast_type, future_predictions, future_model = future_forecast_from_history(history)
        if forecast_type == "limited_history":
            limitation = "Limited-history estimate: based on the latest three recorded monthly observations; historical support is limited."
        else:
            limitation = incomplete_history_message(missing_months)
    result = item_result(
        db, item, department_id, history, missing_months, latest, end,
        best, monthly, metrics, predictions, limitation, today, future_predictions,
    )
    result["future_forecast_type"] = forecast_type
    result["future_model"] = future_model
    result["future_forecast_warning"] = limitation if forecast_type == "limited_history" else None
    return result


def forecast_departments(db, school_id=None, department_id=None, item_id=None):
    results = []
    for school, department, item, history, missing_months in department_histories(
        db, school_id, department_id, item_id
    ):
        if not missing_months:
            series = pd.Series([point["actual"] for point in history], dtype=float)
            best, monthly, metrics, predictions, limitation = fit_forecast(series)
            monthly_demand = round(monthly, 2)
        else:
            best, metrics = "Unavailable", {}
            monthly_demand = None
            predictions = {}
            limitation = incomplete_history_message(missing_months)
        results.append({
            "school_id": school, "department_id": department, "item_id": item,
            "model": best, "monthly_demand": monthly_demand, "metrics": metrics,
            "model_predictions": predictions,
            "history_status": "sufficient" if not missing_months else "insufficient",
            "observed_months": len(history) - len(missing_months),
            "required_months": 12, "missing_months": missing_months,
            "limitation": limitation, "history": history,
        })
    return results
