"""Compare inventory table metadata with PostgreSQL without changing data."""
import os
from sqlalchemy import create_engine, inspect
from sqlalchemy.engine import make_url
from sqlalchemy.exc import SQLAlchemyError

def main():
    value = os.environ.get("DATABASE_URL")
    if not value:
        raise SystemExit("DATABASE_URL is unset. No database inspection performed.")
    url = make_url(value)
    if url.get_backend_name() != "postgresql":
        raise SystemExit("DATABASE_URL must target PostgreSQL.")
    engine = create_engine(url, connect_args={"connect_timeout": 5}, hide_parameters=True)
    try:
        with engine.connect() as connection:
            connection.exec_driver_sql("SET TRANSACTION READ ONLY")
            schema = inspect(connection)
            names = set(schema.get_table_names(schema="public"))
            inventory = ["schools", "departments", "categories", "suppliers", "items",
                         "balances", "item_suppliers", "stock_ledger", "stock_transactions",
                         "monthly_consumption", "resource_requests", "request_items",
                         "purchase_orders", "po_items", "purchase_order_items",
                         "receipts", "goods_receipts", "forecast_results",
                         "reorder_recommendations"]
            for name in inventory:
                if name not in names:
                    print(f"{name}: absent")
                    continue
                columns = schema.get_columns(name, schema="public")
                pk = schema.get_pk_constraint(name, schema="public")["constrained_columns"]
                print(f"{name}: columns={[(c['name'], str(c['type'])) for c in columns]} PK={pk}")
                for fk in schema.get_foreign_keys(name, schema="public"):
                    print(f"  FK {fk['constrained_columns']} -> "
                          f"{fk['referred_table']}.{fk['referred_columns']}")
            if "alembic_version" in names:
                print("alembic_version table exists.")
            else:
                print("alembic_version table absent.")
            connection.rollback()
    except SQLAlchemyError:
        raise SystemExit("PostgreSQL inspection failed. Check the local connection configuration.")
    finally:
        engine.dispose()

if __name__ == "__main__":
    main()
