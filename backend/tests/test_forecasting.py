from datetime import date, datetime, time

import pytest
import pandas as pd
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.db import Base
from app.forecasting import forecast_departments, forecast_item, month_window, scores
from app.models import (
    Category,
    Department,
    Item,
    Ledger,
    MonthlyConsumption,
    School,
)
from app.services.forecasting.evaluation import aggregate_forecast_metrics
from app.services.forecasting.models.fit import fit_forecast, forecast_future
from app.services.forecasting.service import future_forecast_from_history

def test_scores():
    assert scores([10,20],[8,24]) == {"mae":3.0,"wape":0.2}

def test_zero_denominator():
    assert scores([0,0],[2,1]) == {"mae":1.5,"wape":None}


@pytest.mark.parametrize("selected_model", ["Moving average", "Exponential smoothing"])
def test_future_forecast_is_three_months_and_separate_from_holdout(selected_model):
    series = pd.Series([10, 12, 11, 14, 15, 13, 16, 18, 17, 20, 22, 21], dtype=float)
    selected, monthly, metrics, holdout, _ = fit_forecast(series)
    future = forecast_future(series, selected_model, 3)

    assert selected in metrics
    assert len(holdout[selected]) == 2
    assert len(future) == 3
    assert future != holdout[selected] + [monthly]
    assert all(value >= 0 for value in future)


@pytest.mark.parametrize(
    ("count", "expected_type", "expected_len"),
    [(0, "insufficient_history", 0), (1, "insufficient_history", 0),
     (2, "insufficient_history", 0), (3, "limited_history", 3),
     (6, "limited_history", 3), (11, "limited_history", 3),
     (12, "full_history", 0)],
)
def test_future_forecast_history_categories(count, expected_type, expected_len):
    history = [{"actual": float(i + 1)} for i in range(count)]
    forecast_type, future, model = future_forecast_from_history(history)
    assert forecast_type == expected_type
    assert len(future or []) == expected_len
    assert model == ("Moving Average" if expected_type == "limited_history" else
                     "Selected model" if expected_type == "full_history" else "Unavailable")


def test_limited_history_does_not_fill_missing_months_and_zero_is_observed():
    missing = [{"month": "2026-01", "actual": 0}, {"month": "2026-02", "actual": None},
               {"month": "2026-03", "actual": 6}, {"month": "2026-04", "actual": 9}]
    forecast_type, future, _ = future_forecast_from_history(missing)
    assert forecast_type == "limited_history"
    assert future == [5.0, 5.0, 5.0]
    assert sum(point["actual"] is not None for point in missing) == 3


@pytest.mark.parametrize(
    ("actual", "predicted", "expected_mae", "expected_wape"),
    [
        ([0, 0], [0, 0], 0.0, None),
        ([0, 0], [3, 2], 2.5, None),
        ([0, 5], [0, 4], 0.5, 0.2),
        ([2, 2], [5, 5], 3.0, 1.5),
    ],
)
def test_zero_demand_metric_cases(actual, predicted, expected_mae, expected_wape):
    result = scores(actual, predicted)

    assert result["mae"] == pytest.approx(expected_mae)
    if expected_wape is None:
        assert result["wape"] is None
    else:
        assert result["wape"] == pytest.approx(expected_wape)


def test_global_wape_is_weighted_and_per_item_wape_is_separate():
    results = [
        {
            "item_id": 1,
            "history_status": "sufficient",
            "history": [{"actual": 1}] * 10 + [{"actual": 1}, {"actual": 1}],
            "metrics": {"Moving average": {"mae": 14.0, "wape": 14.0}},
            "model_predictions": {"Moving average": [15.0, 15.0]},
        },
        {
            "item_id": 2,
            "history_status": "sufficient",
            "history": [{"actual": 25}] * 10 + [{"actual": 25}, {"actual": 30}],
            "metrics": {"Moving average": {"mae": 2.5, "wape": 0.0909090909}},
            "model_predictions": {"Moving average": [25.666667, 25.666667]},
        },
    ]

    summary = aggregate_forecast_metrics(results)["Moving average"]
    second_error = sum(
        abs(a-p)
        for a,p in zip([25,30],[25.666667,25.666667])
    )
    assert summary["global_wape"] == (28.0 + second_error) / 57
    assert summary["mean_per_item_wape"] == (14.0 + (sum(abs(a-p) for a,p in zip([25,30],[25.666667,25.666667])) / 55)) / 2
    assert summary["zero_demand_items"] == []
    assert summary["low_demand_items"] == [1]


def test_zero_demand_holdout_is_safe():
    result = {
        "item_id": 7,
        "history_status": "sufficient",
        "history": [{"actual": 1}] * 10 + [{"actual": 0}, {"actual": 0}],
        "metrics": {"Moving average": {"mae": 1.0, "wape": None}},
        "model_predictions": {"Moving average": [1.0, 1.0]},
    }
    summary = aggregate_forecast_metrics([result])
    assert summary["Moving average"]["global_wape"] is None
    assert summary["Moving average"]["mean_per_item_wape"] is None
    assert summary["Moving average"]["zero_demand_items"] == [7]
    assert summary["Moving average"]["zero_demand_item_count"] == 1
    assert summary["Moving average"]["low_demand_item_count"] == 0


