import pytest
from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from alembic.script import ScriptDirectory
from sqlalchemy import inspect, text

import db
import models  # noqa: F401
from db import Base, alembic_config, create_database_engine, run_migrations


def head_revision() -> str:
    return ScriptDirectory.from_config(alembic_config()).get_current_head()


def current_revision(engine) -> str:
    with engine.connect() as connection:
        return connection.execute(text("SELECT version_num FROM alembic_version")).scalar_one()


@pytest.fixture
def sqlite_engine(tmp_path):
    engine = create_database_engine(f"sqlite:///{tmp_path / 'migrations.db'}")
    yield engine
    engine.dispose()


@pytest.mark.technical
def test_migrations_have_single_head_and_baseline_is_first():
    script = ScriptDirectory.from_config(alembic_config())
    assert len(script.get_heads()) == 1
    assert script.get_revision(db.BASELINE_REVISION).down_revision is None


@pytest.mark.technical
def test_upgrade_creates_every_model_table_on_empty_database(sqlite_engine):
    run_migrations(sqlite_engine)

    tables = set(inspect(sqlite_engine).get_table_names())
    assert tables == set(Base.metadata.tables) | {"alembic_version"}
    assert current_revision(sqlite_engine) == head_revision()


@pytest.mark.technical
def test_migrated_schema_matches_models(sqlite_engine):
    """Страж для майбутніх змін моделей: нова колонка без міграції зробить цей тест червоним."""
    run_migrations(sqlite_engine)

    with sqlite_engine.connect() as connection:
        differences = compare_metadata(MigrationContext.configure(connection), Base.metadata)
    assert differences == []


@pytest.mark.technical
def test_upgrade_is_idempotent(sqlite_engine):
    run_migrations(sqlite_engine)
    run_migrations(sqlite_engine)

    assert current_revision(sqlite_engine) == head_revision()


@pytest.mark.technical
def test_legacy_database_is_stamped_and_keeps_data(sqlite_engine):
    config = alembic_config()
    with sqlite_engine.begin() as connection:
        config.attributes["connection"] = connection
        command.upgrade(config, db.BASELINE_REVISION)
        connection.execute(text("DROP TABLE alembic_version"))
        connection.execute(
            text(
                "INSERT INTO users (id, email, password_hash, name, role, is_blocked, failed_login_attempts) "
                "VALUES ('user_9', 'old@club.test', 'hash', 'Стара', 'player', 0, 0)"
            )
        )

    run_migrations(sqlite_engine)

    assert current_revision(sqlite_engine) == head_revision()
    with sqlite_engine.connect() as connection:
        assert connection.execute(text("SELECT email FROM users WHERE id = 'user_9'")).scalar_one() == "old@club.test"
        assert connection.execute(text("SELECT avatar FROM users WHERE id = 'user_9'")).scalar_one() is None


@pytest.mark.technical
def test_downgrade_avatar_migration_preserves_baseline_schema_and_user_data(sqlite_engine):
    run_migrations(sqlite_engine)
    with sqlite_engine.begin() as connection:
        connection.execute(
            text(
                "INSERT INTO users (id, email, password_hash, name, role, is_blocked, "
                "failed_login_attempts, avatar, avatar_mime) "
                "VALUES ('user_9', 'old@club.test', 'hash', 'Стара', 'player', 0, 0, :avatar, 'image/png')"
            ),
            {"avatar": b"\x89PNG\r\n\x1a\n"},
        )

    config = alembic_config()
    with sqlite_engine.begin() as connection:
        config.attributes["connection"] = connection
        command.downgrade(config, db.BASELINE_REVISION)

    columns = {column["name"] for column in inspect(sqlite_engine).get_columns("users")}
    assert "avatar" not in columns
    assert "avatar_mime" not in columns
    with sqlite_engine.connect() as connection:
        assert connection.execute(text("SELECT email FROM users WHERE id = 'user_9'")).scalar_one() == "old@club.test"
    assert current_revision(sqlite_engine) == db.BASELINE_REVISION


@pytest.mark.technical
def test_downgrade_to_base_removes_all_tables(sqlite_engine):
    run_migrations(sqlite_engine)
    config = alembic_config()
    with sqlite_engine.begin() as connection:
        config.attributes["connection"] = connection
        command.downgrade(config, "base")

    assert set(inspect(sqlite_engine).get_table_names()) <= {"alembic_version"}


@pytest.mark.technical
def test_init_db_applies_migrations_to_the_configured_engine(sqlite_engine, monkeypatch):
    monkeypatch.setattr(db, "engine", sqlite_engine)

    db.init_db()

    tables = set(inspect(sqlite_engine).get_table_names())
    assert {"users", "rooms", "games", "login_failures", "alembic_version"} <= tables
