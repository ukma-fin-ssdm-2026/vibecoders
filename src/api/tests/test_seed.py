import asyncio
from datetime import timedelta

import pytest
from alembic import command

import db
import main
import seed
from models import Enrollment, Game, Notification, Room, RoomBlock, Token, User


@pytest.mark.technical
def test_seed_restores_missing_entities_without_overwriting_existing_data(monkeypatch):
    monkeypatch.setattr(seed, "SessionLocal", db.SessionLocal)
    config = db.alembic_config()
    with db.engine.begin() as connection:
        config.attributes["connection"] = connection
        command.stamp(config, "head")

    session = db.SessionLocal()
    try:
        for model in (Enrollment, Game, Notification, RoomBlock, Token, User, Room):
            session.query(model).delete()
        session.commit()
    finally:
        session.close()

    seed.seed_db()
    session = db.SessionLocal()
    try:
        session.get(User, "user_1").name = "Ім'я, встановлене адміністратором"
        # Ігри й блокування в room_3 посилаються на кімнату (FK), тому спершу видаляємо їх.
        session.query(Enrollment).filter(
            Enrollment.game_id.in_(session.query(Game.id).filter(Game.room_id == "room_3"))
        ).delete(synchronize_session=False)
        session.query(Game).filter(Game.room_id == "room_3").delete(synchronize_session=False)
        session.query(RoomBlock).filter(RoomBlock.room_id == "room_3").delete()
        session.query(Room).filter(Room.id == "room_3").delete()
        session.query(Game).filter(Game.id == "game_2").delete()
        session.query(Token).filter(Token.id == "owner-token").delete()
        session.query(User).filter(User.id == "user_3").delete()
        session.commit()
    finally:
        session.close()

    seed.seed_db()
    seed.seed_db()

    session = db.SessionLocal()
    try:
        assert session.query(Room).count() == 3 + len(seed.EXTRA_ROOMS)
        assert session.query(User).count() == 3 + len(seed.EXTRA_USERS)
        assert session.query(Token).count() == 3
        assert session.query(Game).count() == 2 + len(seed.EXTRA_GAMES)
        assert session.query(Enrollment).count() == 1 + sum(len(game[8]) for game in seed.EXTRA_GAMES)
        assert session.query(RoomBlock).count() == len(seed.EXTRA_ROOM_BLOCKS)
        assert session.query(Notification).count() == len(seed.EXTRA_NOTIFICATIONS)
        assert session.get(User, "user_1").name == "Ім'я, встановлене адміністратором"
        assert session.get(Room, "room_3") is not None
        assert session.get(Game, "game_2") is not None
        assert session.get(Token, "owner-token").user_id == "user_3"
    finally:
        session.close()


@pytest.mark.technical
def test_application_lifespan_runs_database_seed(monkeypatch):
    calls = []
    monkeypatch.setattr(main, "seed_db", lambda: calls.append("seeded"))
    monkeypatch.setattr(main, "save_openapi_spec", lambda app: None)

    async def run_lifespan():
        async with main.app.router.lifespan_context(main.app):
            pass

    asyncio.run(run_lifespan())

    assert calls == ["seeded"]


@pytest.mark.technical
def test_seed_extra_data_is_consistent_and_works_with_manually_registered_users(monkeypatch):
    monkeypatch.setattr(seed, "SessionLocal", db.SessionLocal)
    session = db.SessionLocal()
    try:
        # Користувач, зареєстрований вручну, займає перший вільний id: seed не має його чіпати.
        session.add(User(id="user_4", email="manual@club.test", password_hash="x", name="Вручну", role="player"))
        session.commit()
    finally:
        session.close()

    seed.seed_db()
    seed.seed_db()

    session = db.SessionLocal()
    try:
        assert session.get(User, "user_4").email == "manual@club.test"
        assert session.query(User).count() == 3 + 1 + len(seed.EXTRA_USERS)
        capacities = {room.id: room.capacity for room in session.query(Room)}
        games = session.query(Game).all()
        for game in games:
            assert game.max_players <= capacities[game.room_id]
            enrolled = session.query(Enrollment).filter(Enrollment.game_id == game.id).count()
            assert enrolled <= game.max_players
        for first in games:
            for second in games:
                if first.id >= second.id:
                    continue
                overlap = first.starts_at < second.starts_at + timedelta(
                    minutes=second.duration_minutes
                ) and second.starts_at < first.starts_at + timedelta(minutes=first.duration_minutes)
                if overlap:
                    assert first.room_id != second.room_id
                    assert first.master_id != second.master_id
        blocked = session.query(User).filter(User.email == "blocked@club.test").one()
        assert blocked.is_blocked is True
    finally:
        session.close()
