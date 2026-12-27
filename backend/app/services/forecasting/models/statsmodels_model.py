"""Statsmodels exponential-smoothing predictions."""

from math import isfinite

from statsmodels.tsa.holtwinters import ExponentialSmoothing


def predict(series):
    train = series.iloc[:10]
    fitted = ExponentialSmoothing(
        train.to_numpy(), trend="add", initialization_method="estimated"
    ).fit()
    holdout = [max(0.0, float(value)) for value in fitted.forecast(2)]
    full = ExponentialSmoothing(
        series.to_numpy(), trend="add", initialization_method="estimated"
    ).fit()
    next_period = max(0.0, float(full.forecast(1)[0]))
    if not all(isfinite(value) for value in holdout + [next_period]):
        raise ValueError("Non-finite forecast")
    return holdout, next_period


def predict_future(series, periods=3):
    """Fit the existing additive-trend model to all history and forecast future months."""
    fitted = ExponentialSmoothing(
        series.to_numpy(), trend="add", initialization_method="estimated"
    ).fit()
    values = [max(0.0, float(value)) for value in fitted.forecast(periods)]
    if not all(isfinite(value) for value in values):
        raise ValueError("Non-finite forecast")
    return values
