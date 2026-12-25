"""Check the configured PostgreSQL server and create school_inventory if absent.

Uses DATABASE_URL. Does not run migrations or print connection details.
"""
import os
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import SQLAlchemyError

def main():
    value = os.environ.get("DATABASE_URL")
    if not value:
        raise SystemExit("Set DATABASE_URL to the PostgreSQL school_inventory URL first.")
    url = make_url(value)
    if url.get_backend_name() != "postgresql" or url.database != "school_inventory":
        raise SystemExit("DATABASE_URL must target PostgreSQL database school_inventory.")
    engine = create_engine(url.set(database="postgres"), isolation_level="AUTOCOMMIT",
                           connect_args={"connect_timeout": 5}, hide_parameters=True)
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
            exists = conn.scalar(text("SELECT 1 FROM pg_database WHERE datname = 'school_inventory'"))
            if exists:
                print("Server connected; school_inventory already exists.")
            else:
                conn.execute(text("CREATE DATABASE school_inventory"))
                print("Server connected; school_inventory created.")
    except SQLAlchemyError:
        raise SystemExit("PostgreSQL connection or database creation failed. No migrations were run.")
    finally:
        engine.dispose()

if __name__ == "__main__":
    main()
