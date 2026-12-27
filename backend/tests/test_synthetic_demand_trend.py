from datetime import date

from app.services.forecasting.synthetic_preview import synthetic_demand_trend


def test_synthetic_trends_are_item_specific_and_chronological():
    today = date(2026, 12, 15)
    chair = synthetic_demand_trend(5, "Classroom Chair", today)
    assert chair == synthetic_demand_trend(5, "Classroom Chair", today)
    pen = synthetic_demand_trend(2, "Pen", today)
    assert chair["synthetic"] and pen["synthetic"]
    assert chair["history"] != pen["history"]
    assert len(chair["history"]) == 12
    assert chair["history"][0]["month"] == "2025-12"
    assert chair["history"][-1]["month"] == "2026-11"
    assert all(point["actual"] > 0 for point in chair["history"])
    assert len(chair["test_predictions"]) == 2
    assert len(chair["model_predictions"]["Moving average"]) == 2
