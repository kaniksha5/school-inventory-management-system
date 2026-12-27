"""Moving-average baseline. The final three training observations are averaged."""


def predict(series):
    train = series.iloc[:10]
    holdout = [float(train.iloc[-3:].mean())] * 2
    next_period = float(series.iloc[-3:].mean())
    return holdout, next_period


def predict_future(series, periods=3):
    """Forecast future months from the full history using the moving-average baseline."""
    value = float(series.iloc[-3:].mean())
    return [value] * periods
