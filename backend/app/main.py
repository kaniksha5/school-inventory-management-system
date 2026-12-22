from datetime import date
import json
from fastapi import FastAPI, Depends, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from sqlalchemy import select, func, inspect, update
from sqlalchemy.exc import IntegrityError, OperationalError
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session
from .db import get_db
from .models import *
from .auth import router as auth_router
from .security import current_user, require_department, require_roles
from .forecasting import forecast_item

app = FastAPI(title="School Inventory")
app.include_router(auth_router)

@app.exception_handler(IntegrityError)
async def handle_integrity_error(request, error):
    return JSONResponse(status_code=409, content={"detail":"Record conflicts with existing data"})

@app.exception_handler(OperationalError)
async def handle_database_unavailable(request, error):
    return JSONResponse(status_code=503, content={"detail":"Database is unavailable. Check the configured PostgreSQL service."})

import os
app.add_middleware(CORSMiddleware, allow_origins=[o.strip() for o in os.environ.get("FRONTEND_ORIGIN","http://localhost:5173").split(",") if o.strip()], allow_credentials=True, allow_methods=["GET","POST","PUT","PATCH","DELETE"], allow_headers=["Content-Type","X-CSRF-Token"])

def serialize(obj):
    return {c.key: getattr(obj,c.key) for c in inspect(obj).mapper.column_attrs}

def require(db, model, id, lock=False):
    query = select(model).where(model.id == id)
    if lock:
        query = query.with_for_update()
    obj = db.scalar(query)
    if obj is None:
        raise HTTPException(404, "Record not found")
    return obj

def balance(db, item_id):
    b = db.scalar(select(Balance).where(Balance.item_id == item_id).with_for_update())
    if not b:
        raise HTTPException(404, "Balance not found")
    return b

def available(b):
    return b.on_hand - b.used - b.reserved

def change_balance(db, item_id, *, reserve=0, issue=0, incoming=0, outgoing=0):
    # Conditional writes also protect SQLite, where FOR UPDATE is ignored.
    q = update(Balance).where(Balance.item_id == item_id,
        Balance.on_hand - Balance.used - Balance.reserved >= reserve + outgoing,
        Balance.reserved >= issue)
    q = q.values(on_hand=Balance.on_hand + incoming,
                 reserved=Balance.reserved + reserve - issue,
                 used=Balance.used + issue + outgoing)
    if db.execute(q).rowcount != 1:
        raise HTTPException(409, "Insufficient stock or missing balance")

def move(db, item_id, qty, kind, actor, reference=""):
    if qty <= 0 or kind not in ("IN","OUT"):
        raise HTTPException(400,"Invalid stock movement")
    change_balance(db, item_id, incoming=qty if kind=="IN" else 0,
                   outgoing=qty if kind=="OUT" else 0)
    db.add(Ledger(item_id=item_id, quantity=qty, kind=kind, actor=actor, reference=reference))

class ItemInput(BaseModel):
    sku: str = Field(min_length=1,max_length=60)
    name: str = Field(min_length=1,max_length=160)
    school_id: int
    department_id: int
    category_id: int
    supplier_id: int
    lead_days: int = Field(default=14, ge=1)
    safety: int = Field(default=5, ge=0)
    reorder: int = Field(default=10, ge=0)
    minimum: int = Field(default=1, ge=1)
    price: float = Field(default=0, ge=0)

class MasterInput(BaseModel):
    name: str = Field(min_length=1,max_length=160)
    school_id: int | None = None
    lead_days: int = Field(default=14,ge=1)

class Movement(BaseModel):
    item_id: int
    quantity: int = Field(gt=0)
    kind: str

class RequestInput(BaseModel):
    item_id: int
    quantity: int = Field(gt=0)
    reason: str = Field(min_length=1)

class Decision(BaseModel):
    action: str
    comment: str = ""

class LineInput(BaseModel):
    item_id: int
    quantity: int = Field(gt=0)

class OrderInput(BaseModel):
    supplier_id: int
    expected: date
    lines: list[LineInput] = Field(min_length=1)

class Receive(BaseModel):
    line_id: int
    quantity: int = Field(gt=0)

@app.get("/api/health")
def health(db: Session = Depends(get_db)):
    db.execute(select(1))
    return {"status":"ok"}

