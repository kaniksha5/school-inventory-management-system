"""School-owned stock movements. Call within the caller's database transaction."""
from sqlalchemy import select, func, event
from .models import (
    Department,
    Item,
    Ledger,
    Order,
    OrderLine,
    Receipt,
    Request,
    RequestItem,
)

class InventoryError(ValueError):
    pass

class InventoryNotFound(InventoryError):
    pass

def available(item: Item) -> int:
    return item.on_hand - item.reserved

def record_movement(db, *, item_id: int, quantity: int, kind: str,
                    user_id: int, department_id: int | None = None,
                    reference_type: str | None = None,
                    reference_id: int | None = None,
                    notes: str | None = None):
    if quantity <= 0 or kind not in ("IN", "OUT"):
        raise InventoryError("Quantity must be positive and type must be IN or OUT")
    item = db.scalar(select(Item).where(Item.id == item_id).with_for_update()
                     .execution_options(populate_existing=True))
    if item is None:
        raise InventoryNotFound("Item not found")
    if department_id is not None:
        department = db.get(Department, department_id)
        if department is None or department.school_id != item.school_id:
            raise InventoryError("Department must belong to the item's school")
    if kind == "OUT" and quantity > available(item):
        raise InventoryError("Insufficient available stock")
    item.on_hand += quantity if kind == "IN" else -quantity
    entry = Ledger(school_id=item.school_id, item_id=item.id, department_id=department_id,
                   user_id=user_id, kind=kind, quantity=quantity,
                   reference_type=reference_type, reference_id=reference_id, notes=notes)
    db.add(entry)
    db.flush()
    return entry

