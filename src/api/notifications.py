"""Сповіщення гравців про скасування гри (FR-011)."""

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Iterable, List, Optional

from pydantic import BaseModel
from sqlalchemy.orm import Session

import db
from models import (
    Enrollment as EnrollmentModel,
    Game as GameModel,
    Notification as NotificationModel,
    User as UserModel,
)
from schemas import Player


@dataclass(frozen=True)
class CancellationNotice:
    game_title: str
    starts_at: datetime
    recipient_user_ids: tuple[str, ...]
    recipient_emails: tuple[str, ...]


class Notification(BaseModel):
    user_id: str
    game_id: Optional[str] = None
    message: str
    created_at: datetime
    id: Optional[int] = None
    is_read: bool = False


def _to_schema(row: NotificationModel) -> Notification:
    return Notification(
        id=row.id,
        user_id=row.user_id,
        game_id=row.game_id,
        message=row.message,
        created_at=row.created_at.replace(tzinfo=timezone.utc),
        is_read=bool(row.is_read),
    )


def build_cancellation_notice(session: Session, game: GameModel) -> CancellationNotice:
    players = (
        session.query(UserModel.id, UserModel.email)
        .join(EnrollmentModel, EnrollmentModel.player_id == UserModel.id)
        .filter(EnrollmentModel.game_id == game.id)
        .order_by(EnrollmentModel.id)
        .all()
    )
    return CancellationNotice(
        game_title=game.title,
        starts_at=game.starts_at,
        recipient_user_ids=tuple(player_id for player_id, _ in players),
        recipient_emails=tuple(email for _, email in players),
    )


def build_cancellation_rows(
    game_id: str, game_title: str, user_ids: Iterable[str], created_at: Optional[datetime] = None
) -> List[NotificationModel]:
    moment = created_at or datetime.now(timezone.utc).replace(tzinfo=None)
    return [
        NotificationModel(
            user_id=user_id,
            game_id=game_id,
            message=f"Гру «{game_title}» скасовано",
            created_at=moment,
            is_read=False,
        )
        for user_id in user_ids
    ]


def notify_game_cancelled(game_id: str, game_title: str, players: List[Player]) -> List[Notification]:
    """Створює по одному сповіщенню для кожного записаного гравця (в одній транзакції) і повертає їх."""
    if not players:
        return []
    with db.session_scope() as session:
        rows = build_cancellation_rows(game_id, game_title, [player.user_id for player in players])
        session.add_all(rows)
        session.flush()
        return [_to_schema(row) for row in rows]


def list_user_notifications(
    user_id: Optional[str] = None,
    unread_only: bool = False,
    limit: Optional[int] = None,
    offset: int = 0,
) -> List[Notification]:
    """Сповіщення користувача (або всі, якщо user_id не задано): спершу найновіші."""
    with db.session_scope() as session:
        query = session.query(NotificationModel)
        if user_id is not None:
            query = query.filter(NotificationModel.user_id == user_id)
        if unread_only:
            query = query.filter(NotificationModel.is_read.is_(False))
        query = query.order_by(NotificationModel.created_at.desc(), NotificationModel.id.desc()).offset(offset)
        if limit is not None:
            query = query.limit(limit)
        return [_to_schema(row) for row in query.all()]


def mark_notification_read(user_id: str, notification_id: int) -> Optional[Notification]:
    """Позначає сповіщення прочитаним. None, якщо його немає або воно належить іншому користувачу."""
    with db.session_scope() as session:
        row = (
            session.query(NotificationModel)
            .filter(NotificationModel.id == notification_id, NotificationModel.user_id == user_id)
            .first()
        )
        if row is None:
            return None
        row.is_read = True
        session.flush()
        return _to_schema(row)
