import os
from pathlib import Path
import subprocess
import sys
from sqlalchemy import create_engine, inspect
from app.db import Base
from app import models

def test_initial_migrations(tmp_path):
    url = "sqlite:///" + (tmp_path / "migration.db").as_posix()
    env = {**os.environ, "DATABASE_URL":url}
    subprocess.run([sys.executable, "-m", "alembic", "upgrade", "head"],
                   cwd=Path(__file__).resolve().parents[1], env=env, check=True)
    engine = create_engine(url)
    try:
        schema = inspect(engine)
        assert set(Base.metadata.tables).issubset(schema.get_table_names())
        for name, table in Base.metadata.tables.items():
            expected = {(fk.parent.name, fk.column.table.name, fk.column.name)
                        for fk in table.foreign_keys}
            actual = {(fk["constrained_columns"][0], fk["referred_table"], fk["referred_columns"][0])
                      for fk in schema.get_foreign_keys(name)}
            assert expected == actual
        assert schema.get_check_constraints("balances")
    finally:
        engine.dispose()
