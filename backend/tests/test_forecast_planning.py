from datetime import date, timedelta

import pandas as pd
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.db import Base
from app.forecasting import fit_forecast, forecast_departments, forecast_item, month_window
from app.models import Category, Department, Item, MonthlyConsumption, Order, OrderLine, School, Supplier


@pytest.fixture
def db():
    # This engine is independent of the application's configured database.
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        yield session
    engine.dispose()


def make_inventory(db):
    school = School(name="Test school")
    db.add(school)
    db.flush()
    departments = [Department(school_id=school.id, name=name) for name in ("Science", "Arts")]
    category = Category(school_id=school.id, name="Supplies")
    supplier = Supplier(school_id=school.id, name="Test supplier")
    db.add_all([*departments, category, supplier])
    db.flush()
    item = Item(name="Paper", school_id=school.id, category_id=category.id, unit="ream",
                on_hand=6, reserved=2, lead_days=30, safety=5, reorder=10, minimum=12)
    db.add(item)
    db.flush()
    return school, departments, supplier, item


def test_holdout_predictions_do_not_use_test_values():
    first = pd.Series([10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21], dtype=float)
    changed = first.copy()
    changed.iloc[10:] = [200, 300]
    _, _, metrics, predictions, _ = fit_forecast(first)
    _, _, _, changed_predictions, _ = fit_forecast(changed)
    assert set(predictions) == {"Moving average", "Exponential smoothing"}
    assert predictions == changed_predictions
    assert predictions["Moving average"] == [18.0, 18.0]
    for model, predicted in predictions.items():
        errors = [abs(a - p) for a, p in zip(first.iloc[10:], predicted)]
        assert metrics[model]["mae"] == pytest.approx(sum(errors) / 2)
        assert metrics[model]["wape"] == pytest.approx(sum(errors) / 41)


def test_reorder_uses_outstanding_confirmed_deliveries_and_minimum(db):
    school, departments, supplier, item = make_inventory(db)
    today = date.today()
    _, _, months = month_window(today)
    for month in months:
        db.add(MonthlyConsumption(school_id=school.id, item_id=item.id,
                                  department_id=departments[0].id,
                                  consumption_month=month.date(), quantity_used=10))
    for status, days, ordered, received in [
        ("Confirmed", 10, 5, 2), ("Partial", 15, 4, 2),
        ("Pending", 10, 100, 0), ("Confirmed", 31, 100, 0),
    ]:
        order = Order(school_id=school.id, supplier_id=supplier.id, created_by=1,
                      status=status, order_date=today, expected=today + timedelta(days=days))
        db.add(order)
        db.flush()
        db.add(OrderLine(order_id=order.id, item_id=item.id, quantity=ordered, received=received))
    db.flush()
    result = forecast_item(db, item)
    assert result["available"] == 4
    assert result["lead_incoming"] == 5
    assert result["shortage"] == 1
    assert result["quantity"] == 12
    assert result["underutilised"] is False


def test_department_trends_apply_selected_filters(db):
    school, departments, _, item = make_inventory(db)
    _, _, months = month_window()
    for department in departments:
        for month in months:
            db.add(MonthlyConsumption(school_id=school.id, item_id=item.id,
                                      department_id=department.id, consumption_month=month.date(),
                                      quantity_used=2))
    db.flush()
    rows = forecast_departments(db, school_id=school.id, department_id=departments[0].id,
                                item_id=item.id)
    assert len(rows) == 1
    assert rows[0]["department_id"] == departments[0].id


def test_stale_history_does_not_trigger_recent_underutilisation(db):
    school, departments, _, item = make_inventory(db)
    item.on_hand = 100
    latest = date.today().replace(day=1) - timedelta(days=40)
    _, _, months = month_window(latest=latest)
    for month in months:
        db.add(MonthlyConsumption(school_id=school.id, item_id=item.id,
                                  department_id=departments[0].id,
                                  consumption_month=month.date(), quantity_used=1))
    db.flush()
    result = forecast_item(db, item)
    assert result["underutilised"] is False
    assert "Insufficient" in result["underutilisation_reason"]


@pytest.mark.parametrize("recent, expected", [([5, 5, 9], True), ([5, 5, 10], False)])
def test_underutilisation_uses_strict_twenty_percent_threshold(db, recent, expected):
    school, departments, _, item = make_inventory(db)
    item.on_hand = 100
    _, _, months = month_window()
    for month, quantity in zip(months, [10] * 9 + recent):
        db.add(MonthlyConsumption(school_id=school.id, item_id=item.id,
                                  department_id=departments[0].id,
                                  consumption_month=month.date(), quantity_used=quantity))
    db.flush()
    result = forecast_item(db, item)
    assert result["underutilised"] is expected
