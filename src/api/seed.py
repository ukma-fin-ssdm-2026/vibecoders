import os
from datetime import datetime, timedelta, timezone

from db import SessionLocal, init_db
from models import Enrollment, Game, Notification, Room, RoomBlock, Token, User
import store

# Додаткові демо-дані. Базові акаунти, кімнати room_1-3 і ігри game_1-2 лишаються без змін:
# на них спираються тести, README і документація. Нові сутності шукаються за природним ключем
# (пошта, назва гри), а не за id, тому seed не конфліктує з користувачами, зареєстрованими вручну.
EXTRA_PASSWORD = "demo-pass-1"  # nosec B105: публічний демо-пароль, як і в базових акаунтів

EXTRA_ROOMS = [
    ("room_4", "Зала «Цитадель»", 10),
    ("room_5", "Кімната «Гільдія»", 4),
]

# (пошта, ім'я, роль, заблокований)
EXTRA_USERS = [
    ("taras@club.test", "Тарас", "master", False),
    ("solomiya@club.test", "Соломія", "master", False),
    ("bohdan@club.test", "Богдан", "master", False),
    ("daryna@club.test", "Дарина", "player", False),
    ("maksym@club.test", "Максим", "player", False),
    ("sofiya@club.test", "Софія", "player", False),
    ("nazar@club.test", "Назар", "player", False),
    ("oksana@club.test", "Оксана", "player", False),
    ("yaroslav@club.test", "Ярослав", "player", False),
    ("khrystyna@club.test", "Христина", "player", False),
    ("vlad@club.test", "Влад", "player", False),
    ("blocked@club.test", "Віталій", "player", True),
]

# (назва, система, пошта майстра, кімната, днів від сьогодні, година UTC, хвилин, макс. гравців, гравці)
EXTRA_GAMES = [
    (
        "Тіні над Гільдією",
        "Pathfinder 2e",
        "taras@club.test",
        "room_4",
        2,
        17,
        240,
        6,
        ["daryna@club.test", "maksym@club.test", "sofiya@club.test", "nazar@club.test"],
    ),
    (
        "Остання станція",
        "Alien RPG",
        "solomiya@club.test",
        "room_2",
        3,
        16,
        180,
        4,
        ["daryna@club.test", "oksana@club.test", "yaroslav@club.test", "khrystyna@club.test"],
    ),
    (
        "Королівство попелу",
        "D&D 5e",
        "bohdan@club.test",
        "room_1",
        4,
        15,
        210,
        5,
        ["maksym@club.test", "vlad@club.test"],
    ),
    ("Нічний експрес", "Vampire: the Masquerade", "solomiya@club.test", "room_3", 5, 17, 180, 5, []),
    ("Пустка", "Savage Worlds", "taras@club.test", "room_5", 6, 14, 240, 4, ["nazar@club.test"]),
    (
        "Таємниця старого маєтку",
        "Call of Cthulhu",
        "bohdan@club.test",
        "room_4",
        7,
        17,
        180,
        8,
        ["sofiya@club.test", "oksana@club.test", "khrystyna@club.test"],
    ),
    (
        "Дракони Вітряної гори",
        "D&D 5e",
        "master@club.test",
        "room_1",
        9,
        16,
        180,
        5,
        ["player@club.test", "yaroslav@club.test"],
    ),
    (
        "Кіберпростір",
        "Cyberpunk RED",
        "taras@club.test",
        "room_2",
        10,
        17,
        240,
        6,
        ["player@club.test", "daryna@club.test", "vlad@club.test"],
    ),
]

# Технічне блокування кімнати в майбутньому (без ігор у цей час): (кімната, днів від сьогодні, година UTC, годин)
EXTRA_ROOM_BLOCKS = [("room_3", 14, 10, 10)]

# Сповіщення для демо-гравця player@club.test: (повідомлення, прочитане, днів тому)
EXTRA_NOTIFICATIONS = [
    ("Гру «Нічний експрес» перенесено на іншу дату, перевірте календар", True, 3),
    ("Гру «Вечір настолок» скасовано", False, 1),
]


def _next_user_number(db) -> int:
    numbers = []
    for (user_id,) in db.query(User.id).all():
        number = store._numeric_id_suffix(user_id, "user_")
        if number is not None:
            numbers.append(number)
    return max(numbers, default=0) + 1


def _next_game_number(db) -> int:
    numbers = []
    for (game_id,) in db.query(Game.id).all():
        number = store._numeric_id_suffix(game_id, "game_")
        if number is not None:
            numbers.append(number)
    return max(numbers, default=0) + 1


