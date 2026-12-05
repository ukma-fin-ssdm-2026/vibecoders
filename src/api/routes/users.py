from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, File, Path, Query, Response, UploadFile

from errors import ApiError, error_docs
from models import Enrollment as EnrollmentModel, Game as GameModel, User as UserModel
from schemas import (
    Pagination,
    UserBlockPatch,
    UserDetails,
    UserGameHistory,
    UserListResponse,
    UserProfilePatch,
    UserRole,
    UserStatus,
)
from security import CurrentUser, require_roles
import store
from store import set_user_blocked

router = APIRouter(prefix="/api/v1/users", tags=["Users"])
MAX_AVATAR_SIZE = 1024 * 1024


def avatar_mime_type(content: bytes) -> Optional[str]:
    if content.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if content.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if len(content) >= 12 and content[:4] == b"RIFF" and content[8:12] == b"WEBP":
        return "image/webp"
    return None


def as_utc(value: datetime) -> datetime:
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value


def user_details(db, target: UserModel) -> UserDetails:
    history = (
        db.query(EnrollmentModel, GameModel)
        .join(GameModel, EnrollmentModel.game_id == GameModel.id)
        .filter(EnrollmentModel.player_id == target.id)
        .order_by(GameModel.starts_at, GameModel.id)
        .all()
    )
    return UserDetails(
        id=target.id,
        name=target.name,
        role=target.role,
        is_blocked=target.is_blocked,
        email=target.email,
        contacts=target.contacts,
        avatar_url=target.avatar_url,
        game_history=[
            UserGameHistory(
                game_id=game.id,
                title=game.title,
                starts_at=as_utc(game.starts_at),
                enrolled_at=as_utc(enrollment.enrolled_at),
            )
            for enrollment, game in history
        ],
    )


@router.get(
    "",
    response_model=UserListResponse,
    summary="Отримати список користувачів",
    description="Повертає список користувачів із пагінацією. Доступно лише власнику клубу.",
    responses=error_docs(400, 401, 403),
)
def list_users(
    user: CurrentUser,
    limit: int = Query(20, ge=1, le=100, description="Максимальна кількість користувачів у відповіді"),
    offset: int = Query(0, ge=0, description="Скільки користувачів пропустити"),
):
    require_roles(user, UserRole.owner)
    db = store.SessionLocal()
    try:
        query = db.query(UserModel).order_by(UserModel.id)
        total = query.count()
        users = query.offset(offset).limit(limit).all()
        return UserListResponse(
            items=[
                UserStatus(id=item.id, name=item.name, role=item.role, is_blocked=item.is_blocked) for item in users
            ],
            pagination=Pagination(
                limit=limit,
                offset=offset,
                total=total,
                has_more=offset + limit < total,
            ),
        )
    finally:
        db.close()


@router.get(
    "/me",
    response_model=UserDetails,
    summary="Отримати власний профіль",
    description="Повертає профіль поточного користувача, включно з контактами, аватаром та історією записів.",
    responses=error_docs(401, 403, 404),
)
def get_my_profile(user: CurrentUser):
    db = store.SessionLocal()
    try:
        target = db.query(UserModel).filter(UserModel.id == user.id).first()
        if target is None:
            raise ApiError(404, "USER_NOT_FOUND", "Профіль користувача не знайдено")
        return user_details(db, target)
    finally:
        db.close()


@router.patch(
    "/me",
    response_model=UserDetails,
    summary="Оновити власний профіль",
    description=(
        "Поточний користувач може змінити ім'я, контакти та URL аватара. "
        "Передане null очищує контакти або аватар; ім'я не може бути порожнім."
    ),
    responses=error_docs(400, 401, 403, 404),
)
def patch_my_profile(payload: UserProfilePatch, user: CurrentUser):
    changes = payload.model_dump(exclude_unset=True)
    if not changes:
        raise ApiError(400, "VALIDATION_ERROR", "Передайте хоча б одне поле для оновлення")
    if "name" in changes and changes["name"] is None:
        raise ApiError(400, "VALIDATION_ERROR", "Ім'я не може бути null")

    db = store.SessionLocal()
    try:
        target = db.query(UserModel).filter(UserModel.id == user.id).first()
        if target is None:
            raise ApiError(404, "USER_NOT_FOUND", "Профіль користувача не знайдено")
        for field, value in changes.items():
            setattr(target, field, value)
        db.commit()
        db.refresh(target)
        store.USERS.invalidate(user.id)
        return user_details(db, target)
    finally:
        db.close()


@router.post(
    "/me/avatar",
    status_code=204,
    summary="Завантажити власний аватар",
    description="Приймає PNG, JPEG або WebP до 1 МБ; формат визначається за сигнатурою файлу.",
    responses=error_docs(400, 401, 403, 404, 413, 415),
)
def upload_my_avatar(user: CurrentUser, file: UploadFile = File(...)):
    content = file.file.read(MAX_AVATAR_SIZE + 1)
    if len(content) > MAX_AVATAR_SIZE:
        raise ApiError(413, "PAYLOAD_TOO_LARGE", "Розмір аватара не може перевищувати 1 МБ")
    mime_type = avatar_mime_type(content)
    if mime_type is None:
        raise ApiError(415, "UNSUPPORTED_MEDIA_TYPE", "Підтримуються лише PNG, JPEG і WebP")

    db = store.SessionLocal()
    try:
        target = db.query(UserModel).filter(UserModel.id == user.id).first()
        if target is None:
            raise ApiError(404, "USER_NOT_FOUND", "Профіль користувача не знайдено")
        target.avatar = content
        target.avatar_mime = mime_type
        db.commit()
        store.USERS.invalidate(user.id)
        return Response(status_code=204)
    finally:
        db.close()


