"""Check the configured application database and Redis connections."""
import os
from sqlalchemy import text
from redis import Redis
from app.db import engine

def check():
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
        print("Database: connected (" + engine.dialect.name + ")")
    except Exception as error:
        print("Database: unavailable (" + type(error).__name__ + ")")
    try:
        client = Redis.from_url(os.environ.get("REDIS_URL", "redis://localhost:6379/0"),
                                socket_connect_timeout=3, socket_timeout=3)
        client.ping()
        print("Redis: connected")
    except Exception as error:
        print("Redis: unavailable (" + type(error).__name__ + ")")

if __name__ == "__main__":
    check()
