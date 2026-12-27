"""Populate an example item only in the isolated synthetic forecasting school."""
import argparse
from datetime import date, datetime, time

from sqlalchemy import inspect, select, text
from sqlalchemy.orm import Session

from prepare_forecast_test_data import load_models, test_connection


def populate(apply, item_name):
    models, forecast_item = load_models()
    engine = test_connection()
    try:
        with engine.begin() as connection:
            if connection.scalar(text("SELECT current_database()")) != "school_inventory_test":
                raise RuntimeError("Database identity mismatch")
            print("Database identity verified: school_inventory_test")
            with Session(bind=connection) as db:
                schools = db.scalars(select(models.School).where(
                    models.School.name == "Synthetic Forecast Demo - Test Only"
                ).with_for_update()).all()
                if len(schools) != 1:
                    raise ValueError("Expected exactly one synthetic demo school")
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
                    raise ValueError("Synthetic department or category missing or ambiguous")
                items = db.scalars(select(models.Item).where(
                    models.Item.school_id == school.id, models.Item.name == item_name
                ).with_for_update()).all()
                if len(items) > 1:
                    raise ValueError("Ambiguous synthetic item")
                item = items[0] if items else None
                if item:
                    monthly = db.scalar(select(models.MonthlyConsumption.id).where(
                        models.MonthlyConsumption.school_id == school.id,
                        models.MonthlyConsumption.item_id == item.id,
                    ).limit(1))
                    ledger = db.scalar(select(models.Ledger.id).where(
                        models.Ledger.school_id == school.id,
                        models.Ledger.item_id == item.id,
                    ).limit(1))
                    if monthly is not None or ledger is not None:
                        raise ValueError("Item already has history; existing records were preserved")
                user_column = next(column for column in inspect(connection).get_columns("stock_ledger")
                                   if column["name"] == "user_id")
                can_add_movements = user_column["nullable"]
                if not apply:
                    print("Preview: 12 monthly records; ledger movements:", "yes" if can_add_movements else "no")
                    print("Run with --apply to write only to the synthetic test school.")
                    return
                if item is None:
                    item = models.Item(
                        school_id=school.id, category_id=categories[0].id, name=item_name, unit="pieces",
                        on_hand=40 if can_add_movements else 0, reserved=0,
                        lead_days=30, safety=10, reorder=15, minimum=10,
                    )
                    db.add(item)
                    db.flush()
                    new_item = True
                else:
                    new_item = False
                today = date.today()
                current = today.year * 12 + today.month - 1
                quantities = (14, 18, 16, 22, 19, 24, 20, 26, 23, 28, 25, 30)
                for index, quantity in enumerate(quantities):
                    year, month = divmod(current - (12 - index), 12)
                    stamp = date(year, month + 1, 1)
                    db.add(models.MonthlyConsumption(
                        school_id=school.id, item_id=item.id, department_id=departments[0].id,
                        consumption_month=stamp, quantity_used=quantity,
                    ))
                    if can_add_movements:
                        # Keep existing balances unchanged. A new item starts at zero
                        # before its first receipt and ends with 40 units on hand.
                        incoming = quantity + (40 if new_item and index == 0 else 0)
                        for kind, amount, day in (("IN", incoming, 5), ("OUT", quantity, 20)):
                            db.add(models.Ledger(
                                school_id=school.id, item_id=item.id,
                                department_id=departments[0].id if kind == "OUT" else None,
                                user_id=None, kind=kind, quantity=amount,
                                reference_type="SYNTHETIC", notes="Synthetic test history",
                                timestamp=datetime.combine(stamp.replace(day=day), time.min),
                            ))
                db.flush()
                result = forecast_item(db, item)
                if result["observed_months"] != 12 or result["history_status"] != "sufficient":
                    raise RuntimeError("Forecast history validation failed")
                school_id, item_id = school.id, item.id
                db.commit()
        print("Committed synthetic history for", item_name, "School ID:", school_id, "Item ID:", item_id)
        print("Verified 12 months, with 10 training and 2 holdout observations.")
        print("Stock movement records:", 24 if can_add_movements else 0)
    finally:
        engine.dispose()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--item-name", choices=("Pen", "Classroom Chair"), default="Pen")
    args = parser.parse_args()
    try:
        populate(args.apply, args.item_name)
    except Exception as exc:
        print("Stopped safely:", type(exc).__name__, "(connection details withheld)")
        raise SystemExit(1)
