import os
from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

class Base(DeclarativeBase):
    pass

database_url = os.environ.get("DATABASE_URL", "postgresql+psycopg://localhost:5432/school_inventory")
connect_args = {"connect_timeout":5} if database_url.startswith("postgresql") else {}
engine = create_engine(database_url, pool_pre_ping=True, connect_args=connect_args)
Session = sessionmaker(engine, expire_on_commit=False)

def get_db():
    with Session() as db:
        yield db

