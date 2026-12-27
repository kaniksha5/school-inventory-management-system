"""Add synthetic forecast histories to the isolated demo school only."""
from datetime import date

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from prepare_forecast_test_data import load_models, test_connection


def main():
    models, forecast = load_models()
    engine = test_connection()
    try:
        with engine.begin() as connection:
            if connection.scalar(text("SELECT current_database()")) != "school_inventory_test":
                raise RuntimeError("Unexpected database")
            with Session(bind=connection) as db:
                schools = db.scalars(select(models.School).where(
                    models.School.name == "Synthetic Forecast Demo - Test Only"
                ).with_for_update()).all()
                if len(schools) != 1:
                    raise ValueError("Synthetic school missing or ambiguous")
                school = schools[0]
                departments = db.scalars(select(models.Department).where(
                    models.Department.school_id == school.id,
                    models.Department.name == "Synthetic Science",
                )).all()
                categories = db.scalars(select(models.Category).where(
                    models.Category.school_id == school.id,
                    models.Category.name == "Synthetic Supplies",
                )).all()
                if len(departments) != 1 or len(categories) != 1:
                    raise ValueError("Synthetic department or category missing")
                samples = {
                    "Synthetic Projector": (12, 3, [2,3,2,4,3,5,4,3,5,4,6,5]),
                    "Synthetic Notebook": (80, 10, [12,14,11,16,18,15,19,21,17,23,20,24]),
                    "Synthetic Beaker": (40, 8, [5,6,7,6,8,7,9,8,7,3,2,2]),
                }
                today = date.today()
                current = today.year * 12 + today.month - 1
                added = 0
                for name, (stock, threshold, quantities) in samples.items():
                    existing = db.scalars(select(models.Item).where(
                        models.Item.school_id == school.id, models.Item.name == name
                    )).all()
                    if existing:
                        if len(existing) != 1 or forecast(db, existing[0])["history_status"] != "sufficient":
                            raise ValueError("Existing synthetic item needs manual review")
                        continue
                    item = models.Item(
                        school_id=school.id, category_id=categories[0].id, name=name,
                        unit="pieces", on_hand=stock, reserved=0, lead_days=30,
                        safety=5, reorder=threshold, minimum=5,
                    )
                    db.add(item)
                    db.flush()
                    for index, quantity in enumerate(quantities):
                        year, month = divmod(current - (12 - index), 12)
                        db.add(models.MonthlyConsumption(
                            school_id=school.id, item_id=item.id, department_id=departments[0].id,
                            consumption_month=date(year, month + 1, 1), quantity_used=quantity,
                        ))
                    db.flush()
                    result = forecast(db, item)
                    if result["observed_months"] != 12 or result["history_status"] != "sufficient":
                        raise RuntimeError("Forecast validation failed")
                    added += 1
                db.commit()
        print("Verified school_inventory_test. Synthetic items added:", added)
    finally:
        engine.dispose()


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print("Stopped safely:", type(exc).__name__, "(connection details withheld)")
        raise SystemExit(1)
