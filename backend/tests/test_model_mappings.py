import subprocess
import sys
from pathlib import Path


def test_existing_inventory_model_mappings_without_database_configuration():
    check = r"""
import sys
import types

from sqlalchemy import BigInteger, Date, Integer, Numeric, String, inspect
from sqlalchemy.orm import DeclarativeBase, configure_mappers

db_module = types.ModuleType("app.db")

class Base(DeclarativeBase):
    pass

db_module.Base = Base
sys.modules["app.db"] = db_module

from app.models import (
    Category,
    Department,
    Item,
    ItemSupplier,
    Ledger,
    MonthlyConsumption,
    Order,
    OrderLine,
    Receipt,
    Request,
    RequestItem,
    School,
    Supplier,
    User,
)

configure_mappers()
assert Base.metadata.sorted_tables

expected = {
    "schools": ("school_id", {"school_id", "school_name"}),
    "departments": ("department_id", {"department_id", "school_id", "department_name"}),
    "categories": ("category_id", {"category_id", "school_id", "category_name"}),
    "suppliers": ("supplier_id", {"supplier_id", "school_id", "supplier_name"}),
    "users": (
        "user_id",
        {
            "user_id",
            "school_id",
            "department_id",
            "full_name",
            "email",
            "password_hash",
            "role",
            "created_at",
        },
    ),
    "items": (
        "item_id",
        {
            "item_id",
            "school_id",
            "category_id",
            "item_name",
            "unit",
            "on_hand",
            "reserved",
            "lead_time_days",
            "safety_stock",
            "reorder_level",
            "minimum_order_quantity",
        },
    ),
    "item_suppliers": (
        "item_supplier_id",
        {"item_supplier_id", "item_id", "supplier_id", "unit_price"},
    ),
    "stock_ledger": (
        "transaction_id",
        {
            "transaction_id",
            "school_id",
            "item_id",
            "department_id",
            "user_id",
            "transaction_type",
            "quantity",
            "reference_type",
            "reference_id",
            "notes",
            "created_at",
        },
    ),
    "monthly_consumption": (
        "consumption_id",
        {
            "consumption_id",
            "school_id",
            "item_id",
            "department_id",
            "consumption_month",
            "quantity_used",
        },
    ),
    "resource_requests": (
        "request_id",
        {
            "request_id",
            "school_id",
            "department_id",
            "requested_by",
            "approved_by",
            "status",
            "reason",
            "requested_at",
            "approved_at",
        },
    ),
    "request_items": (
        "request_item_id",
        {
            "request_item_id",
            "request_id",
            "item_id",
            "requested_quantity",
            "issued_quantity",
        },
    ),
    "purchase_orders": (
        "po_id",
        {
            "po_id",
            "school_id",
            "supplier_id",
            "created_by",
            "status",
            "order_date",
            "expected_delivery_date",
            "created_at",
        },
    ),
    "po_items": (
        "po_item_id",
        {
            "po_item_id",
            "po_id",
            "item_id",
            "ordered_quantity",
            "received_quantity",
        },
    ),
    "receipts": (
        "receipt_id",
        {
            "receipt_id",
            "po_item_id",
            "received_quantity",
            "received_by",
            "received_at",
            "notes",
        },
    ),
}

for table_name, (primary_key, expected_columns) in expected.items():
    table = Base.metadata.tables[table_name]
    actual_columns = {column.name for column in table.columns}
    if table_name in {
        "stock_ledger",
        "monthly_consumption",
        "resource_requests",
        "request_items",
        "purchase_orders",
        "po_items",
        "receipts",
        "users",
    }:
        assert actual_columns == expected_columns
    else:
        assert actual_columns >= expected_columns
    assert [column.name for column in table.primary_key.columns] == [primary_key]

assert Base.metadata.tables["schools"].c.school_name.type.length == 150
assert Base.metadata.tables["departments"].c.department_name.type.length == 100
assert Base.metadata.tables["categories"].c.category_name.type.length == 100
assert Base.metadata.tables["suppliers"].c.supplier_name.type.length == 150
items = Base.metadata.tables["items"]
assert items.c.item_name.type.length == 150
assert items.c.unit.type.length == 30
for column_name in (
    "on_hand",
    "reserved",
    "lead_time_days",
    "safety_stock",
    "reorder_level",
    "minimum_order_quantity",
):
    assert isinstance(items.c[column_name].type, Integer)
unit_price = Base.metadata.tables["item_suppliers"].c.unit_price.type
assert isinstance(unit_price, Numeric)
assert (unit_price.precision, unit_price.scale) == (10, 2)

assert not {"sku", "department_id", "supplier_id", "price"} & {
    column.name for column in Item.__table__.columns
}
assert "lead_days" not in {column.name for column in Supplier.__table__.columns}
assert "school_id" in {column.name for column in Category.__table__.columns}
assert inspect(Item).relationships["item_suppliers"].uselist
assert inspect(Supplier).relationships["item_suppliers"].uselist

legacy_tables = {
    "balances",
    "stock_transactions",
    "resource_request_owners",
    "auth_sessions",
    "purchase_order_items",
    "goods_receipts",
    "forecast_results",
    "reorder_recommendations",
}
assert not legacy_tables & set(Base.metadata.tables)
assert type(Base.metadata.tables["stock_ledger"].c.transaction_id.type) is BigInteger
assert isinstance(Base.metadata.tables["monthly_consumption"].c.consumption_month.type, Date)
assert Ledger.id.property.columns[0].name == "transaction_id"
assert Ledger.kind.property.columns[0].name == "transaction_type"
assert Request.id.property.columns[0].name == "request_id"
assert Request.created.property.columns[0].name == "requested_at"
assert Order.id.property.columns[0].name == "po_id"
assert Order.expected.property.columns[0].name == "expected_delivery_date"
assert OrderLine.order_id.property.columns[0].name == "po_id"
assert Receipt.line_id.property.columns[0].name == "po_item_id"
assert User.id.property.columns[0].name == "user_id"
assert User.username.property.columns[0].name == "full_name"
assert User.role.property.columns[0].type.process_bind_param("Administrator", None) == "ADMIN"
assert User.role.property.columns[0].type.process_result_value("TEACHER", None) == "Teacher"

foreign_keys = {
    (foreign_key.parent.table.name, foreign_key.parent.name): (
        foreign_key.column.table.name,
        foreign_key.column.name,
    )
    for table_name in expected
    for foreign_key in Base.metadata.tables[table_name].foreign_keys
}
assert foreign_keys == {
    ("departments", "school_id"): ("schools", "school_id"),
    ("categories", "school_id"): ("schools", "school_id"),
    ("suppliers", "school_id"): ("schools", "school_id"),
    ("users", "school_id"): ("schools", "school_id"),
    ("users", "department_id"): ("departments", "department_id"),
    ("items", "school_id"): ("schools", "school_id"),
    ("items", "category_id"): ("categories", "category_id"),
    ("item_suppliers", "item_id"): ("items", "item_id"),
    ("item_suppliers", "supplier_id"): ("suppliers", "supplier_id"),
    ("stock_ledger", "school_id"): ("schools", "school_id"),
    ("stock_ledger", "item_id"): ("items", "item_id"),
    ("stock_ledger", "department_id"): ("departments", "department_id"),
    ("monthly_consumption", "school_id"): ("schools", "school_id"),
    ("monthly_consumption", "item_id"): ("items", "item_id"),
    ("monthly_consumption", "department_id"): ("departments", "department_id"),
    ("resource_requests", "school_id"): ("schools", "school_id"),
    ("resource_requests", "department_id"): ("departments", "department_id"),
    ("request_items", "request_id"): ("resource_requests", "request_id"),
    ("request_items", "item_id"): ("items", "item_id"),
    ("purchase_orders", "school_id"): ("schools", "school_id"),
    ("purchase_orders", "supplier_id"): ("suppliers", "supplier_id"),
    ("po_items", "po_id"): ("purchase_orders", "po_id"),
    ("po_items", "item_id"): ("items", "item_id"),
    ("receipts", "po_item_id"): ("po_items", "po_item_id"),
}

assert inspect(Request).relationships["lines"].uselist
assert inspect(RequestItem).relationships["request"].mapper.class_ is Request
assert inspect(Order).relationships["lines"].uselist
assert inspect(OrderLine).relationships["receipts"].uselist
"""
    backend = Path(__file__).resolve().parents[1]
    result = subprocess.run(
        [sys.executable, "-c", check],
        cwd=backend,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