@router.get(
    "/{user_id}/avatar",
    response_class=Response,
    summary="Отримати аватар користувача",
    description="Аватар доступний лише самому користувачу або власнику клубу.",
    responses={
        **error_docs(400, 401, 403, 404),
        200: {
            "description": "Вміст аватара з MIME-типом image/png, image/jpeg або image/webp.",
            "content": {
                "image/png": {"schema": {"type": "string", "format": "binary"}},
                "image/jpeg": {"schema": {"type": "string", "format": "binary"}},
                "image/webp": {"schema": {"type": "string", "format": "binary"}},
            },
            "headers": {
                "X-Content-Type-Options": {"schema": {"type": "string"}},
                "Cache-Control": {"schema": {"type": "string"}},
            },
        },
    },
)
def get_user_avatar(
    user: CurrentUser,
    user_id: str = Path(..., pattern=r"^user_\d+$", description="Ідентифікатор користувача"),
):
    if user.role != UserRole.owner and user.id != user_id:
        raise ApiError(403, "FORBIDDEN", "Переглядати аватар може лише власник клубу або сам користувач")
    db = store.SessionLocal()
    try:
        target = db.query(UserModel).filter(UserModel.id == user_id).first()
        if target is None:
            raise ApiError(404, "USER_NOT_FOUND", f"Користувача {user_id} не знайдено")
        if target.avatar is None or target.avatar_mime is None:
            raise ApiError(404, "AVATAR_NOT_FOUND", "Аватар користувача не знайдено")
        return Response(
            content=target.avatar,
            media_type=target.avatar_mime,
            headers={"X-Content-Type-Options": "nosniff", "Cache-Control": "private"},
        )
    finally:
        db.close()


@router.delete(
    "/me/avatar",
    status_code=204,
    summary="Видалити власний аватар",
    description="Видаляє аватар поточного користувача; якщо його немає, повертає 404.",
    responses=error_docs(401, 403, 404),
)
def delete_my_avatar(user: CurrentUser):
    db = store.SessionLocal()
    try:
        target = db.query(UserModel).filter(UserModel.id == user.id).first()
        if target is None:
            raise ApiError(404, "USER_NOT_FOUND", "Профіль користувача не знайдено")
        if target.avatar is None or target.avatar_mime is None:
            raise ApiError(404, "AVATAR_NOT_FOUND", "Аватар користувача не знайдено")
        target.avatar = None
        target.avatar_mime = None
        db.commit()
        store.USERS.invalidate(user.id)
        return Response(status_code=204)
    finally:
        db.close()


@router.get(
    "/{user_id}",
    response_model=UserDetails,
    summary="Отримати профіль користувача",
    description=(
        "Профіль із контактами, аватаром та історією записів доступний лише самому користувачу "
        "або власнику клубу. Власник може переглядати й заблоковані профілі."
    ),
    responses=error_docs(400, 401, 403, 404),
)
def get_user(
    user: CurrentUser,
    user_id: str = Path(..., pattern=r"^user_\d+$", description="Ідентифікатор користувача"),
):
    is_owner = user.role == UserRole.owner
    if not is_owner and user.id != user_id:
        raise ApiError(403, "FORBIDDEN", "Переглядати персональні дані може лише власник клубу або сам користувач")
    db = store.SessionLocal()
    try:
        target = db.query(UserModel).filter(UserModel.id == user_id).first()
        if target is None:
            raise ApiError(404, "USER_NOT_FOUND", f"Користувача {user_id} не знайдено")
        return user_details(db, target)
    finally:
        db.close()


@router.patch(
    "/{user_id}",
    response_model=UserStatus,
    summary="Заблокувати або розблокувати акаунт",
    description=(
        "Доступно лише власнику клубу. Блокування забороняє вхід і захищені запити, "
        "а також анулює активні токени користувача."
    ),
    responses=error_docs(400, 401, 403, 404, 409),
)
def patch_user(
    payload: UserBlockPatch,
    user: CurrentUser,
    user_id: str = Path(..., pattern=r"^user_\d+$", description="Ідентифікатор користувача"),
):
    require_roles(user, UserRole.owner)
    if user.id == user_id and payload.is_blocked:
        raise ApiError(409, "CANNOT_BLOCK_SELF", "Власник не може заблокувати власний акаунт")
    updated = set_user_blocked(user_id, payload.is_blocked)
    if updated is None:
        raise ApiError(404, "USER_NOT_FOUND", f"Користувача {user_id} не знайдено")
    public_user, is_blocked = updated
    return UserStatus(
        id=public_user.id,
        name=public_user.name,
        role=public_user.role,
        is_blocked=is_blocked,
    )
