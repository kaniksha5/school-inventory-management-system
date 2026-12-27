"""Generate illustrative demand trends without reading or writing inventory history."""
from datetime import date
from hashlib import sha256
from math import pi, sin
from random import Random

import pandas as pd

from .models.fit import fit_forecast


def synthetic_demand_trend(item_id: int, item_name: str, today: date | None = None):
    today = today or date.today()
    seed = int.from_bytes(sha256(f"{item_id}:{item_name}".encode()).digest()[:8], "big")
    random = Random(seed)
    base = 12 + seed % 35
    amplitude = 3 + (seed >> 8) % 8
    phase = (seed >> 16) % 12
    slope = ((seed >> 24) % 7 - 2) / 3
    current = today.year * 12 + today.month - 1
    history = []
    for index in range(12):
        year, month = divmod(current - 12 + index, 12)
        quantity = max(1, round(base + amplitude * sin(2 * pi * (index + phase) / 12)
                                + slope * index + random.randint(-3, 3)))
        history.append({"month": f"{year:04d}-{month + 1:02d}", "actual": quantity})
    series = pd.Series([point["actual"] for point in history], dtype=float)
    model, demand, metrics, predictions, _ = fit_forecast(series)
    return {
        "synthetic": True, "item_id": item_id, "history": history,
        "model": model, "monthly_demand": demand, "metrics": metrics,
        "model_predictions": predictions, "test_predictions": predictions[model],
        "peak_month": max(history, key=lambda point: point["actual"])["month"],
    }
