import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from alembic import command
from sqlalchemy import text

import db
import seed
import store
from models import Enrollment, Game, LoginFailure, Notification, Room, RoomBlock, Token, User

SCRIPTS_DIR = Path(__file__).resolve().parents[3] / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import reset_demo_data  # noqa: E402


def _create_custom_records() -> None:
    now = datetime.now(timezone.utc)
    session = db.SessionLocal()
    try:
        session.add(
            User(
                id="user_99",
                email="custom@club.test",
                password_hash=store.hash_password("custom-pass-1"),
                name="Тимчасовий",
                role="player",
            )
        )
        session.add(
            Game(
                id="game_99",
                master_id="user_1",
                room_id="room_1",
                title="Тимчасова гра",
                system="D&D 5e",
                starts_at=now + timedelta(days=20),
                duration_minutes=120,
                max_players=4,
            )
        )
        session.flush()
        session.add(Enrollment(game_id="game_99", player_id="user_99", enrolled_at=now))
        session.commit()
    finally:
        session.close()


@pytest.mark.technical
def test_reset_demo_data_without_yes_keeps_existing_records(monkeypatch, capsys):
    monkeypatch.setattr(seed, "SessionLocal", db.SessionLocal)
    _create_custom_records()

    exit_code = reset_demo_data.main([])
    captured = capsys.readouterr().out

    assert exit_code != 0
    assert "--yes" in captured

    session = db.SessionLocal()
    try:
        assert session.get(User, "user_99") is not None
        assert session.get(Game, "game_99") is not None
        assert session.query(Enrollment).filter(Enrollment.game_id == "game_99").count() == 1
    finally:
        session.close()


@pytest.mark.technical
def test_reset_demo_data_with_yes_replaces_data_with_seed_only(monkeypatch, capsys):
    monkeypatch.setattr(seed, "SessionLocal", db.SessionLocal)
    config = db.alembic_config()
    with db.engine.begin() as connection:
        config.attributes["connection"] = connection
        command.stamp(config, "head")

    _create_custom_records()

    exit_code = reset_demo_data.main(["--yes"])
    captured = capsys.readouterr().out

    assert exit_code == 0
    assert "Очищення бази даних:" in captured
    assert "Кількість рядків у таблицях:" in captured

    session = db.SessionLocal()
    try:
        assert session.get(User, "user_99") is None
        assert session.get(Game, "game_99") is None
        assert session.query(Room).count() == 5
        assert session.query(User).count() == 15
        assert session.query(Token).count() == 3
        assert session.query(Game).count() == 10
        assert session.query(RoomBlock).count() == 1
        assert session.query(Notification).count() == 2
        assert session.query(LoginFailure).count() == 0
        alembic_rows = session.execute(text("SELECT version_num FROM alembic_version")).fetchall()
        assert len(alembic_rows) == 1
    finally:
        session.close()
