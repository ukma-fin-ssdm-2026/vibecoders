"""Скидання даних БД до початкового демо-стану через seed_db()."""

import argparse
import sys
from pathlib import Path
from typing import List, Optional, Tuple

API_DIR = Path(__file__).resolve().parents[1] / "src" / "api"
if str(API_DIR) not in sys.path:
    sys.path.insert(0, str(API_DIR))

import db  # noqa: E402
from models import Enrollment, Game, LoginFailure, Notification, Room, RoomBlock, Token, User  # noqa: E402
import seed  # noqa: E402

# Порядок видалення з урахуванням зовнішніх ключів (alembic_version не чіпаємо).
DELETE_ORDER = (
    Notification,
    LoginFailure,
    Enrollment,
    Game,
    RoomBlock,
    Token,
    User,
    Room,
)


def masked_database_url() -> str:
    """Повертає адресу поточної БД без пароля."""
    return db.resolve_database_url().render_as_string(hide_password=True)


def reset_demo_data() -> List[Tuple[str, int]]:
    """Очищає всі таблиці даних (окрім alembic_version) і засіває демо-дані заново."""
    target_url = masked_database_url()
    print(f"Очищення бази даних: {target_url}")

    session = db.SessionLocal()
    try:
        for model in DELETE_ORDER:
            session.query(model).delete()
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()

    seed.seed_db()

    counts: List[Tuple[str, int]] = []
    session = db.SessionLocal()
    try:
        for model in DELETE_ORDER:
            counts.append((model.__tablename__, session.query(model).count()))
    finally:
        session.close()

    print("Кількість рядків у таблицях:")
    for table_name, count in counts:
        print(f"  {table_name}: {count}")
    return counts


def parse_args(argv: Optional[List[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Очищає всі таблиці даних (окрім alembic_version) і повторно викликає seed_db().",
    )
    parser.add_argument(
        "--yes",
        action="store_true",
        help="Підтвердити видалення всіх даних у поточній БД.",
    )
    return parser.parse_args(argv)


def main(argv: Optional[List[str]] = None) -> int:
    args = parse_args(argv)
    target_url = masked_database_url()
    if not args.yes:
        print(f"Цільова база даних: {target_url}")
        print("Без прапора --yes дані не видаляються.")
        print("Запустіть повторно з підтвердженням: python scripts/reset_demo_data.py --yes")
        return 1

    reset_demo_data()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
