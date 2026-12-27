from datetime import datetime, timezone, date
from decimal import Decimal
from sqlalchemy import (
    String,
    Integer,
    BigInteger,
    Numeric,
    ForeignKey,
    DateTime,
    Date,
    Boolean,
    Text,
    CheckConstraint,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.types import TypeDecorator
from .db import Base

def now():
    return datetime.now(timezone.utc)


class UserRole(TypeDecorator[str]):
    impl = String(20)
    cache_ok = True

    _to_database = {
        "Administrator": "ADMIN",
        "HOD": "HOD",
        "Teacher": "TEACHER",
    }
    _from_database = {value: key for key, value in _to_database.items()}

    def process_bind_param(self, value, dialect):
        if value is None:
            return None
        if value in self._to_database:
            return self._to_database[value]
        if value in self._from_database:
            return value
        raise ValueError("Unsupported user role")

    def process_result_value(self, value, dialect):
        if value is None:
            return None
        return self._from_database.get(value, value)


class RequestStatus(TypeDecorator[str]):
    """Keep API status labels compatible with PostgreSQL's uppercase values."""
    impl = String(20)
    cache_ok = True

    def process_bind_param(self, value, dialect):
        if value is None:
            return None
        return value.upper()

    def process_result_value(self, value, dialect):
        return value.title() if value is not None else None


class School(Base):
    __tablename__ = "schools"
    id: Mapped[int] = mapped_column("school_id", Integer, primary_key=True)
    name: Mapped[str] = mapped_column("school_name", String(150))

    departments: Mapped[list["Department"]] = relationship(back_populates="school")
    categories: Mapped[list["Category"]] = relationship(back_populates="school")
    suppliers: Mapped[list["Supplier"]] = relationship(back_populates="school")
    items: Mapped[list["Item"]] = relationship(back_populates="school")
    ledger_entries: Mapped[list["Ledger"]] = relationship(back_populates="school")
    monthly_consumption: Mapped[list["MonthlyConsumption"]] = relationship(back_populates="school")
    requests: Mapped[list["Request"]] = relationship(back_populates="school")
    purchase_orders: Mapped[list["Order"]] = relationship(back_populates="school")

class Department(Base):
    __tablename__ = "departments"
    id: Mapped[int] = mapped_column("department_id", Integer, primary_key=True)
    school_id: Mapped[int] = mapped_column(ForeignKey("schools.school_id"))
    name: Mapped[str] = mapped_column("department_name", String(100))

    school: Mapped["School"] = relationship(back_populates="departments")
    ledger_entries: Mapped[list["Ledger"]] = relationship(back_populates="department")
    monthly_consumption: Mapped[list["MonthlyConsumption"]] = relationship(back_populates="department")
    requests: Mapped[list["Request"]] = relationship(back_populates="department")

class User(Base):
    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint("role IN ('ADMIN','HOD','TEACHER')", name="users_role_check"),
    )
    id: Mapped[int] = mapped_column("user_id", Integer, primary_key=True)
    school_id: Mapped[int] = mapped_column(ForeignKey("schools.school_id"))
    username: Mapped[str] = mapped_column("full_name", String(150))
    email: Mapped[str] = mapped_column(String(150), unique=True)
    password_hash: Mapped[str] = mapped_column(Text)
    role: Mapped[str] = mapped_column(UserRole())
    department_id: Mapped[int | None] = mapped_column(ForeignKey("departments.department_id"), nullable=True, index=True)
    created_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=False),
        nullable=True,
        server_default=text("CURRENT_TIMESTAMP"),
    )

class Category(Base):
    __tablename__ = "categories"
    id: Mapped[int] = mapped_column("category_id", Integer, primary_key=True)
    school_id: Mapped[int] = mapped_column(ForeignKey("schools.school_id"))
    name: Mapped[str] = mapped_column("category_name", String(100))

    school: Mapped["School"] = relationship(back_populates="categories")
    items: Mapped[list["Item"]] = relationship(back_populates="category")

