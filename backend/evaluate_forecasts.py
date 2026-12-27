"""Evaluate the configured dataset without saving forecast records."""
from sqlalchemy import select
from app.db import Session
from app.models import Item
from app.forecasting import forecast_item
from app.services.forecasting.evaluation import aggregate_forecast_metrics

def evaluate():
    selected = {}
    results = []
    with Session() as db:
        try:
            for item in db.scalars(select(Item)):
                result = forecast_item(db, item)
                results.append(result)
                selected[result["model"]] = selected.get(result["model"], 0) + 1
        finally:
            db.rollback()
    for model, metrics in aggregate_forecast_metrics(results).items():
        global_wape = (
            f"{metrics['global_wape']:.2%}"
            if metrics["global_wape"] is not None
            else "undefined"
        )
        mean_wape = (
            f"{metrics['mean_per_item_wape']:.2%}"
            if metrics["mean_per_item_wape"] is not None
            else "undefined"
        )
        mean_mae = (
            f"{metrics['mean_mae']:.3f}"
            if metrics["mean_mae"] is not None
            else "undefined"
        )
        print(
            f"{model}: items={metrics['item_count']}, "
            f"global WAPE={global_wape}, "
            f"mean per-item WAPE={mean_wape}, "
            f"mean MAE={mean_mae}"
        )
    print("Selected models:", selected)

if __name__ == "__main__":
    evaluate()