def test_celery_forecast_response_includes_aggregate_metrics_and_zero_demand_count(monkeypatch):
    from app import worker

    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        school = School(name="Celery Forecast School")
        db.add(school)
        db.flush()
        department = Department(school_id=school.id, name="Science")
        category = Category(school_id=school.id, name="Supplies")
        db.add_all([department, category])
        db.flush()
        item = Item(
            name="Zero-demand item",
            school_id=school.id,
            category_id=category.id,
            unit="unit",
            on_hand=0,
            reserved=0,
        )
        db.add(item)
        db.flush()

        def zero_demand_forecast(_db, forecast_item):
            return {
                "item_id": forecast_item.id,
                "history_status": "sufficient",
                "history": [{"actual": 0}] * 12,
                "metrics": {"Moving average": {"mae": 0.0, "wape": None}},
                "model_predictions": {"Moving average": [0.0, 0.0]},
            }

        monkeypatch.setattr(worker, "Session", lambda: db)
        monkeypatch.setattr(worker, "forecast_item", zero_demand_forecast)
        result = worker.run_forecasts.run()

    assert set(result) == {"forecasts", "aggregate_metrics"}
    assert len(result["forecasts"]) == 1
    assert result["forecasts"][0]["item_id"] == item.id
    aggregate = result["aggregate_metrics"]["Moving average"]
    assert aggregate["item_count"] == 1
    assert aggregate["global_wape"] is None
    assert aggregate["mean_per_item_wape"] is None
    assert aggregate["mean_mae"] == 0.0
    assert aggregate["zero_demand_items"] == [item.id]
    assert aggregate["zero_demand_item_count"] == 1
    assert aggregate["low_demand_items"] == []
    assert aggregate["low_demand_item_count"] == 0


def test_forecast_requires_complete_monthly_history_and_keeps_gaps_unknown():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        school = School(name="Forecast School")
        db.add(school)
        db.flush()
        department = Department(school_id=school.id, name="Science")
        category = Category(school_id=school.id, name="Supplies")
        db.add_all([department, category])
        db.flush()
        item = Item(
            name="Paper", school_id=school.id, category_id=category.id, unit="ream",
            on_hand=100, reserved=0, lead_days=14, safety=5, reorder=10, minimum=1,
        )
        db.add(item)
        db.flush()
        _, _, months = month_window(date.today())
        missing_index = 5
        for index, month in enumerate(months):
            if index == missing_index:
                continue
            db.add(MonthlyConsumption(
                school_id=school.id, item_id=item.id, department_id=department.id,
                consumption_month=month.date(), quantity_used=index + 1,
            ))
        db.commit()

        result = forecast_item(db, item)
        assert result["history_status"] == "insufficient"
        assert result["missing_months"] == [months[missing_index].strftime("%Y-%m")]
        assert result["history"][missing_index]["actual"] is None
        assert result["history"][missing_index]["source"] is None
        assert result["monthly_demand"] is None
        assert result["shortage_flag"] is None
        assert result["quantity"] is None
        assert result["future_forecast_type"] == "limited_history"
        assert len(result["future_predictions"]) == 3
        assert "historical support is limited" in result["limitation"].lower()
    engine.dispose()


def test_stock_ledger_fills_missing_history_without_double_counting_monthly_data():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        school = School(name="Ledger Forecast School")
        db.add(school)
        db.flush()
        department = Department(school_id=school.id, name="Science")
        category = Category(school_id=school.id, name="Supplies")
        db.add_all([department, category])
        db.flush()
        item = Item(
            name="Markers", school_id=school.id, category_id=category.id, unit="box",
            on_hand=100, reserved=0, lead_days=14, safety=5, reorder=10, minimum=1,
        )
        db.add(item)
        db.flush()
        _, _, months = month_window(date.today())
        missing_index = 5
        for index, month in enumerate(months):
            if index != missing_index:
                db.add(MonthlyConsumption(
                    school_id=school.id, item_id=item.id, department_id=department.id,
                    consumption_month=month.date(), quantity_used=index + 1,
                ))
        timestamp = datetime.combine(months[missing_index].date(), time(hour=12))
        db.add(Ledger(
            id=1,
            school_id=school.id, item_id=item.id, department_id=department.id,
            user_id=1, kind="OUT", quantity=9, timestamp=timestamp,
        ))
        db.add(Ledger(
            id=2,
            school_id=school.id, item_id=item.id, department_id=department.id,
            user_id=1, kind="OUT", quantity=20, timestamp=datetime.combine(
                months[0].date(), time(hour=13)
            ),
        ))
        db.commit()

        result = forecast_item(db, item)
        assert result["history_status"] == "sufficient"
        assert result["history"][missing_index] == {
            "month": months[missing_index].strftime("%Y-%m"),
            "actual": 9.0,
            "source": "stock_ledger",
        }
        assert result["history"][0]["actual"] == 1.0
        assert result["history"][0]["source"] == "monthly_consumption"
        assert len(result["test_predictions"]) == 2
        assert "Moving average" in result["metrics"]
        assert result["monthly_demand"] is not None

        departments = forecast_departments(db, school_id=school.id)
        assert len(departments) == 1
        assert departments[0]["history_status"] == "sufficient"
        assert departments[0]["history"][missing_index]["source"] == "stock_ledger"
        assert len(departments[0]["history"]) == 12
    engine.dispose()

