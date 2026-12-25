from fastapi import HTTPException
from ..inventory import InventoryError, InventoryNotFound, available, record_movement
from ..models import Item
from .records import require

def change_balance(db, item_id, *, reserve=0, issue=0, incoming=0, outgoing=0):
    quantities = (reserve, issue, incoming, outgoing)
    if any(quantity < 0 for quantity in quantities):
        raise HTTPException(400, "Stock adjustments cannot be negative")
    item = require(db, Item, item_id, lock=True)
    if reserve + outgoing > available(item) or issue > item.reserved:
        raise HTTPException(409, "Insufficient available or reserved stock")
    item.on_hand += incoming - issue - outgoing
    item.reserved += reserve - issue
    if item.on_hand < item.reserved or item.reserved < 0:
        raise HTTPException(409, "Stock adjustment would make available stock negative")
    return item

def move(db, item_id, qty, kind, user_id, reference="", department_id=None, notes=None):
    if qty <= 0 or kind not in ("IN", "OUT"):
        raise HTTPException(400, "Invalid stock movement")
    reference_type, reference_id = None, None
    if reference:
        prefix, separator, value = reference.partition(":")
        if not separator or not value.isdigit():
            raise HTTPException(400, "Invalid stock reference")
        reference_type, reference_id = prefix, int(value)
    try:
        return record_movement(db, item_id=item_id, quantity=qty, kind=kind,
                               user_id=user_id, department_id=department_id, reference_type=reference_type,
                               reference_id=reference_id, notes=notes)
    except InventoryNotFound as exc:
        raise HTTPException(404, str(exc)) from exc
    except InventoryError as exc:
        raise HTTPException(409, str(exc)) from exc
