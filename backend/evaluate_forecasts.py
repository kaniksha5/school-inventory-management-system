"""Evaluate the configured dataset without saving forecast records."""
from statistics import mean
from sqlalchemy import select
from app.db import Session
from app.models import Item
from app.forecasting import forecast_item

def evaluate():
    metrics = {}
    selected = {}
    with Session() as db:
        try:
            for item in db.scalars(select(Item)):
                result = forecast_item(db, item)
                selected[result["model"]] = selected.get(result["model"], 0) + 1
                for model, scores in result["metrics"].items():
                    metrics.setdefault(model, []).append(scores)
        finally:
            db.rollback()
    for model, rows in metrics.items():
        wapes = [r["wape"] for r in rows if r["wape"] is not None]
        print(f"{model}: items={len(rows)}, mean MAE={mean(r['mae'] for r in rows):.3f}, "
              f"mean WAPE={mean(wapes):.2%}" if wapes else f"{model}: WAPE undefined")
    print("Selected models:", selected)

if __name__ == "__main__":
    evaluate()
