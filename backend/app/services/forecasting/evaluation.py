"""Forecast evaluation metrics shared by all model implementations."""

from statistics import mean


LOW_DEMAND_HOLDOUT_THRESHOLD = 10.0


def scores(actual, predicted):
    error = sum(abs(float(a) - float(p)) for a, p in zip(actual, predicted))
    total = sum(abs(float(a)) for a in actual)
    return {
        "mae": error / len(actual) if len(actual) else None,
        "wape": error / total if total else None,
    }


def aggregate_forecast_metrics(results):
    """Aggregate global and mean-per-item metrics for completed forecast holdouts."""
    model_results = {}

    for result in results:
        if result.get("history_status") != "sufficient":
            continue

        history = result.get("history") or []
        holdout = history[10:12]
        actual = [point.get("actual") for point in holdout]
        if len(actual) != 2 or any(value is None for value in actual):
            continue

        actual = [float(value) for value in actual]
        actual_total = sum(actual)
        predictions = result.get("model_predictions") or {}

        for model, metric in (result.get("metrics") or {}).items():
            predicted = predictions.get(model)
            if not isinstance(predicted, (list, tuple)) or len(predicted) != 2:
                continue

            predicted = [float(value) for value in predicted]
            absolute_error = sum(
                abs(actual_value - predicted_value)
                for actual_value, predicted_value in zip(actual, predicted)
            )
            mae = sum(
                abs(actual_value - predicted_value)
                for actual_value, predicted_value in zip(actual, predicted)
            ) / 2

            row = model_results.setdefault(model, {
                "item_count": 0,
                "absolute_error": 0.0,
                "actual_total": 0.0,
                "mae_values": [],
                "per_item_wape_values": [],
                "zero_demand_items": [],
                "low_demand_items": [],
            })
            row["item_count"] += 1
            row["absolute_error"] += absolute_error
            row["actual_total"] += actual_total
            row["mae_values"].append(mae)

            if actual_total > 0:
                row["per_item_wape_values"].append(absolute_error / actual_total)
            else:
                row["zero_demand_items"].append(result.get("item_id"))

            if 0 < actual_total <= LOW_DEMAND_HOLDOUT_THRESHOLD:
                row["low_demand_items"].append(result.get("item_id"))

    summary = {}
    for model, row in model_results.items():
        summary[model] = {
            "item_count": row["item_count"],
            "global_wape": (
                row["absolute_error"] / row["actual_total"]
                if row["actual_total"] > 0
                else None
            ),
            "mean_per_item_wape": (
                mean(row["per_item_wape_values"])
                if row["per_item_wape_values"]
                else None
            ),
            "mean_mae": mean(row["mae_values"]) if row["mae_values"] else None,
            "zero_demand_items": row["zero_demand_items"],
            "low_demand_items": row["low_demand_items"],
            "zero_demand_item_count": len(row["zero_demand_items"]),
            "low_demand_item_count": len(row["low_demand_items"]),
        }
    return summary
