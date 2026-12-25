"""Moving-average baseline. The final three training observations are averaged."""


def predict(series):
    train = series.iloc[:10]
    holdout = [float(train.iloc[-3:].mean())] * 2
    next_period = float(series.iloc[-3:].mean())
    return holdout, next_period
