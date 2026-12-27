"""Preview or explicitly insert sample monthly consumption for one school item.

Run from the project root with the project virtual environment:
  python -m backend.app.sample_consumption --school-id 1 --item-id 1 --department-id 1
Add --apply only after reviewing the target and confirming it is a demo dataset.
Existing monthly records are never overwritten.
"""
import argparse
from datetime import date

from sqlalchemy import select

from .db import Session
from .models import Department, Item, MonthlyConsumption, School
from .sample_safety import require_approved_sample_database


def sample_months(today: date) -> list[tuple[date, int]]:
    """Twelve completed calendar months, oldest first, with deterministic usage."""
    current = today.year * 12 + today.month - 1
    seasonal = (12, 15, 19, 21, 17, 14, 11, 13, 20, 24, 18, 10)
    result = []
    for offset in range(12, 0, -1):
        year, month = divmod(current - offset, 12)
        result.append((date(year, month + 1, 1), seasonal[month]))
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--school-id", type=int, required=True)
    parser.add_argument("--item-id", type=int, required=True)
    parser.add_argument("--department-id", type=int, required=True)
    parser.add_argument("--apply", action="store_true", help="Insert the previewed sample records")
    args = parser.parse_args(argv)
    today = date.today()
    rows = sample_months(today)
    with Session.begin() as db:
        if args.apply:
            require_approved_sample_database(db)
        school = db.get(School, args.school_id)
        item_query = select(Item).where(Item.id == args.item_id)
        if args.apply:
            item_query = item_query.with_for_update()
        item = db.scalar(item_query)
        department = db.get(Department, args.department_id)
        if not school or not item or not department:
            parser.error("School, item or department does not exist.")
        if item.school_id != school.id or department.school_id != school.id:
            parser.error("Item and department must belong to the selected school.")
        existing = db.scalars(select(MonthlyConsumption.consumption_month).where(
            MonthlyConsumption.school_id == school.id,
            MonthlyConsumption.item_id == item.id,
            MonthlyConsumption.department_id == department.id,
            MonthlyConsumption.consumption_month >= rows[0][0],
            MonthlyConsumption.consumption_month < today.replace(day=1),
        )).all()
        occupied = {(d.year, d.month) for d in existing}
        if occupied:
            parser.error("Monthly records already exist in this period. Nothing was inserted.")
        print(f"School {school.id}, item {item.id}, department {department.id}")
        for month, quantity in rows:
            print(f"{month:%Y-%m}: {quantity} units")
        if not args.apply:
            print("Dry run only. No records inserted.")
            return
        db.add_all(MonthlyConsumption(
            school_id=school.id, item_id=item.id, department_id=department.id,
            consumption_month=month, quantity_used=quantity,
        ) for month, quantity in rows)
    print("Inserted 12 sample monthly consumption records.")


if __name__ == "__main__":
    main()
