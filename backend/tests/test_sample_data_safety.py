from types import SimpleNamespace
from datetime import date, timedelta

import pytest
from sqlalchemy.exc import OperationalError

from app import sample_consumption, seed
from app.sample_safety import require_approved_sample_database
from app.models import Department, Item, School


class FakeResult:
    def __init__(self, rows=()):
        self.rows = list(rows)

    def scalar_one(self):
        return self.rows[0]

    def all(self):
        return self.rows


class FakeDb:
    def __init__(self, database):
        self.database = database
        self.events = []
        self.writes = []
        self.commits = 0

    def execute(self, statement):
        self.events.append(("execute", str(statement)))
        return FakeResult([self.database])

    def get(self, model, key):
        self.events.append(("get", model.__name__))
        if model is School:
            return SimpleNamespace(id=key)
        if model is Department:
            return SimpleNamespace(id=key, school_id=1)
        raise AssertionError(f"Unexpected model lookup: {model.__name__}")

    def scalar(self, statement):
        self.events.append(("scalar", str(statement)))
        return SimpleNamespace(id=1, school_id=1)

    def scalars(self, statement):
        self.events.append(("scalars", str(statement)))
        return FakeResult()

    def add(self, record):
        self.events.append(("add", type(record).__name__))
        self.writes.append(record)

    def add_all(self, records):
        self.events.append(("add_all", ""))
        self.writes.extend(records)

    def flush(self):
        self.events.append(("flush", ""))

    def commit(self):
        self.commits += 1


class ConnectionFailureDb(FakeDb):
    def execute(self, statement):
        self.events.append(("execute", str(statement)))
        raise OperationalError(
            str(statement), {}, ConnectionError("mock database connection failed")
        )


class MismatchedDepartmentDb(FakeDb):
    def get(self, model, key):
        self.events.append(("get", model.__name__))
        if model is School:
            return SimpleNamespace(id=key)
        if model is Department:
            return SimpleNamespace(id=key, school_id=2)
        raise AssertionError(f"Unexpected model lookup: {model.__name__}")


class OccupiedMonthsDb(FakeDb):
    def scalars(self, statement):
        self.events.append(("scalars", str(statement)))
        existing_month = date.today().replace(day=1) - timedelta(days=1)
        return FakeResult([existing_month])


class FakeBegin:
    def __init__(self, db):
        self.db = db

    def __enter__(self):
        return self.db

    def __exit__(self, exc_type, exc, traceback):
        return False


class FakeSessionFactory:
    def __init__(self, db):
        self.db = db

    def begin(self):
        return FakeBegin(self.db)


@pytest.mark.parametrize("database", ["school_inventory_test", "school_inventory_demo"])
def test_explicitly_approved_demo_databases_are_accepted(database):
    db = FakeDb(database)

    assert require_approved_sample_database(db) == database
    assert db.events == [("execute", "SELECT current_database()")]


def test_production_database_is_rejected():
    db = FakeDb("school_inventory")

    with pytest.raises(RuntimeError, match="only in school_inventory_test"):
        require_approved_sample_database(db)

    assert db.events == [("execute", "SELECT current_database()")]
    assert not db.writes


def test_actual_wrong_database_is_rejected_even_if_url_looks_safe(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql://localhost/school_inventory_test")
    db = FakeDb("school_inventory")

    with pytest.raises(RuntimeError, match="only in school_inventory_test"):
        require_approved_sample_database(db)

    assert db.events == [("execute", "SELECT current_database()")]


@pytest.mark.parametrize("entrypoint", [seed.seed, seed.expand_demo])
def test_seed_entrypoints_reject_production_before_other_queries(monkeypatch, entrypoint):
    db = FakeDb("school_inventory")
    monkeypatch.setattr(seed, "Session", FakeSessionFactory(db))

    with pytest.raises(RuntimeError, match="only in school_inventory_test"):
        entrypoint()

    assert db.events == [("execute", "SELECT current_database()")]
    assert not db.writes


def test_sample_apply_rejects_production_before_lookups_or_writes(monkeypatch):
    db = FakeDb("school_inventory")
    monkeypatch.setattr(sample_consumption, "Session", FakeSessionFactory(db))

    with pytest.raises(RuntimeError, match="only in school_inventory_test"):
        sample_consumption.main(["--school-id", "1", "--item-id", "1",
                                 "--department-id", "1", "--apply"])

    assert db.events == [("execute", "SELECT current_database()")]
    assert not db.writes


def test_sample_apply_checks_database_first_and_accepts_approved_test_db(monkeypatch):
    db = FakeDb("school_inventory_test")
    monkeypatch.setattr(sample_consumption, "Session", FakeSessionFactory(db))

    sample_consumption.main(["--school-id", "1", "--item-id", "1",
                             "--department-id", "1", "--apply"])

    assert db.events[0] == ("execute", "SELECT current_database()")
    assert db.events[-1][0] == "add_all"
    assert len(db.writes) == 12


def test_sample_preview_performs_no_database_identity_or_write_operations(monkeypatch):
    db = FakeDb("school_inventory")
    monkeypatch.setattr(sample_consumption, "Session", FakeSessionFactory(db))

    sample_consumption.main(["--school-id", "1", "--item-id", "1",
                             "--department-id", "1"])

    assert all(event[0] != "execute" for event in db.events)
    assert all(event[0] != "add_all" for event in db.events)
    assert not db.writes


def test_sample_apply_connection_failure_propagates_before_writes(monkeypatch):
    db = ConnectionFailureDb("school_inventory_test")
    monkeypatch.setattr(sample_consumption, "Session", FakeSessionFactory(db))

    with pytest.raises(OperationalError, match="mock database connection failed"):
        sample_consumption.main(["--school-id", "1", "--item-id", "1",
                                 "--department-id", "1", "--apply"])

    assert db.events == [("execute", "SELECT current_database()")]
    assert not db.writes
    assert db.commits == 0


def test_shared_demo_school_writer_rejects_production_before_writes():
    db = FakeDb("school_inventory")

    with pytest.raises(RuntimeError, match="only in school_inventory_test"):
        seed.add_demo_schools(db, [], [], [])

    assert db.events == [("execute", "SELECT current_database()")]
    assert not db.writes
    assert db.commits == 0


def test_sample_apply_rejects_school_item_department_mismatch(monkeypatch):
    db = MismatchedDepartmentDb("school_inventory_test")
    monkeypatch.setattr(sample_consumption, "Session", FakeSessionFactory(db))

    with pytest.raises(SystemExit) as error:
        sample_consumption.main(["--school-id", "1", "--item-id", "1",
                                 "--department-id", "2", "--apply"])

    assert error.value.code == 2
    assert db.events[0] == ("execute", "SELECT current_database()")
    assert not db.writes
    assert db.commits == 0


def test_sample_apply_rejects_occupied_months_without_inserting(monkeypatch):
    db = OccupiedMonthsDb("school_inventory_test")
    monkeypatch.setattr(sample_consumption, "Session", FakeSessionFactory(db))

    with pytest.raises(SystemExit) as error:
        sample_consumption.main(["--school-id", "1", "--item-id", "1",
                                 "--department-id", "1", "--apply"])

    assert error.value.code == 2
    assert db.events[0] == ("execute", "SELECT current_database()")
    assert not db.writes
    assert db.commits == 0
