import subprocess
import sys
from pathlib import Path


def test_application_modules_import_without_database_configuration():
    check = r"""
import importlib
import pkgutil
import sys
import types

from sqlalchemy.orm import DeclarativeBase

db_module = types.ModuleType("app.db")

class Base(DeclarativeBase):
    pass

db_module.Base = Base
db_module.Session = None
db_module.get_db = lambda: None
sys.modules["app.db"] = db_module

import app
from app import models

removed_models = {"Balance", "Forecast", "Recommendation", "RequestOwner"}
assert not removed_models.intersection(vars(models))

module_names = [
    module.name
    for module in pkgutil.iter_modules(app.__path__)
    if module.name != "db"
]
for module_name in module_names:
    importlib.import_module(f"app.{module_name}")

assert "app.main" in sys.modules
assert "app.forecasting" in sys.modules
assert "app.worker" in sys.modules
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