def _seed_extra(db, now: datetime) -> None:
    for room_id, name, capacity in EXTRA_ROOMS:
        if db.get(Room, room_id) is None:
            db.add(Room(id=room_id, name=name, capacity=capacity, is_blocked=False))

    password_hash = None
    user_ids = {}
    for email, name, role, blocked in EXTRA_USERS:
        existing = db.query(User).filter(User.email == email).first()
        if existing is not None:
            user_ids[email] = existing.id
            continue
        if password_hash is None:
            password_hash = store.hash_password(EXTRA_PASSWORD)
        user_id = f"user_{_next_user_number(db)}"
        db.add(User(id=user_id, email=email, password_hash=password_hash, name=name, role=role, is_blocked=blocked))
        db.flush()
        user_ids[email] = user_id
    for email in ("master@club.test", "player@club.test"):
        user = db.query(User).filter(User.email == email).first()
        if user is not None:
            user_ids[email] = user.id

    for title, system, master_email, room_id, day, hour, minutes, max_players, players in EXTRA_GAMES:
        master_id = user_ids.get(master_email)
        if master_id is None or db.get(Room, room_id) is None:
            continue
        game = db.query(Game).filter(Game.title == title, Game.master_id == master_id).first()
        if game is None:
            starts_at = (now + timedelta(days=day)).replace(hour=hour, minute=0, second=0, microsecond=0)
            game = Game(
                id=f"game_{_next_game_number(db)}",
                master_id=master_id,
                room_id=room_id,
                title=title,
                system=system,
                starts_at=starts_at,
                duration_minutes=minutes,
                max_players=max_players,
            )
            db.add(game)
            db.flush()
        for offset, email in enumerate(players):
            player_id = user_ids.get(email)
            if player_id is None:
                continue
            already = db.query(Enrollment.id).filter(Enrollment.game_id == game.id, Enrollment.player_id == player_id)
            if already.first() is None:
                db.add(Enrollment(game_id=game.id, player_id=player_id, enrolled_at=now - timedelta(hours=offset + 1)))

    for room_id, day, hour, hours in EXTRA_ROOM_BLOCKS:
        if db.get(Room, room_id) is None:
            continue
        starts_at = (now + timedelta(days=day)).replace(hour=hour, minute=0, second=0, microsecond=0)
        exists = db.query(RoomBlock.id).filter(RoomBlock.room_id == room_id, RoomBlock.starts_at == starts_at)
        if exists.first() is None:
            db.add(RoomBlock(room_id=room_id, starts_at=starts_at, ends_at=starts_at + timedelta(hours=hours)))

    player_id = user_ids.get("player@club.test")
    if player_id is not None:
        for message, is_read, days_ago in EXTRA_NOTIFICATIONS:
            exists = db.query(Notification.id).filter(
                Notification.user_id == player_id, Notification.message == message
            )
            if exists.first() is None:
                db.add(
                    Notification(
                        user_id=player_id,
                        game_id=None,
                        message=message,
                        is_read=is_read,
                        created_at=now - timedelta(days=days_ago),
                    )
                )


def seed_db() -> None:
    init_db()
    db = SessionLocal()
    try:
        rooms = [
            Room(id="room_1", name="Зала «Дракон»", capacity=8, is_blocked=False),
            Room(id="room_2", name="Зала «Лабіринт»", capacity=6, is_blocked=False),
            Room(id="room_3", name="Кімната «Таверна»", capacity=5, is_blocked=False),
        ]
        for room in rooms:
            if db.get(Room, room.id) is None:
                db.add(room)

        users = [
            User(
                id="user_1",
                email="master@club.test",
                password_hash=store.hash_password("master-pass-1"),
                name="Андрій",
                role="master",
            ),
            User(
                id="user_2",
                email="player@club.test",
                password_hash=store.hash_password("player-pass-1"),
                name="Марія",
                role="player",
            ),
            User(
                id="user_3",
                email="owner@club.test",
                password_hash=store.hash_password("owner-pass-1"),
                name="Олена",
                role="owner",
            ),
        ]
        for user in users:
            if db.get(User, user.id) is None:
                existing_email = db.query(User.id).filter(User.email == user.email).first()
                if existing_email is not None:
                    raise ValueError(f"Демо-пошта {user.email} вже прив'язана до іншого користувача")
                db.add(user)

        tokens = [
            (os.getenv("MASTER_TOKEN", "master-token"), "user_1"),
            (os.getenv("PLAYER_TOKEN", "player-token"), "user_2"),
            (os.getenv("OWNER_TOKEN", "owner-token"), "user_3"),
        ]
        for token_id, user_id in tokens:
            existing_token = db.get(Token, token_id)
            if existing_token is None:
                db.add(Token(id=token_id, user_id=user_id))
            elif existing_token.user_id != user_id:
                raise ValueError(f"Токен {token_id} вже прив'язаний до іншого користувача")

        now = datetime.now(timezone.utc)
        games = [
            Game(
                id="game_1",
                master_id="user_1",
                room_id="room_1",
                title="Прокляття Страда",
                system="D&D 5e",
                starts_at=now + timedelta(hours=2),
                duration_minutes=180,
                max_players=5,
            ),
            Game(
                id="game_2",
                master_id="user_1",
                room_id="room_2",
                title="Поклик Ктулху: Маскарад",
                system="Call of Cthulhu",
                starts_at=now + timedelta(days=1, hours=1),
                duration_minutes=240,
                max_players=4,
            ),
        ]
        for game in games:
            if db.get(Game, game.id) is None:
                db.add(game)

        if (
            db.query(Enrollment.id).filter(Enrollment.game_id == "game_1", Enrollment.player_id == "user_2").first()
            is None
        ):
            db.add(
                Enrollment(
                    game_id="game_1",
                    player_id="user_2",
                    enrolled_at=now,
                )
            )

        db.flush()
        _seed_extra(db, now)

        db.commit()
        print("Базу даних успішно засіяно демо-даними.")
    finally:
        db.close()
