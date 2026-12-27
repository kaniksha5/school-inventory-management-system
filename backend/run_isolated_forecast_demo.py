"""Run the application against the isolated forecast test database only."""
import argparse
import os
import secrets

from sqlalchemy import text

from prepare_forecast_test_data import test_database_url


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--prepare", action="store_true", help="Create missing test tables")
    args = parser.parse_args()
    url = test_database_url().set(drivername="postgresql+psycopg")
    if url.database != "school_inventory_test":
        raise RuntimeError("Unexpected database")
    os.environ["DATABASE_URL"] = url.render_as_string(hide_password=False)
    os.environ["FRONTEND_ORIGIN"] = "http://localhost:5181"
    os.environ["ENVIRONMENT"] = "development"
    os.environ["AUTH_COOKIE_SECURE"] = "false"
    os.environ["AUTH_SECRET_KEY"] = secrets.token_urlsafe(48)

    from app.db import Base, engine
    from app import models  # Register all current mappings.
    from sqlalchemy.orm import configure_mappers

    configure_mappers()
    with engine.begin() as connection:
        if connection.scalar(text("SELECT current_database()")) != "school_inventory_test":
            raise RuntimeError("Database identity mismatch")
        print("Verified database: school_inventory_test", flush=True)
        if args.prepare:
            Base.metadata.create_all(connection)
            print("Missing test tables created.", flush=True)
            return
    import uvicorn
    uvicorn.run("app.main:app", host="127.0.0.1", port=8001, access_log=False)


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print("Demo stopped:", type(exc).__name__, "(connection details withheld)")
        raise SystemExit(1)