def reconciliation(db):
    """Compare current balances with ledger net movement; never adjust balances."""
    items = list(db.scalars(select(Item).order_by(Item.school_id, Item.id)))
    item_ids = {item.id for item in items}
    ledger_entries = list(db.scalars(select(Ledger).order_by(Ledger.id)))
    by_item = {}
    by_reference = {}
    for entry in ledger_entries:
        by_item.setdefault(entry.item_id, []).append(entry)
        if entry.reference_type and entry.reference_id is not None:
            by_reference.setdefault((entry.reference_type, entry.reference_id), []).append(entry)

    expected_reserved = {
        item_id: int(quantity or 0)
        for item_id, quantity in db.execute(
            select(RequestItem.item_id, func.sum(
                RequestItem.requested_quantity - RequestItem.issued_quantity
            ))
            .join(Request, Request.id == RequestItem.request_id)
            .where(Request.status == "Approved")
            .group_by(RequestItem.item_id)
        )
    }
    receipts = {
        receipt_id: (item_id, school_id, int(quantity))
        for receipt_id, item_id, school_id, quantity in db.execute(
            select(Receipt.id, OrderLine.item_id, Order.school_id, Receipt.quantity)
            .join(OrderLine, OrderLine.id == Receipt.line_id)
            .join(Order, Order.id == OrderLine.order_id)
        )
    }
    issued = {
        (request_id, item_id): (school_id, int(quantity))
        for request_id, item_id, school_id, quantity in db.execute(
            select(RequestItem.request_id, RequestItem.item_id, Request.school_id,
                   func.sum(RequestItem.issued_quantity))
            .join(Request, Request.id == RequestItem.request_id)
            .where(RequestItem.issued_quantity > 0)
            .group_by(RequestItem.request_id, RequestItem.item_id, Request.school_id)
        )
    }
    request_ids = set(db.scalars(select(Request.id)))
    result = []
    for item in items:
        entries = by_item.get(item.id, [])
        incoming = sum(entry.quantity for entry in entries if entry.kind == "IN")
        outgoing = sum(entry.quantity for entry in entries if entry.kind == "OUT")
        net = incoming - outgoing
        difference = item.on_hand - net
        unknown_totals = {}
        anomalies = []
        for entry in entries:
            if entry.kind not in ("IN", "OUT"):
                unknown_totals[entry.kind] = unknown_totals.get(entry.kind, 0) + entry.quantity
            if entry.school_id != item.school_id:
                anomalies.append({
                    "type": "school_mismatch",
                    "detail": f"Ledger transaction {entry.id} belongs to a different school.",
                    "transaction_id": entry.id,
                })
            if entry.quantity <= 0:
                anomalies.append({
                    "type": "invalid_quantity",
                    "detail": f"Ledger transaction {entry.id} has a non-positive quantity.",
                    "transaction_id": entry.id,
                })

        for entry in entries:
            if entry.reference_type == "receipt":
                matches = by_reference.get(("receipt", entry.reference_id), [])
                if len(matches) > 1 and not any(
                    anomaly["type"] == "duplicate_receipt_ledger"
                    and anomaly.get("reference_id") == entry.reference_id
                    for anomaly in anomalies
                ):
                    anomalies.append({
                        "type": "duplicate_receipt_ledger",
                        "detail": f"Receipt {entry.reference_id} has multiple ledger entries.",
                        "reference_id": entry.reference_id,
                    })

        for receipt_id, (receipt_item_id, school_id, quantity) in receipts.items():
            if receipt_item_id != item.id:
                continue
            matches = by_reference.get(("receipt", receipt_id), [])
            if not matches:
                anomalies.append({
                    "type": "missing_receipt_ledger",
                    "detail": f"Receipt {receipt_id} has no stock-in ledger entry.",
                    "reference_id": receipt_id,
                })
            elif len(matches) == 1:
                entry = matches[0]
                if (
                    entry.item_id != receipt_item_id
                    or entry.school_id != school_id
                    or entry.kind != "IN"
                    or entry.quantity != quantity
                ):
                    anomalies.append({
                        "type": "inconsistent_receipt_ledger",
                        "detail": f"Ledger entry for receipt {receipt_id} does not match its item, school, type or quantity.",
                        "reference_id": receipt_id,
                        "transaction_id": entry.id,
                    })

        for (request_id, request_item_id), (school_id, quantity) in issued.items():
            if request_item_id != item.id:
                continue
            matches = [
                entry for entry in by_reference.get(("request", request_id), [])
                if entry.item_id == item.id
            ]
            recorded = sum(entry.quantity for entry in matches if entry.kind == "OUT")
            if not matches or recorded != quantity or any(
                entry.kind != "OUT" or entry.school_id != school_id for entry in matches
            ):
                anomalies.append({
                    "type": "inconsistent_request_ledger",
                    "detail": f"Issued quantity for request {request_id} is {quantity}; matching stock-out ledger quantity is {recorded}.",
                    "reference_id": request_id,
                })

        for entry in entries:
            if entry.reference_type == "receipt" and entry.reference_id not in receipts:
                anomalies.append({
                    "type": "orphaned_receipt_reference",
                    "detail": f"Ledger transaction {entry.id} references a missing receipt.",
                    "transaction_id": entry.id,
                })
            if entry.reference_type == "request" and (
                entry.reference_id not in request_ids
                or (entry.reference_id, item.id) not in issued
            ):
                anomalies.append({
                    "type": "orphaned_request_reference",
                    "detail": f"Ledger transaction {entry.id} has no matching issued request item.",
                    "transaction_id": entry.id,
                })

        reserved_difference = item.reserved - expected_reserved.get(item.id, 0)
        if difference > 0 and not unknown_totals:
            anomalies.append({
                "type": "possible_opening_balance",
                "detail": "Recorded stock exceeds the net ledger movement; opening stock history may be missing.",
            })
        if difference < 0:
            anomalies.append({
                "type": "ledger_exceeds_balance",
                "detail": "Net ledger movement exceeds the recorded on-hand balance.",
            })
        if item.reserved < 0 or item.reserved > item.on_hand:
            anomalies.append({
                "type": "invalid_reserved_balance",
                "detail": "Reserved stock is negative or exceeds on-hand stock.",
            })
        unknown = [
            {"kind": kind, "quantity": amount}
            for kind, amount in sorted(unknown_totals.items())
        ]
        for movement in unknown:
            anomalies.append({
                "type": "unknown_movement",
                "detail": f"Ledger contains unsupported movement type {movement['kind']}.",
            })
        result.append({
            "item_id": item.id,
            "school_id": item.school_id,
            "on_hand": item.on_hand,
            "reserved": item.reserved,
            "available": available(item),
            "ledger_in": incoming,
            "ledger_out": outgoing,
            "ledger_net": net,
            "expected_balance": net,
            "recorded_balance": item.on_hand,
            "difference": difference,
            "expected_reserved": expected_reserved.get(item.id, 0),
            "reserved_difference": reserved_difference,
            "unknown_movements": unknown,
            "anomalies": anomalies,
            "error_details": [anomaly["detail"] for anomaly in anomalies],
            "potential_missing_opening_balance_history": difference > 0 and not unknown,
            "unexplained_positive_balance": difference > 0,
            "consistent": difference == 0 and reserved_difference == 0 and not anomalies,
            "status": "consistent" if difference == 0 and reserved_difference == 0 and not anomalies else "review",
        })
    for entry in ledger_entries:
        if entry.item_id not in item_ids:
            result.append({
                "item_id": entry.item_id,
                "school_id": entry.school_id,
                "on_hand": None,
                "reserved": None,
                "available": None,
                "ledger_in": entry.quantity if entry.kind == "IN" else 0,
                "ledger_out": entry.quantity if entry.kind == "OUT" else 0,
                "ledger_net": None,
                "expected_balance": None,
                "recorded_balance": None,
                "difference": None,
                "expected_reserved": None,
                "reserved_difference": None,
                "unknown_movements": [],
                "anomalies": [{
                    "type": "orphaned_item_ledger",
                    "detail": f"Ledger transaction {entry.id} references a missing item.",
                    "transaction_id": entry.id,
                }],
                "error_details": [f"Ledger transaction {entry.id} references a missing item."],
                "potential_missing_opening_balance_history": False,
                "unexplained_positive_balance": False,
                "consistent": False,
                "status": "review",
            })
    return result

# Protect ORM writes to existing ledger rows. Direct SQL requires database-level
# controls, which are outside this module and are not installed here.
@event.listens_for(Ledger, "before_update")
@event.listens_for(Ledger, "before_delete")
def prevent_ledger_mutation(mapper, connection, target):
    raise InventoryError("Stock ledger entries are append-only")
