"""Add two synthetic department histories to the isolated forecast test example."""
import argparse
from datetime import date

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from prepare_forecast_test_data import load_models, test_connection


def expand(apply):
    models, _ = load_models()
    from app.services.forecasting.data import department_histories

    engine = test_connection()
    try:
        with engine.begin() as connection:
            if connection.scalar(text("SELECT current_database()")) != "school_inventory_test":
                raise RuntimeError("Database identity mismatch")
            print("Database identity verified: school_inventory_test")
            with Session(bind=connection) as db:
                schools = db.scalars(select(models.School).where(
                    models.School.name == "Synthetic Forecast Demo - Test Only"
                )).all()
                if len(schools) != 1:
                    raise ValueError("Expected exactly one synthetic school")
                school = schools[0]
                items = db.scalars(select(models.Item).where(
                    models.Item.school_id == school.id,
                    models.Item.name == "Synthetic Lab Kits",
                )).all()
                if len(items) != 1:
                    raise ValueError("Expected exactly one synthetic item")
                item = items[0]
                science = db.scalars(select(models.Department).where(
                    models.Department.school_id == school.id,
                    models.Department.name == "Synthetic Science",
                )).all()
                if len(science) != 1:
                    raise ValueError("Expected exactly one synthetic science department")
                months = db.scalars(select(models.MonthlyConsumption.consumption_month).where(
                    models.MonthlyConsumption.school_id == school.id,
                    models.MonthlyConsumption.item_id == item.id,
                    models.MonthlyConsumption.department_id == science[0].id,
                ).order_by(models.MonthlyConsumption.consumption_month)).all()
                indices = [month.year * 12 + month.month for month in months]
                if (len(indices) != 12 or any(month.day != 1 for month in months)
                        or indices != list(range(indices[0], indices[0] + 12))
                        or months[-1] >= date.today().replace(day=1)):
                    raise ValueError("Expected twelve consecutive completed synthetic months")
                additions = {
                    "Synthetic Mathematics": [10, 12, 11, 14, 13, 15, 16, 14, 17, 18, 16, 19],
                    "Synthetic Languages": [8, 9, 11, 10, 12, 12, 14, 13, 15, 14, 16, 17],
                }
                existing = db.scalars(select(models.Department.name).where(
                    models.Department.school_id == school.id,
                    models.Department.name.in_(additions),
                )).all()
                if existing:
                    raise ValueError("Synthetic target departments already exist; no changes made")
                if not apply:
                    print("Preview: two departments and 24 monthly consumption records.")
                    return
                for name, quantities in additions.items():
                    department = models.Department(school_id=school.id, name=name)
                    db.add(department)
                    db.flush()
                    db.add_all(models.MonthlyConsumption(
                        school_id=school.id, department_id=department.id, item_id=item.id,
                        consumption_month=month, quantity_used=quantity,
                    ) for month, quantity in zip(months, quantities))
                db.flush()
                histories = department_histories(db, school_id=school.id, item_id=item.id)
                targets = db.scalars(select(models.Department.id).where(
                    models.Department.school_id == school.id,
                    models.Department.name.in_(additions),
                )).all()
                validated = {department for _, department, _, history, missing in histories
                             if len(history) == 12 and not missing}
                if not set(targets).issubset(validated) or len(targets) != 2:
                    raise RuntimeError("Forecast history validation failed")
                db.commit()
        print("Committed two synthetic departments and 24 monthly records.")
        print("Verified 12 months for each new department.")
    finally:
        engine.dispose()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    try:
        expand(args.apply)
    except Exception as exc:
        print("Stopped safely:", type(exc).__name__, "(connection details withheld)")
        raise SystemExit(1)
