"""Fit existing forecasting models and select the lowest-MAE result."""

import pandas as pd

from ..evaluation import scores
from .moving_average import predict as moving_average_predict, predict_future as moving_average_future
from .statsmodels_model import predict as statsmodels_predict, predict_future as statsmodels_future


def fit_forecast(series):
    train, test = series.iloc[:10], series.iloc[10:]
    baseline, baseline_next = moving_average_predict(series)
    metrics = {"Moving average": scores(test.tolist(), baseline)}
    predictions = {"Moving average": baseline}
    future = {"Moving average": baseline_next}
    limitation = ""

    if (train > 0).sum() >= 4:
        try:
            predicted, next_period = statsmodels_predict(series)
            metrics["Exponential smoothing"] = scores(test.tolist(), predicted)
            predictions["Exponential smoothing"] = predicted
            future["Exponential smoothing"] = next_period
        except (ValueError, RuntimeError, FloatingPointError):
            limitation = "Statsmodels fit failed; moving average remains available."
    else:
        limitation = "Fewer than four nonzero training months; moving average used."

    best = min(metrics, key=lambda name: metrics[name]["mae"])
    return best, future[best], metrics, predictions, limitation


def forecast_future(series, selected_model, periods=3):
    """Generate future-only monthly predictions, separate from holdout evaluation."""
    if selected_model == "Moving average":
        values = moving_average_future(series, periods)
    elif selected_model == "Exponential smoothing":
        values = statsmodels_future(series, periods)
    else:
        raise ValueError("A selected forecasting model is required")
    return [max(0.0, float(value)) for value in values]
