from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session
from ...db import get_db
from ...models import Request, User
from ...resource_requests import (
    RequestError, change_pending_quantity, change_pending_request, create_request, decide_request,
)
from ...security import current_user, require_department, require_roles
from ...schemas.requests import Decision, RequestInput, RequestQuantityInput
from ...services.records import require, serialize

router = APIRouter()

def request_payload(request):
    return {**serialize(request), "items": [serialize(line) for line in request.lines]}

@router.post("/api/requests")
def submit(data: RequestInput, user: User = Depends(current_user), db: Session = Depends(get_db)):
    require_roles(user, "Teacher")
    require_department(user, user.department_id)
    try:
        obj = create_request(db, department_id=user.department_id, user_id=user.id,
                             reason=data.reason, lines=data.items)
    except RequestError as exc:
        raise HTTPException(409, str(exc)) from exc
    db.commit()
    return request_payload(obj)


def owned_request(db, id, user):
    require_roles(user, "Teacher")
    require_department(user, user.department_id)
    if user.department_id is None:
        raise HTTPException(403, "A department assignment is required")
    obj = db.scalar(select(Request).where(
        Request.id == id, Request.requested_by == user.id,
        Request.school_id == user.school_id, Request.department_id == user.department_id,
    ).with_for_update().execution_options(populate_existing=True))
    if obj is None:
        raise HTTPException(404, "Request not found")
    return obj


@router.put("/api/requests/{id}")
def edit_request(id: int, data: RequestInput, user: User = Depends(current_user),
                 db: Session = Depends(get_db)):
    obj = owned_request(db, id, user)
    if not data.reason.strip():
        raise HTTPException(422, "Enter a reason for the request")
    try:
        change_pending_request(db, obj, reason=data.reason.strip(), lines=data.items)
    except RequestError as exc:
        raise HTTPException(409, str(exc)) from exc
    db.commit()
    return request_payload(obj)


@router.delete("/api/requests/{id}")
def delete_request(id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    obj = owned_request(db, id, user)
    try:
        change_pending_request(db, obj, delete=True)
    except RequestError as exc:
        raise HTTPException(409, str(exc)) from exc
    db.commit()
    return {"deleted": True}


@router.patch("/api/requests/{id}/items/{item_id}")
def edit_request_quantity(id: int, item_id: int, data: RequestQuantityInput,
                          user: User = Depends(current_user), db: Session = Depends(get_db)):
    obj = owned_request(db, id, user)
    try:
        change_pending_quantity(db, obj, item_id, data.quantity)
    except RequestError as exc:
        raise HTTPException(409, str(exc)) from exc
    db.commit()
    return request_payload(obj)


@router.get("/api/requests")
def requests(user: User = Depends(current_user), db: Session = Depends(get_db)):
    query = select(Request).order_by(Request.id.desc())
    if user.role == "HOD":
        query = query.where(Request.department_id == user.department_id)
    elif user.role == "Teacher":
        query = query.where(Request.requested_by == user.id)
    else:
        require_roles(user, "Administrator")
    return [request_payload(x) for x in db.scalars(query)]

@router.post("/api/requests/{id}/decision")
def decide(id: int, data: Decision, db: Session = Depends(get_db), user: User = Depends(current_user)):
    r = require(db,Request,id,True)
    require_department(user, r.department_id)
    if user.role == "HOD":
        require_roles(user, "HOD")
        if data.action not in ("Approve", "Reject"):
            raise HTTPException(403, "HOD accounts may only approve or reject department requests")
    else:
        require_roles(user, "Administrator")
    if data.comment:
        raise HTTPException(422, "The existing request schema has no decision-comment field")
    try:
        obj = decide_request(db, id, data.action, user.id)
    except RequestError as exc:
        raise HTTPException(409, str(exc)) from exc
    db.commit()
    return request_payload(obj)
