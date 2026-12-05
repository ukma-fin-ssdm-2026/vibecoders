import sqlite3
from types import SimpleNamespace

import pytest
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from sqlalchemy import String, select, text
from sqlalchemy.dialects import mysql
from sqlalchemy.exc import OperationalError
from sqlalchemy.engine import make_url

import db
import store
from db import MYSQL_BACKENDS, Base, build_engine_options, resolve_database_url, run_migrations
from models import Room
from resilience import is_transient_db_error


class FakeDriverError(Exception):
    """Імітація винятку PyMySQL: перший аргумент містить числовий код помилки MySQL."""


def mysql_error(code: int, message: str) -> OperationalError:
    return OperationalError("UPDATE games SET ...", {}, FakeDriverError(code, message))


@pytest.mark.technical
def test_mysql_url_without_driver_uses_pymysql():
    assert resolve_database_url("mysql://user:secret@db-host:3306/club").drivername == "mysql+pymysql"


@pytest.mark.technical
def test_explicit_driver_and_other_backends_are_not_rewritten():
    assert resolve_database_url("mysql+pymysql://u:p@h/club").drivername == "mysql+pymysql"
    assert resolve_database_url("sqlite:///:memory:").drivername == "sqlite"


@pytest.mark.technical
def test_mysql_engine_options_set_utf8mb4_timeout_and_pool_health():
    options = build_engine_options(make_url("mysql+pymysql://u:p@h/club"))

    assert options["connect_args"]["charset"] == "utf8mb4"
    assert options["connect_args"]["connect_timeout"] >= 1
    assert options["pool_pre_ping"] is True
    assert options["pool_recycle"] == 1800


@pytest.mark.technical
def test_mysql_engine_options_keep_charset_from_url():
    options = build_engine_options(make_url("mysql+pymysql://u:p@h/club?charset=latin1"))

    assert "charset" not in options["connect_args"]


@pytest.mark.technical
def test_sqlite_engine_options_stay_sqlite_only():
    options = build_engine_options(make_url("sqlite:///:memory:"))

    assert options["connect_args"]["check_same_thread"] is False
    assert "timeout" in options["connect_args"]
    assert "pool_pre_ping" not in options


@pytest.mark.technical
def test_unknown_backend_gets_no_special_options():
    assert build_engine_options(make_url("postgresql://u:p@h/club")) == {"connect_args": {}}


@pytest.mark.technical
@pytest.mark.parametrize("code", [1205, 1213])
def test_mysql_deadlock_and_lock_wait_timeout_are_transient(code):
    assert is_transient_db_error(mysql_error(code, "temporary")) is True


@pytest.mark.technical
@pytest.mark.parametrize("code", [1045, 1062, 1146])
def test_other_mysql_errors_are_not_transient(code):
    assert is_transient_db_error(mysql_error(code, "Access denied for user")) is False


@pytest.mark.technical
def test_sqlite_locked_error_is_still_transient():
    exc = OperationalError("SELECT 1", {}, sqlite3.OperationalError("database is locked"))

    assert is_transient_db_error(exc) is True


@pytest.mark.technical
def test_every_string_column_has_a_length_for_mysql():
    missing = [
        f"{table.name}.{column.name}"
        for table in Base.metadata.tables.values()
        for column in table.columns
        if type(column.type) is String and column.type.length is None  # Text має власний клас, його не чіпаємо
    ]
    assert missing == []


@pytest.mark.technical
def test_room_lock_query_renders_for_update_on_mysql():
    query = select(Room.id).where(Room.id == "room_1").with_for_update()

    assert "FOR UPDATE" in str(query.compile(dialect=mysql.dialect()))


class RecordingSession:
    def __init__(self):
        self.calls = []

    def query(self, *_columns):
        self.calls.append("query")
        return self

    def filter(self, *_conditions):
        self.calls.append("filter")
        return self

    def with_for_update(self):
        self.calls.append("with_for_update")
        return self

    def first(self):
        self.calls.append("first")

    def rollback(self):
        self.calls.append("rollback")

    def close(self):
        self.calls.append("close")


@pytest.fixture
def fake_mysql(monkeypatch):
    session = RecordingSession()
    monkeypatch.setattr(db, "engine", SimpleNamespace(dialect=SimpleNamespace(name="mysql")))
    monkeypatch.setattr(store, "SessionLocal", lambda: session)
    return session


@pytest.mark.technical
def test_room_booking_lock_takes_row_lock_on_mysql_and_releases_it(fake_mysql):
    with store.room_booking_lock("room_1"):
        assert fake_mysql.calls == ["query", "filter", "with_for_update", "first"]

    assert fake_mysql.calls[-2:] == ["rollback", "close"]


@pytest.mark.technical
def test_room_booking_lock_releases_row_lock_when_body_fails(fake_mysql):
    with pytest.raises(RuntimeError):
        with store.room_booking_lock("room_1"):
            raise RuntimeError("boom")

    assert fake_mysql.calls[-2:] == ["rollback", "close"]


@pytest.mark.technical
def test_room_booking_lock_does_not_open_a_session_on_sqlite(monkeypatch):
    def forbidden():
        raise AssertionError("На SQLite рядкове блокування не потрібне")

    monkeypatch.setattr(store, "SessionLocal", forbidden)

    with store.room_booking_lock("room_1"):
        pass


@pytest.mark.technical
@pytest.mark.skipif(db.engine.dialect.name not in MYSQL_BACKENDS, reason="потрібен TEST_DATABASE_URL з MySQL")
def test_migrations_build_the_models_schema_on_real_mysql():
    Base.metadata.drop_all(bind=db.engine)
    with db.engine.begin() as connection:
        connection.execute(text("DROP TABLE IF EXISTS alembic_version"))

    run_migrations(db.engine)

    with db.engine.connect() as connection:
        assert compare_metadata(MigrationContext.configure(connection), Base.metadata) == []
