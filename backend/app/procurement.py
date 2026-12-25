"""Purchase-order operations. The caller commits or rolls back the transaction."""
from datetime import date
from sqlalchemy import select
from .models import School, Supplier, Item, ItemSupplier, Order, OrderLine, Receipt
from .inventory import record_movement

class ProcurementError(ValueError):
    pass

def get_order(db, order_id, lock=False):
    query = select(Order).where(Order.id == order_id)
    if lock:
        query = query.with_for_update().execution_options(populate_existing=True)
    order = db.scalar(query)
    if order is None:
        raise ProcurementError("Purchase order not found")
    return order

def validate_supplier_items(db, school_id, supplier_id, item_ids):
    if db.get(School, school_id) is None:
        raise ProcurementError("School not found")
    supplier = db.get(Supplier, supplier_id)
    if supplier is None or supplier.school_id != school_id:
        raise ProcurementError("Supplier must belong to the order's school")
    items = list(db.scalars(select(Item).where(Item.id.in_(item_ids))))
    if len(items) != len(item_ids) or any(i.school_id != school_id for i in items):
        raise ProcurementError("All items must belong to the order's school")
    linked = set(db.scalars(select(ItemSupplier.item_id).where(
        ItemSupplier.supplier_id == supplier_id, ItemSupplier.item_id.in_(item_ids))))
    if linked != set(item_ids):
        raise ProcurementError("Each item must be linked to the selected supplier")

def create_order(db, *, school_id, supplier_id, expected, lines, user_id):
    quantities = {}
    for line in lines:
        if line.quantity <= 0 or line.item_id in quantities:
            raise ProcurementError("Use positive quantities and unique item IDs")
        quantities[line.item_id] = line.quantity
    if not quantities:
        raise ProcurementError("At least one order line is required")
    validate_supplier_items(db, school_id, supplier_id, list(quantities))
    order = Order(school_id=school_id, supplier_id=supplier_id, created_by=user_id,
                  order_date=date.today(), expected=expected, status="Pending")
    order.lines = [OrderLine(item_id=id, quantity=qty, received=0)
                   for id, qty in sorted(quantities.items())]
    db.add(order)
    db.flush()
    return order

def approve_order(db, order_id, school_id=None):
    order = get_order(db, order_id, lock=True)
    if school_id is not None and order.school_id != school_id:
        raise ProcurementError("Purchase order not found")
    if order.status != "Pending":
        raise ProcurementError("Only pending orders can be approved")
    ids = [line.item_id for line in order.lines]
    if not ids or len(set(ids)) != len(ids):
        raise ProcurementError("Order lines are missing or duplicated")
    validate_supplier_items(db, order.school_id, order.supplier_id, ids)
    order.status = "Confirmed"
    db.flush()
    return order

def receive_order(db, *, line_id, quantity, user_id, school_id=None, notes=None):
    if quantity <= 0:
        raise ProcurementError("Receipt quantity must be positive")
    line = db.get(OrderLine, line_id)
    if line is None:
        raise ProcurementError("Order line not found")
    # Lock the header first so receipts for different lines serialize consistently.
    order = get_order(db, line.order_id, lock=True)
    if school_id is not None and order.school_id != school_id:
        raise ProcurementError("Purchase order not found")
    line = db.scalar(select(OrderLine).where(OrderLine.id == line_id).with_for_update()
                     .execution_options(populate_existing=True))
    if order.status not in ("Confirmed", "Partial"):
        raise ProcurementError("Order is not open for receipts")
    if quantity > line.quantity - line.received:
        raise ProcurementError("Receipt exceeds outstanding quantity")
    validate_supplier_items(db, order.school_id, order.supplier_id, [line.item_id])
    receipt = Receipt(line_id=line.id, quantity=quantity, received_by=user_id, notes=notes)
    db.add(receipt)
    db.flush()
    record_movement(db, item_id=line.item_id, quantity=quantity, kind="IN",
                    user_id=user_id, reference_type="receipt", reference_id=receipt.id, notes=notes)
    line.received += quantity
    db.flush()
    order.status = "Completed" if all(l.received == l.quantity for l in order.lines) else "Partial"
    db.flush()
    return order, receipt
