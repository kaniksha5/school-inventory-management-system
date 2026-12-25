"""Forecast evaluation metrics shared by all model implementations."""


def scores(actual, predicted):
    error = sum(abs(float(a) - float(p)) for a, p in zip(actual, predicted))
    total = sum(abs(float(a)) for a in actual)
    return {
        "mae": error / len(actual) if len(actual) else None,
        "wape": error / total if total else None,
    }
