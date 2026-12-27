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

def request_quantities(db, lines, school_id):
    quantities = {}
    for line in lines:
        if line.quantity <= 0 or line.item_id in quantities:
            raise RequestError("Use positive quantities and unique item IDs")
        quantities[line.item_id] = line.quantity
    if not quantities:
        raise RequestError("At least one item is required")
    locked_items(db, sorted(quantities), school_id)
    return quantities


def create_request(db, *, department_id, user_id, reason, lines):
    department = db.get(Department, department_id) if department_id is not None else None
    if department is None:
        raise RequestError("A valid department is required")
    quantities = request_quantities(db, lines, department.school_id)
    request = Request(school_id=department.school_id, department_id=department.id,
                      requested_by=user_id, reason=reason, status="Pending")
    request.lines = [RequestItem(item_id=id, requested_quantity=qty, issued_quantity=0)
                     for id, qty in sorted(quantities.items())]
    db.add(request)
    db.flush()
    return request


def ensure_editable_request(db, request):
    """The caller must lock and authorize the request before calling."""
    if (request.status != "Pending" or request.approved_by is not None
            or request.approved_at is not None
            or any(line.issued_quantity for line in request.lines)):
        raise RequestError("Only unapproved pending requests can be changed")
    movement = db.scalar(select(Ledger.id).where(
        Ledger.reference_type == "request", Ledger.reference_id == request.id
    ).limit(1))
    if movement is not None:
        raise RequestError("Requests with stock movements cannot be changed")


def change_pending_quantity(db, request, item_id, quantity):
    ensure_editable_request(db, request)
    if quantity <= 0:
        raise RequestError("Quantity must be positive")
    line = next((line for line in request.lines if line.item_id == item_id), None)
    if line is None:
        raise RequestError("Item not found in request")
    locked_items(db, [item_id], request.school_id)
    line.requested_quantity = quantity
    db.flush()


def change_pending_request(db, request, *, reason=None, lines=None, delete=False):
    ensure_editable_request(db, request)
    quantities = None if delete else request_quantities(db, lines, request.school_id)
    for line in list(request.lines):
        db.delete(line)
    db.flush()
    db.expire(request, ["lines"])
    if delete:
        db.delete(request)
    else:
        request.reason = reason
        for item_id, quantity in sorted(quantities.items()):
            db.add(RequestItem(request_id=request.id, item_id=item_id,
                               requested_quantity=quantity, issued_quantity=0))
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
