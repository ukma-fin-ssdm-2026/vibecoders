"""Середовище Alembic: адреса БД і метадані беруться з коду застосунку (db.py, models.py)."""

from logging.config import fileConfig

from alembic import context

import models  # noqa: F401  (реєструє всі таблиці в Base.metadata)
from db import Base, create_database_engine, resolve_database_url

config = context.config

# Журнал із alembic.ini вмикаємо лише для командного рядка: при запуску з коду (db.run_migrations)
# з'єднання передає застосунок, і чіпати налаштування логування не треба.
if config.config_file_name is not None and config.attributes.get("connection") is None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata


def run_migrations_offline() -> None:  # pragma: no cover
    """Режим ``alembic upgrade head --sql``: лише генерує SQL, без підключення до БД."""
    url = resolve_database_url()
    context.configure(
        url=url.render_as_string(hide_password=False),
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        render_as_batch=url.get_backend_name() == "sqlite",
    )
    with context.begin_transaction():
        context.run_migrations()


def _run_with_connection(connection) -> None:
    context.configure(
        connection=connection,
        target_metadata=target_metadata,
        compare_type=True,
        # SQLite не вміє ALTER для більшості змін, тому майбутні міграції для нього виконуються пакетно.
        render_as_batch=connection.dialect.name == "sqlite",
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    connection = config.attributes.get("connection")
    if connection is not None:
        _run_with_connection(connection)
        return
    engine = create_database_engine()  # pragma: no cover
    try:  # pragma: no cover
        with engine.connect() as new_connection:
            _run_with_connection(new_connection)
            new_connection.commit()
    finally:  # pragma: no cover
        engine.dispose()


if context.is_offline_mode():  # pragma: no cover
    run_migrations_offline()
else:
    run_migrations_online()
