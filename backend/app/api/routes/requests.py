from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session
from ...db import get_db
from ...models import Request, User
from ...resource_requests import RequestError, create_request, decide_request
from ...security import current_user, require_department, require_roles
from ...schemas.requests import Decision, RequestInput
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
