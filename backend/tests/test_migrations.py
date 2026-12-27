import os
from pathlib import Path
import subprocess
import sys


def test_sqlite_database_configuration_is_explicitly_rejected():
    backend = Path(__file__).resolve().parents[1]
    env = {**os.environ, "DATABASE_URL": "sqlite:///unsupported.db"}
    result = subprocess.run(
        [sys.executable, "-c", "import app.db"],
        cwd=backend,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode != 0
    assert "DATABASE_URL must use PostgreSQL" in result.stderr
