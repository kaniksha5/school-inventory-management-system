"""Resource request operations. The caller owns the transaction."""
from sqlalchemy import select
from .models import Department, Item, Ledger, Request, RequestItem, now

class RequestError(ValueError):
    pass

def locked_items(db, ids, school_id):
    rows = list(db.scalars(select(Item).where(Item.id.in_(ids)).order_by(Item.id)
                           .with_for_update().execution_options(populate_existing=True)))
    if len(rows) != len(ids) or any(item.school_id != school_id for item in rows):
        raise RequestError("Every requested item must belong to the request's school")
    return {item.id: item for item in rows}

def create_request(db, *, department_id, user_id, reason, lines):
    department = db.get(Department, department_id) if department_id is not None else None
    if department is None:
        raise RequestError("A valid department is required")
    quantities = {}
    for line in lines:
        if line.quantity <= 0 or line.item_id in quantities:
            raise RequestError("Use positive quantities and unique item IDs")
        quantities[line.item_id] = line.quantity
    if not quantities:
        raise RequestError("At least one item is required")
    locked_items(db, sorted(quantities), department.school_id)
    request = Request(school_id=department.school_id, department_id=department.id,
                      requested_by=user_id, reason=reason, status="Pending")
    request.lines = [RequestItem(item_id=id, requested_quantity=qty, issued_quantity=0)
                     for id, qty in sorted(quantities.items())]
    db.add(request)
    db.flush()
    return request

def decide_request(db, request_id, action, user_id):
    request = db.scalar(select(Request).where(Request.id == request_id).with_for_update()
                        .execution_options(populate_existing=True))
    if request is None:
        raise RequestError("Request not found")
    expected = {"Approve": "Pending", "Reject": "Pending", "Issue": "Approved"}
    if action not in expected or request.status != expected[action]:
        raise RequestError("Invalid request status transition")
    department = db.get(Department, request.department_id)
    if department is None or department.school_id != request.school_id:
        raise RequestError("Request department must belong to its school")
    lines = list(request.lines)
    ids = [line.item_id for line in lines]
    if not ids or len(set(ids)) != len(ids) or any(line.requested_quantity <= 0 for line in lines):
        raise RequestError("Request lines are missing or invalid")
    items = locked_items(db, sorted(ids), request.school_id)
    if action == "Approve":
        if any(items[l.item_id].on_hand - items[l.item_id].reserved < l.requested_quantity for l in lines):
            raise RequestError("Insufficient available stock for one or more items")
        for line in lines:
            items[line.item_id].reserved += line.requested_quantity
        request.approved_by = user_id
        request.approved_at = now()
        request.status = "Approved"
    elif action == "Reject":
        request.status = "Rejected"
    else:
        for line in lines:
            remaining = line.requested_quantity - line.issued_quantity
            item = items[line.item_id]
            if remaining <= 0 or item.reserved < remaining or item.on_hand < remaining:
                raise RequestError("Insufficient reserved stock or invalid issued quantity")
        for line in lines:
            remaining = line.requested_quantity - line.issued_quantity
            item = items[line.item_id]
            item.on_hand -= remaining
            item.reserved -= remaining
            line.issued_quantity += remaining
            db.add(Ledger(school_id=request.school_id, item_id=item.id,
                          department_id=request.department_id, user_id=user_id,
                          kind="OUT", quantity=remaining, reference_type="request",
                          reference_id=request.id))
        request.status = "Issued"
    db.flush()
    return request
