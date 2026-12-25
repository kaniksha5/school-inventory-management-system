"""Compatibility facade for the forecasting service.

New code should import the public forecasting interface from
``app.services.forecasting``. This module remains for existing callers.
"""

from .services.forecasting import (
    fit_forecast,
    forecast_departments,
    forecast_item,
    month_window,
    scores,
)
from .services.forecasting.data import (
    history_status as _history_status,
    incomplete_history_message as _incomplete_history_message,
    item_history as _history_window,
)

__all__ = [
    "fit_forecast",
    "forecast_departments",
    "forecast_item",
    "month_window",
    "scores",
]
