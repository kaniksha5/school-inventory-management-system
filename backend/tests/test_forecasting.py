from datetime import date, datetime, time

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

def test_scores():
    assert scores([10,20],[8,24]) == {"mae":3.0,"wape":0.2}

def test_zero_denominator():
    assert scores([0,0],[2,1]) == {"mae":1.5,"wape":None}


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
        assert "no forecast or reorder recommendation" in result["limitation"]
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