class Supplier(Base):
    __tablename__ = "suppliers"
    id: Mapped[int] = mapped_column("supplier_id", Integer, primary_key=True)
    school_id: Mapped[int] = mapped_column(ForeignKey("schools.school_id"))
    name: Mapped[str] = mapped_column("supplier_name", String(150))

    school: Mapped["School"] = relationship(back_populates="suppliers")
    item_suppliers: Mapped[list["ItemSupplier"]] = relationship(back_populates="supplier")
    purchase_orders: Mapped[list["Order"]] = relationship(back_populates="supplier")

class Item(Base):
    __tablename__ = "items"
    id: Mapped[int] = mapped_column("item_id", Integer, primary_key=True)
    name: Mapped[str] = mapped_column("item_name", String(150))
    school_id: Mapped[int] = mapped_column(ForeignKey("schools.school_id"))
    category_id: Mapped[int] = mapped_column(ForeignKey("categories.category_id"))
    unit: Mapped[str] = mapped_column(String(30))
    on_hand: Mapped[int] = mapped_column(Integer, default=0)
    reserved: Mapped[int] = mapped_column(Integer, default=0)
    lead_days: Mapped[int] = mapped_column("lead_time_days", Integer, default=14)
    safety: Mapped[int] = mapped_column("safety_stock", Integer, default=5)
    reorder: Mapped[int] = mapped_column("reorder_level", Integer, default=10)
    minimum: Mapped[int] = mapped_column("minimum_order_quantity", Integer, default=1)

    school: Mapped["School"] = relationship(back_populates="items")
    category: Mapped["Category"] = relationship(back_populates="items")
    item_suppliers: Mapped[list["ItemSupplier"]] = relationship(back_populates="item")
    ledger_entries: Mapped[list["Ledger"]] = relationship(back_populates="item")
    monthly_consumption: Mapped[list["MonthlyConsumption"]] = relationship(back_populates="item")
    request_items: Mapped[list["RequestItem"]] = relationship(back_populates="item")
    order_lines: Mapped[list["OrderLine"]] = relationship(back_populates="item")

class ItemSupplier(Base):
    __tablename__ = "item_suppliers"
    id: Mapped[int] = mapped_column("item_supplier_id", Integer, primary_key=True)
    item_id: Mapped[int] = mapped_column(ForeignKey("items.item_id"))
    supplier_id: Mapped[int] = mapped_column(ForeignKey("suppliers.supplier_id"))
    unit_price: Mapped[Decimal] = mapped_column(Numeric(10, 2))

    item: Mapped["Item"] = relationship(back_populates="item_suppliers")
    supplier: Mapped["Supplier"] = relationship(back_populates="item_suppliers")

class Ledger(Base):
    __tablename__ = "stock_ledger"
    id: Mapped[int] = mapped_column("transaction_id", BigInteger, primary_key=True)
    school_id: Mapped[int] = mapped_column(ForeignKey("schools.school_id"))
    item_id: Mapped[int] = mapped_column(ForeignKey("items.item_id"))
    department_id: Mapped[int | None] = mapped_column(
        ForeignKey("departments.department_id"), nullable=True
    )
    user_id: Mapped[int] = mapped_column(Integer)
    kind: Mapped[str] = mapped_column("transaction_type", String(20))
    quantity: Mapped[int] = mapped_column(Integer)
    reference_type: Mapped[str | None] = mapped_column(String(30), nullable=True)
    reference_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    timestamp: Mapped[datetime] = mapped_column("created_at", DateTime, default=now)

    school: Mapped["School"] = relationship(back_populates="ledger_entries")
    item: Mapped["Item"] = relationship(back_populates="ledger_entries")
    department: Mapped["Department | None"] = relationship(back_populates="ledger_entries")

