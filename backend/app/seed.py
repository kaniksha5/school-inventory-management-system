"""Create an explicitly marked demonstration dataset in an empty database."""
from datetime import datetime, timezone, date, timedelta
import pandas as pd
from sqlalchemy import select
from .db import Session
from .models import *
from .sample_safety import require_approved_sample_database

def seed():
    with Session.begin() as db:
        require_approved_sample_database(db)
        if db.scalar(select(School.id).limit(1)):
            raise RuntimeError("Seed requires an empty database")
        cats = [Category(name=n) for n in ["Stationery","Science supplies","Sports equipment"]]
        suppliers = [Supplier(name=n,lead_days=d) for n,d in [("Campus Supplies",10),("Learning Goods",21)]]
        db.add_all(cats+suppliers)
        db.flush()
        add_demo_schools(db, cats, suppliers, list(enumerate(DEMO_SCHOOLS)))

DEMO_SCHOOLS = ["Demo Riverside Academy", "Demo Hillview School", "Demo Maplewood School",
                "Demo Lakeside Academy", "Demo Greenfield School"]

def add_demo_schools(db, cats, suppliers, schools):
    require_approved_sample_database(db)
    first = pd.Timestamp(date.today().replace(day=1)) - pd.DateOffset(months=12)
    for si,schoolname in schools:
        school = School(name=schoolname,demo=True)
        db.add(school)
        db.flush()
        for di,depname in enumerate(["General Studies","Science","Physical Education"]):
            dep = Department(school_id=school.id,name=depname)
            db.add(dep)
            db.flush()
            for ci,name in enumerate(["Exercise books","Lab kits","Practice balls"]):
                item = Item(sku=f"D{si+1}-{di+1}-{ci+1}",name=name,school_id=school.id,department_id=dep.id,category_id=cats[ci].id,supplier_id=suppliers[ci%2].id,lead_days=14+ci*3,safety=8,reorder=20,minimum=10,price=3+ci*4)
                db.add(item)
                db.flush()
                total=0
                for month in range(12):
                    ts = (first + pd.DateOffset(months=month,days=10)).to_pydatetime().replace(tzinfo=timezone.utc)
                    qty = 8 + ((month*7+di*3+ci*4+si*2)%15) + (month//4)*2
                    total += qty
                    db.add(Ledger(item_id=item.id,kind="OUT",quantity=qty,actor="Demo seed",timestamp=ts))
                initial = total+25+ci*8
                db.add(Ledger(item_id=item.id,kind="IN",quantity=initial,actor="Demo seed",timestamp=first.to_pydatetime().replace(tzinfo=timezone.utc)-timedelta(days=1)))
                item.on_hand = initial - total
                item.reserved = 0
                if ci==0:
                    db.add(Request(teacher="Demo Teacher",department_id=dep.id,item_id=item.id,quantity=3,reason="Class materials"))
                if ci==2:
                    db.add(Request(teacher="Demo Teacher",department_id=dep.id,item_id=item.id,quantity=4,reason="Sports lesson",status="Approved",comment="Approved for class"))
                    db.flush()
                    item.reserved += 4
                if ci==1:
                    order=Order(supplier_id=suppliers[ci%2].id,expected=date.today()+timedelta(days=10),status="Partial")
                    db.add(order)
                    db.flush()
                    line=OrderLine(order_id=order.id,item_id=item.id,quantity=40,received=10)
                    db.add(line)
                    db.flush()
                    db.add(Receipt(line_id=line.id,quantity=10))
                    db.add(Ledger(item_id=item.id,kind="IN",quantity=10,actor="Demo seed",reference=f"order:{order.id}"))
                    db.flush()
                    item.on_hand += 10

def expand_demo():
    """Add missing named demo schools without changing existing records."""
    with Session.begin() as db:
        require_approved_sample_database(db)
        existing = {s.name: s for s in db.scalars(select(School))}
        missing = [(i,n) for i,n in enumerate(DEMO_SCHOOLS) if n not in existing]
        if any(not existing[n].demo for n in DEMO_SCHOOLS if n in existing):
            raise RuntimeError("A demo school name is already used by a non-demo school")
        if len(existing) + len(missing) > 5:
            raise RuntimeError("Adding demo schools would exceed the five-school limit")
        if not missing:
            print("All five demo schools already exist.")
            return
        cats = [db.scalar(select(Category).where(Category.name == n))
                for n in ["Stationery","Science supplies","Sports equipment"]]
        suppliers = [db.scalar(select(Supplier).where(Supplier.name == n))
                     for n in ["Campus Supplies","Learning Goods"]]
        if not all(cats) or not all(suppliers):
            raise RuntimeError("Expected demo categories or suppliers are missing")
        add_demo_schools(db, cats, suppliers, missing)
        print(f"Added {len(missing)} demo schools.")

if __name__ == "__main__":
    import sys
    if "--expand" in sys.argv:
        expand_demo()
    else:
        seed()
