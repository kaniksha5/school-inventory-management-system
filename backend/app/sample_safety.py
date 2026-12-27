"""Safety checks for scripts that write demonstration records."""

from sqlalchemy import text


APPROVED_SAMPLE_DATABASES = frozenset({
    "school_inventory_test",
    "school_inventory_demo",
})


def require_approved_sample_database(db) -> str:
    """Verify the active transaction targets an explicitly approved demo DB."""
    database = db.execute(text("SELECT current_database()")).scalar_one()
    if database == "school_inventory" or database not in APPROVED_SAMPLE_DATABASES:
        raise RuntimeError(
            "Sample-data writes are allowed only in school_inventory_test "
            "or school_inventory_demo."
        )
    return database
