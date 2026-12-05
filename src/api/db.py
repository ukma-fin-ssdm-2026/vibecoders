"""Підключення до бази даних (SQLAlchemy 2, за замовчуванням SQLite).

Адреса береться зі змінної DATABASE_URL. Відносний шлях SQLite (наприклад, ``sqlite:///club.db``)
розв'язується відносно каталогу даних DATA_DIR (за замовчуванням ``<корінь репозиторію>/data``),
тому файл БД не залежить від того, з якої папки запущено сервер.
"""

import logging
import math
import os
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator, Optional, Union

from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, event, inspect
from sqlalchemy.engine import Connection, Engine, make_url, URL
from sqlalchemy.orm import Session, declarative_base, sessionmaker

logger = logging.getLogger("api.db")

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_DATABASE_URL = "sqlite:///club.db"
MIGRATIONS_DIR = Path(__file__).resolve().parent / "migrations"
# Ревізія, що відповідає схемі, яку раніше створював Base.metadata.create_all (див. migrations/versions).
BASELINE_REVISION = "0001"


def resolve_database_url(database_url: Union[str, URL, None] = None) -> URL:
    configured_url = database_url or os.getenv("DATABASE_URL")
    if configured_url is None:
        data_dir = Path(os.getenv("DATA_DIR", PROJECT_ROOT)).expanduser().resolve()
        configured_url = f"sqlite:///{data_dir / 'club.db'}"

    url = make_url(configured_url)
    if url.drivername == "mysql":
        # Драйвер за замовчуванням (mysqlclient) вимагає системних бібліотек; ми ставимо чисто-Python PyMySQL.
        url = url.set(drivername="mysql+pymysql")
    if url.get_backend_name() == "sqlite" and url.database not in (None, "", ":memory:"):
        if not url.database.startswith("file:"):
            database_path = Path(url.database).expanduser().resolve()
            database_path.parent.mkdir(parents=True, exist_ok=True)
            url = url.set(database=str(database_path))
    return url


def enable_sqlite_foreign_keys(engine: Engine) -> None:
    if engine.dialect.name != "sqlite":
        return

    @event.listens_for(engine, "connect")
    def set_sqlite_foreign_keys(connection, _record):
        cursor = connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()


def configure_engine(target: Engine) -> Engine:
    """Вмикає перевірку зовнішніх ключів для SQLite. Викликається і для тестового engine."""
    enable_sqlite_foreign_keys(target)
    return target


DEFAULT_DB_TIMEOUT_SECONDS = 10.0


def read_db_timeout(raw_value: Optional[str] = None) -> float:
    raw = os.getenv("DB_TIMEOUT_SECONDS") if raw_value is None else raw_value
    if raw is None or not raw.strip():
        return DEFAULT_DB_TIMEOUT_SECONDS
    try:
        timeout = float(raw)
    except ValueError:
        logger.warning("DB_TIMEOUT_SECONDS=%r is not a number, using %s", raw, DEFAULT_DB_TIMEOUT_SECONDS)
        return DEFAULT_DB_TIMEOUT_SECONDS
    if not math.isfinite(timeout) or timeout <= 0:
        logger.warning("DB_TIMEOUT_SECONDS=%r is out of range, using %s", raw, DEFAULT_DB_TIMEOUT_SECONDS)
        return DEFAULT_DB_TIMEOUT_SECONDS
    return timeout


MYSQL_BACKENDS = ("mysql", "mariadb")


def build_engine_options(url: URL) -> dict:
    """Аргументи create_engine для конкретної СУБД: SQLite, MySQL або інша."""
    backend = url.get_backend_name()
    if backend == "sqlite":
        return {"connect_args": {"check_same_thread": False, "timeout": read_db_timeout()}}
    if backend in MYSQL_BACKENDS:
        connect_args = {
            "connect_timeout": max(1, int(read_db_timeout())),
            # Без цього очікування метаданих (DROP/ALTER) триває «вічність»; краще швидка помилка, ніж зависання.
            "init_command": "SET SESSION lock_wait_timeout=15, innodb_lock_wait_timeout=15",
        }
        if "charset" not in url.query:
            connect_args["charset"] = "utf8mb4"  # українські літери та емодзі
        # pool_pre_ping перевіряє з'єднання перед використанням, pool_recycle не дає серверу закрити його як застаріле.
        return {"connect_args": connect_args, "pool_pre_ping": True, "pool_recycle": 1800}
    return {"connect_args": {}}


def create_database_engine(database_url: Union[str, URL, None] = None) -> Engine:
    url = resolve_database_url(database_url)
    engine = create_engine(url, **build_engine_options(url))
    enable_sqlite_foreign_keys(engine)
    return engine


DATABASE_URL = resolve_database_url()
# URL передається об'єктом: str(URL) маскує пароль зірочками, і вхід у MySQL з паролем не спрацював би.
engine = create_database_engine(DATABASE_URL)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


@contextmanager
def session_scope() -> Iterator[Session]:
    """Сесія з commit/rollback. SessionLocal береться під час виклику, тож тести можуть її підмінити."""
    session = SessionLocal()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def alembic_config() -> Config:
    """Конфігурація Alembic без alembic.ini: шлях до міграцій абсолютний, тож робочий каталог не важливий."""
    config = Config()
    config.set_main_option("script_location", str(MIGRATIONS_DIR))
    return config


def is_unversioned_legacy_schema(connection: Connection) -> bool:
    """База створена до Alembic (через create_all): таблиці є, а таблиці alembic_version ще немає."""
    tables = set(inspect(connection).get_table_names())
    return "users" in tables and "alembic_version" not in tables


def run_migrations(target_engine: Optional[Engine] = None, revision: str = "head") -> None:
    """Застосовує міграції до ``revision``. Стару базу без alembic_version спершу позначає baseline-ревізією."""
    target = target_engine if target_engine is not None else engine
    config = alembic_config()
    with target.begin() as connection:
        config.attributes["connection"] = connection
        if is_unversioned_legacy_schema(connection):
            command.stamp(config, BASELINE_REVISION)
        command.upgrade(config, revision)


def init_db():
    """Створює каталог для файлу SQLite (якщо його немає) і приводить схему до останньої міграції Alembic."""
    import models  # noqa: F401

    database = engine.url.database
    if engine.dialect.name == "sqlite" and database and database != ":memory:":
        Path(database).parent.mkdir(parents=True, exist_ok=True)
    run_migrations(engine)
