import os
from pathlib import Path
from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.engine import make_url
from sqlalchemy.orm import DeclarativeBase, sessionmaker

class Base(DeclarativeBase):
    pass

# Load backend/.env regardless of the working directory. Shell variables take precedence.
load_dotenv(Path(__file__).resolve().parents[1] / ".env", override=False)

database_url = os.environ.get("DATABASE_URL")
if not database_url:
    raise RuntimeError("DATABASE_URL is required. Set it in backend/.env or the process environment.")

url = make_url(database_url)
if url.get_backend_name() != "postgresql":
    raise RuntimeError("DATABASE_URL must use PostgreSQL. SQLite fallback is disabled.")

engine = create_engine(url, pool_pre_ping=True, connect_args={"connect_timeout": 5})
Session = sessionmaker(engine, expire_on_commit=False)

def get_db():
    with Session() as db:
        yield db