masters = {"schools":School,"departments":Department,"categories":Category,"suppliers":Supplier}

@app.get("/api/masters")
def list_masters(user: User = Depends(current_user), db: Session = Depends(get_db)):
    result = {k:[serialize(x) for x in db.scalars(select(m)).all()] for k,m in masters.items()}
    if user.role != "Administrator":
        department = db.get(Department, user.department_id) if user.department_id else None
        result["departments"] = [serialize(department)] if department else []
        school = db.get(School, department.school_id) if department else None
        result["schools"] = [serialize(school)] if school else []
    return result

@app.post("/api/masters/{kind}")
def add_master(kind: str, data: MasterInput, user: User = Depends(current_user), db: Session = Depends(get_db)):
    require_roles(user, "Administrator")
    if kind not in masters:
        raise HTTPException(404)
    if kind == "schools" and db.scalar(select(func.count()).select_from(School)) >= 5:
        raise HTTPException(409, "This project supports up to five schools")
    values = {"name":data.name}
    if kind == "departments":
        if data.school_id is None:
            raise HTTPException(400,"School required")
        require(db,School,data.school_id)
        values["school_id"] = data.school_id
    if kind == "suppliers":
        values["lead_days"] = data.lead_days
    obj = masters[kind](**values)
    db.add(obj)
    db.commit()
    return serialize(obj)

@app.put("/api/masters/{kind}/{id}")
def edit_master(kind: str, id: int, data: MasterInput, user: User = Depends(current_user), db: Session = Depends(get_db)):
    require_roles(user, "Administrator")
    if kind not in masters:
        raise HTTPException(404)
    obj = require(db, masters[kind], id)
    if kind == "departments":
        if data.school_id is None:
            raise HTTPException(400, "School required")
        require(db, School, data.school_id)
        if obj.school_id != data.school_id:
            if db.scalar(select(Item.id).where(Item.department_id == id).limit(1)) or db.scalar(select(Request.id).where(Request.department_id == id).limit(1)):
                raise HTTPException(409, "A department with inventory or requests cannot move schools")
        obj.school_id = data.school_id
    if kind == "suppliers":
        obj.lead_days = data.lead_days
    obj.name = data.name
    db.commit()
    return serialize(obj)

def validate_item(db,data):
    require(db,School,data.school_id)
    dep = require(db,Department,data.department_id)
    require(db,Category,data.category_id)
    require(db,Supplier,data.supplier_id)
    if dep.school_id != data.school_id:
        raise HTTPException(400,"Department belongs to another school")

@app.get("/api/items")
def items(user: User = Depends(current_user), db: Session = Depends(get_db)):
    result = []
    query = select(Item,Balance).join(Balance)
    if user.role != "Administrator":
        require_roles(user, "HOD", "Teacher", "Staff")
        query = query.where(Item.department_id == user.department_id)
    for i,b in db.execute(query):
        result.append({**serialize(i),**serialize(b),"on_hand":b.on_hand-b.used,"available":available(b)})
    return result

@app.post("/api/items")
def add_item(data: ItemInput, user: User = Depends(current_user), db: Session = Depends(get_db)):
    require_roles(user, "Administrator", "HOD")
    require_department(user, data.department_id)
    validate_item(db,data)
    if db.scalar(select(Item).where(Item.sku == data.sku)):
        raise HTTPException(409,"SKU already exists")
    obj = Item(**data.model_dump())
    db.add(obj)
    db.flush()
    db.add(Balance(item_id=obj.id,on_hand=0,reserved=0,used=0))
    db.commit()
    return serialize(obj)

@app.put("/api/items/{id}")
def edit_item(id: int, data: ItemInput, user: User = Depends(current_user), db: Session = Depends(get_db)):
    require_roles(user, "Administrator", "HOD")
    obj = require(db,Item,id)
    require_department(user, obj.department_id)
    require_department(user, data.department_id)
    validate_item(db,data)
    if obj.department_id != data.department_id and (db.scalar(select(Ledger.id).where(Ledger.item_id == id).limit(1)) or db.scalar(select(Request.id).where(Request.item_id == id).limit(1))):
        raise HTTPException(409, "Items with stock or request history cannot change department")
    for k,v in data.model_dump().items():
        setattr(obj,k,v)
    db.commit()
    return serialize(obj)