class MonthlyConsumption(Base):
    __tablename__ = "monthly_consumption"
    id: Mapped[int] = mapped_column("consumption_id", Integer, primary_key=True)
    school_id: Mapped[int] = mapped_column(ForeignKey("schools.school_id"))
    item_id: Mapped[int] = mapped_column(ForeignKey("items.item_id"))
    department_id: Mapped[int] = mapped_column(ForeignKey("departments.department_id"))
    consumption_month: Mapped[date] = mapped_column(Date)
    quantity_used: Mapped[int] = mapped_column(Integer)

    school: Mapped["School"] = relationship(back_populates="monthly_consumption")
    item: Mapped["Item"] = relationship(back_populates="monthly_consumption")
    department: Mapped["Department"] = relationship(back_populates="monthly_consumption")

class Request(Base):
    __tablename__ = "resource_requests"
    id: Mapped[int] = mapped_column("request_id", Integer, primary_key=True)
    school_id: Mapped[int] = mapped_column(ForeignKey("schools.school_id"))
    department_id: Mapped[int] = mapped_column(ForeignKey("departments.department_id"))
    requested_by: Mapped[int] = mapped_column(Integer)
    approved_by: Mapped[int | None] = mapped_column(Integer, nullable=True)
    status: Mapped[str] = mapped_column(RequestStatus(), default="Pending")
    reason: Mapped[str] = mapped_column(Text)
    created: Mapped[datetime] = mapped_column("requested_at", DateTime, default=now)
    approved_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    school: Mapped["School"] = relationship(back_populates="requests")
    department: Mapped["Department"] = relationship(back_populates="requests")
    lines: Mapped[list["RequestItem"]] = relationship(back_populates="request")

class RequestItem(Base):
    __tablename__ = "request_items"
    id: Mapped[int] = mapped_column("request_item_id", Integer, primary_key=True)
    request_id: Mapped[int] = mapped_column(ForeignKey("resource_requests.request_id"))
    item_id: Mapped[int] = mapped_column(ForeignKey("items.item_id"))
    requested_quantity: Mapped[int] = mapped_column(Integer)
    issued_quantity: Mapped[int] = mapped_column(Integer, default=0)

    request: Mapped["Request"] = relationship(back_populates="lines")
    item: Mapped["Item"] = relationship(back_populates="request_items")

class Order(Base):
    __tablename__ = "purchase_orders"
    id: Mapped[int] = mapped_column("po_id", Integer, primary_key=True)
    school_id: Mapped[int] = mapped_column(ForeignKey("schools.school_id"))
    supplier_id: Mapped[int] = mapped_column(ForeignKey("suppliers.supplier_id"))
    created_by: Mapped[int] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(20), default="Confirmed")
    order_date: Mapped[date] = mapped_column(Date)
    expected: Mapped[date] = mapped_column("expected_delivery_date", Date)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)

    school: Mapped["School"] = relationship(back_populates="purchase_orders")
    supplier: Mapped["Supplier"] = relationship(back_populates="purchase_orders")
    lines: Mapped[list["OrderLine"]] = relationship(back_populates="order")

class OrderLine(Base):
    __tablename__ = "po_items"
    id: Mapped[int] = mapped_column("po_item_id", Integer, primary_key=True)
    order_id: Mapped[int] = mapped_column("po_id", ForeignKey("purchase_orders.po_id"))
    item_id: Mapped[int] = mapped_column(ForeignKey("items.item_id"))
    quantity: Mapped[int] = mapped_column("ordered_quantity", Integer)
    received: Mapped[int] = mapped_column("received_quantity", Integer, default=0)

    order: Mapped["Order"] = relationship(back_populates="lines")
    item: Mapped["Item"] = relationship(back_populates="order_lines")
    receipts: Mapped[list["Receipt"]] = relationship(back_populates="order_line")

class Receipt(Base):
    __tablename__ = "receipts"
    id: Mapped[int] = mapped_column("receipt_id", Integer, primary_key=True)
    line_id: Mapped[int] = mapped_column("po_item_id", ForeignKey("po_items.po_item_id"))
    quantity: Mapped[int] = mapped_column("received_quantity", Integer)
    received_by: Mapped[int] = mapped_column(Integer)
    created: Mapped[datetime] = mapped_column("received_at", DateTime, default=now)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    order_line: Mapped["OrderLine"] = relationship(back_populates="receipts")

