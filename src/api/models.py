from datetime import datetime
from typing import Optional

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, LargeBinary, String, Text
from sqlalchemy.dialects import mysql
from sqlalchemy.orm import Mapped, mapped_column, relationship
from db import Base

# MySQL вимагає довжину для VARCHAR і ключів. Значення не менші за межі валідації в schemas.py.
ID_LENGTH = 36  # user_N, room_N, game_N
TOKEN_LENGTH = 64  # secrets.token_urlsafe(32) дає 43 символи
SHORT_TEXT_LENGTH = 255
ROLE_LENGTH = 32
CONTACTS_LENGTH = 500
URL_LENGTH = 2048

# MySQL за замовчуванням порівнює текст без урахування регістру й акцентів: "user_²" збігся б із "user_2",
# а токен "AbC" із "abc". Для ідентифікаторів і токенів потрібне бінарне порівняння (SQLite чутливий до регістру).
ID_TYPE = String(ID_LENGTH).with_variant(String(ID_LENGTH, collation="utf8mb4_bin"), "mysql")
# MySQL DATETIME без fsp відкидає мікросекунди, а SQLite їх зберігає: однакова точність на обох СУБД.
DATETIME_TYPE = DateTime().with_variant(mysql.DATETIME(fsp=6), "mysql")
TOKEN_TYPE = String(TOKEN_LENGTH).with_variant(String(TOKEN_LENGTH, collation="utf8mb4_bin"), "mysql")


class User(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(ID_TYPE, primary_key=True)
    email: Mapped[str] = mapped_column(String(SHORT_TEXT_LENGTH), unique=True, index=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String(SHORT_TEXT_LENGTH), nullable=False)
    name: Mapped[str] = mapped_column(String(SHORT_TEXT_LENGTH), nullable=False)
    role: Mapped[str] = mapped_column(String(ROLE_LENGTH), nullable=False)
    contacts: Mapped[str] = mapped_column(String(CONTACTS_LENGTH), nullable=True)
    avatar_url: Mapped[str] = mapped_column(String(URL_LENGTH), nullable=True)
    avatar: Mapped[Optional[bytes]] = mapped_column(
        LargeBinary().with_variant(mysql.MEDIUMBLOB(), "mysql"), nullable=True
    )
    avatar_mime: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    is_blocked: Mapped[bool] = mapped_column(Boolean, default=False)
    failed_login_attempts: Mapped[int] = mapped_column(Integer, default=0)
    locked_until: Mapped[datetime] = mapped_column(DATETIME_TYPE, nullable=True)

    sessions = relationship("Token", back_populates="user", cascade="all, delete-orphan")
    games = relationship("Game", back_populates="master", cascade="all, delete-orphan")
    enrollments = relationship("Enrollment", back_populates="player", cascade="all, delete-orphan")
    notifications = relationship("Notification", back_populates="user", cascade="all, delete-orphan")


class Token(Base):
    __tablename__ = "tokens"

    id: Mapped[str] = mapped_column(TOKEN_TYPE, primary_key=True)
    user_id: Mapped[str] = mapped_column(ID_TYPE, ForeignKey("users.id"), nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DATETIME_TYPE, nullable=True)

    user = relationship("User", back_populates="sessions")


class Room(Base):
    __tablename__ = "rooms"

    id: Mapped[str] = mapped_column(ID_TYPE, primary_key=True)
    name: Mapped[str] = mapped_column(String(SHORT_TEXT_LENGTH), nullable=False)
    capacity: Mapped[int] = mapped_column(Integer, nullable=False)
    is_blocked: Mapped[bool] = mapped_column(Boolean, default=False)

    games = relationship("Game", back_populates="room", cascade="all, delete-orphan")
    blocks = relationship("RoomBlock", back_populates="room", cascade="all, delete-orphan")


class RoomBlock(Base):
    __tablename__ = "room_blocks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    room_id: Mapped[str] = mapped_column(ID_TYPE, ForeignKey("rooms.id"), nullable=False)
    starts_at: Mapped[datetime] = mapped_column(DATETIME_TYPE, nullable=False)
    ends_at: Mapped[datetime] = mapped_column(DATETIME_TYPE, nullable=False)

    room = relationship("Room", back_populates="blocks")


class Game(Base):
    __tablename__ = "games"

    id: Mapped[str] = mapped_column(ID_TYPE, primary_key=True)
    master_id: Mapped[str] = mapped_column(ID_TYPE, ForeignKey("users.id"), nullable=False)
    room_id: Mapped[str] = mapped_column(ID_TYPE, ForeignKey("rooms.id"), nullable=False)
    title: Mapped[str] = mapped_column(String(SHORT_TEXT_LENGTH), nullable=False)
    system: Mapped[str] = mapped_column(String(SHORT_TEXT_LENGTH), nullable=False)
    starts_at: Mapped[datetime] = mapped_column(DATETIME_TYPE, nullable=False)
    duration_minutes: Mapped[int] = mapped_column(Integer, nullable=False)
    max_players: Mapped[int] = mapped_column(Integer, nullable=False)

    master = relationship("User", back_populates="games")
    room = relationship("Room", back_populates="games")
    enrollments = relationship("Enrollment", back_populates="game", cascade="all, delete-orphan")


class Enrollment(Base):
    __tablename__ = "enrollments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    game_id: Mapped[str] = mapped_column(ID_TYPE, ForeignKey("games.id"), nullable=False)
    player_id: Mapped[str] = mapped_column(ID_TYPE, ForeignKey("users.id"), nullable=False)
    enrolled_at: Mapped[datetime] = mapped_column(DATETIME_TYPE, nullable=False)

    game = relationship("Game", back_populates="enrollments")
    player = relationship("User", back_populates="enrollments")


class Notification(Base):
    __tablename__ = "notifications"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[str] = mapped_column(ID_TYPE, ForeignKey("users.id"), nullable=False, index=True)
    # Без FK: сповіщення про скасовану гру має пережити видалення самої гри.
    game_id: Mapped[str] = mapped_column(ID_TYPE, nullable=True)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    is_read: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DATETIME_TYPE, nullable=False)

    user = relationship("User", back_populates="notifications")


class LoginFailure(Base):
    """Невдала спроба входу. Зберігається в БД (R-09), щоб лічильник пережив перезапуск і діяв між воркерами.
    Без FK: невдалі входи за невідомою поштою теж рахуються."""

    __tablename__ = "login_failures"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    email: Mapped[str] = mapped_column(String(SHORT_TEXT_LENGTH), nullable=False, index=True)
    failed_at: Mapped[datetime] = mapped_column(DATETIME_TYPE, nullable=False, index=True)