@app.delete("/api/items/{id}")
def delete_item(id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    require_roles(user, "Administrator")
    obj = require(db,Item,id,True)
    b = balance(db,id)
    if db.scalar(select(Ledger.id).where(Ledger.item_id == id).limit(1)) or db.scalar(select(Request.id).where(Request.item_id == id).limit(1)) or db.scalar(select(OrderLine.id).where(OrderLine.item_id == id).limit(1)) or db.scalar(select(Forecast.id).where(Forecast.item_id == id).limit(1)):
        raise HTTPException(409,"Items with history cannot be deleted")
    db.delete(b)
    db.flush()
    db.delete(obj)
    db.commit()
    return {"deleted":id}

@app.post("/api/movements")
def movement(data: Movement, user: User = Depends(current_user), db: Session = Depends(get_db)):
    require_roles(user, "Administrator", "Staff")
    item = require(db, Item, data.item_id)
    require_department(user, item.department_id)
    move(db,data.item_id,data.quantity,data.kind,user.username)
    db.commit()
    return {"status":"recorded"}

@app.get("/api/ledger")
def ledger(limit: int = Query(1000, ge=1, le=1000), offset: int = Query(0, ge=0), user: User = Depends(current_user), db: Session = Depends(get_db)):
    require_roles(user, "Administrator", "HOD", "Staff")
    query = select(Ledger).order_by(Ledger.id.desc())
    if user.role != "Administrator":
        query = query.join(Item, Item.id == Ledger.item_id).where(Item.department_id == user.department_id)
    return [serialize(x) for x in db.scalars(query.offset(offset).limit(limit))]

@app.post("/api/requests")
def submit(data: RequestInput, user: User = Depends(current_user), db: Session = Depends(get_db)):
    require_roles(user, "Teacher")
    item = require(db,Item,data.item_id)
    require_department(user, item.department_id)
    obj = Request(
        teacher=user.username,
        department_id=item.department_id,
        item_id=item.id,
        quantity=data.quantity,
        reason=data.reason,
    )
    db.add(obj)
    db.flush()
    db.add(RequestOwner(request_id=obj.id, user_id=user.id))
    db.commit()
    return serialize(obj)

@app.get("/api/requests")
def requests(user: User = Depends(current_user), db: Session = Depends(get_db)):
    query = select(Request).order_by(Request.id.desc())
    if user.role == "HOD":
        query = query.where(Request.department_id == user.department_id)
    elif user.role == "Teacher":
        query = query.join(RequestOwner, RequestOwner.request_id == Request.id).where(RequestOwner.user_id == user.id)
    elif user.role == "Staff":
        query = query.where(Request.department_id == user.department_id, Request.status.in_(["Approved", "Issued"]))
    else:
        require_roles(user, "Administrator")
    return [serialize(x) for x in db.scalars(query)]

@app.post("/api/requests/{id}/decision")
def decide(id: int, data: Decision, db: Session = Depends(get_db), user: User = Depends(current_user)):
    r = require(db,Request,id,True)
    require_department(user, r.department_id)
    if user.role == "HOD":
        require_roles(user, "HOD")
        if data.action not in ("Approve", "Reject"):
            raise HTTPException(403, "HOD accounts may only approve or reject department requests")
    elif user.role == "Staff":
        require_roles(user, "Staff")
        if data.action != "Issue":
            raise HTTPException(403, "Staff accounts may only issue approved requests")
    else:
        require_roles(user, "Administrator")
    if data.action in ("Approve","Reject") and r.status != "Pending":
        raise HTTPException(409,"Request already reviewed")
    transitions = {"Approve": ("Pending","Approved"), "Reject": ("Pending","Rejected"),
                   "Issue": ("Approved","Issued")}
    if data.action not in transitions:
        raise HTTPException(409,"Invalid transition")
    before, after = transitions[data.action]
    if r.status != before:
        raise HTTPException(409,"Invalid transition")
    changed = db.execute(update(Request).where(Request.id == id, Request.status == before)
                         .values(status=after)).rowcount
    if changed != 1:
        raise HTTPException(409,"Request already reviewed")
    if data.action == "Approve":
        change_balance(db,r.item_id,reserve=r.quantity)
    elif data.action == "Issue":
        change_balance(db,r.item_id,issue=r.quantity)
        db.add(Ledger(item_id=r.item_id,kind="OUT",quantity=r.quantity,actor=user.username,reference=f"request:{r.id}"))
    r.comment = data.comment
    db.commit()
    return serialize(r)

@app.post("/api/orders")
def create_order(data: OrderInput, user: User = Depends(current_user), db: Session = Depends(get_db)):
    require_roles(user, "Administrator")
    require(db,Supplier,data.supplier_id)
    for line in data.lines:
        require(db,Item,line.item_id)
    order = Order(supplier_id=data.supplier_id,expected=data.expected,status="Confirmed")
    db.add(order)
    db.flush()
    for line in data.lines:
        db.add(OrderLine(order_id=order.id,**line.model_dump()))
    db.commit()
    return serialize(order)

@app.get("/api/orders")
def orders(user: User = Depends(current_user), db: Session = Depends(get_db)):
    query = select(Order).order_by(Order.id.desc())
    if user.role == "HOD" or user.role == "Staff":
        query = query.where(
            select(OrderLine.id).join(Item, Item.id == OrderLine.item_id)
            .where(OrderLine.order_id == Order.id, Item.department_id == user.department_id).exists()
        )
    elif user.role == "Teacher":
        return []
    else:
        require_roles(user, "Administrator")
    result = []
    for order in db.scalars(query):
        lines_query = select(OrderLine).where(OrderLine.order_id == order.id)
        if user.role != "Administrator":
            lines_query = lines_query.join(Item, Item.id == OrderLine.item_id).where(Item.department_id == user.department_id)
        result.append({**serialize(order),"lines":[serialize(line) for line in db.scalars(lines_query)]})
    return result

@app.post("/api/receipts")
def receive(data: Receive, db: Session = Depends(get_db), user: User = Depends(current_user)):
    require_roles(user, "Administrator", "Staff")
    line = require(db,OrderLine,data.line_id,True)
    item = require(db, Item, line.item_id)
    require_department(user, item.department_id)
    order = require(db,Order,line.order_id,True)
    if order.status not in ("Confirmed","Partial") or data.quantity > line.quantity-line.received:
        raise HTTPException(409,"Receipt exceeds outstanding quantity")
    move(db,line.item_id,data.quantity,"IN",user.username,f"order:{order.id}")
    changed = db.execute(update(OrderLine).where(OrderLine.id == line.id,
        OrderLine.quantity - OrderLine.received >= data.quantity)
        .values(received=OrderLine.received + data.quantity)).rowcount
    if changed != 1:
        raise HTTPException(409,"Receipt exceeds outstanding quantity")
    db.add(Receipt(line_id=line.id,quantity=data.quantity))
    db.flush()
    remaining = db.scalar(select(func.sum(OrderLine.quantity-OrderLine.received)).where(OrderLine.order_id == order.id))
    order.status = "Completed" if remaining == 0 else "Partial"
    db.commit()
    return serialize(order)

@app.post("/api/analytics")
def analytics(school_id: int | None = None, department_id: int | None = None, item_id: int | None = None,
              user: User = Depends(current_user), db: Session = Depends(get_db)):
    require_roles(user, "Administrator", "HOD")
    if user.role != "Administrator":
        if department_id is not None and department_id != user.department_id:
            raise HTTPException(404, "Record not found")
        department_id = user.department_id
    q = select(Item)
    for col,val in [(Item.school_id,school_id),(Item.department_id,department_id),(Item.id,item_id)]:
        if val is not None:
            q = q.where(col == val)
    results = [forecast_item(db,i) for i in db.scalars(q)]
    db.commit()
    return results

@app.get("/api/summary")
def summary(user: User = Depends(current_user), db: Session = Depends(get_db)):
    q = select(Item,Balance).join(Balance)
    request_q = select(func.count()).select_from(Request).where(Request.status=="Pending")
    order_q = select(func.count()).select_from(Order).where(Order.status.in_(["Confirmed","Partial"]))
    if user.role != "Administrator":
        q = q.where(Item.department_id == user.department_id)
        request_q = request_q.where(Request.department_id == user.department_id)
        order_q = order_q.where(
            select(OrderLine.id).join(Item, Item.id == OrderLine.item_id)
            .where(OrderLine.order_id == Order.id, Item.department_id == user.department_id).exists()
        )
    rows = list(db.execute(q))
    return {"items":len(rows),"available":sum(available(b) for i,b in rows),"low":sum(available(b)<=i.reorder for i,b in rows),"value":float(sum((b.on_hand-b.used)*i.price for i,b in rows)),"pending":db.scalar(request_q),"orders":db.scalar(order_q)}

@app.get("/api/reconciliation")
def reconcile(user: User = Depends(current_user), db: Session = Depends(get_db)):
    require_roles(user, "Administrator")
    movements = {}
    for item_id,kind,qty in db.execute(select(Ledger.item_id,Ledger.kind,func.sum(Ledger.quantity)).group_by(Ledger.item_id,Ledger.kind)):
        movements[(item_id,kind)] = qty
    reserved = dict(db.execute(select(Request.item_id,func.sum(Request.quantity)).where(Request.status=="Approved").group_by(Request.item_id)).all())
    return [{"item_id":b.item_id,"consistent":b.on_hand==movements.get((b.item_id,"IN"),0) and b.used==movements.get((b.item_id,"OUT"),0) and b.reserved==reserved.get(b.item_id,0),
             "on_hand":b.on_hand,"ledger_in":movements.get((b.item_id,"IN"),0),"used":b.used,"ledger_out":movements.get((b.item_id,"OUT"),0),"reserved":b.reserved}
            for b in db.scalars(select(Balance))]

@app.get("/api/consumption")
def consumption(start: date | None = None, end: date | None = None, school_id: int | None = None,
                department_id: int | None = None, item_id: int | None = None,
                user: User = Depends(current_user), db: Session = Depends(get_db)):
    require_roles(user, "Administrator", "HOD")
    if user.role != "Administrator":
        if department_id is not None and department_id != user.department_id:
            raise HTTPException(404, "Record not found")
        department_id = user.department_id
    q = select(Ledger,Item).join(Item,Item.id==Ledger.item_id)
    for column, value in ((Item.school_id, school_id), (Item.department_id, department_id), (Item.id, item_id)):
        if value is not None:
            q = q.where(column == value)
    if start:
        q = q.where(Ledger.timestamp >= start)
    if end:
        from datetime import timedelta
        q = q.where(Ledger.timestamp < end+timedelta(days=1))
    import pandas as pd
    records = [{"month":l.timestamp.strftime("%Y-%m"),"department_id":i.department_id,"item_id":i.id,"kind":l.kind,"quantity":l.quantity} for l,i in db.execute(q)]
    if not records:
        return {"monthly":[],"departments":[],"items":[]}
    frame = pd.DataFrame(records)
    monthly = frame.groupby(["month","kind"],as_index=False).quantity.sum()
    out = frame[frame.kind=="OUT"]
    departments = out.groupby("department_id",as_index=False).quantity.sum()
    usage = out.groupby("item_id",as_index=False).quantity.sum()
    return {"monthly":monthly.to_dict("records"),"departments":departments.to_dict("records"),"items":usage.sort_values("quantity",ascending=False).to_dict("records")}

@app.post("/api/jobs/forecasts", status_code=202)
def queue_forecasts(user: User = Depends(current_user)):
    require_roles(user, "Administrator")
    from .worker import run_forecasts
    from kombu.exceptions import OperationalError
    from redis.exceptions import RedisError
    try:
        job = run_forecasts.apply_async()
        return {"job_id":job.id,"status":"PENDING"}
    except (OperationalError, RedisError, OSError):
        raise HTTPException(503,"Forecast queue is unavailable")

@app.get("/api/jobs/{job_id}")
def job_status(job_id: str, user: User = Depends(current_user)):
    require_roles(user, "Administrator")
    from .worker import celery
    from redis.exceptions import RedisError
    try:
        job = celery.AsyncResult(job_id)
        state = job.state
        response = {"job_id":job_id,"status":state}
        if state == "SUCCESS":
            response["result"] = job.result
        elif state == "FAILURE":
            response["error"] = "Forecast job failed. See worker logs for details."
        return response
    except (RedisError, OSError):
        raise HTTPException(503,"Forecast status is unavailable")

