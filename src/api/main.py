import logging
import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.routing import APIRoute
from fastapi.staticfiles import StaticFiles

from seed import seed_db
from errors import register_error_handlers
from routes.auth import router as auth_router
from routes.games import router as games_router
from routes.health import router as health_router
from routes.notifications import router as notifications_router
from routes.rooms import router as rooms_router
from routes.users import router as users_router
from spec import install_openapi, save_openapi_spec

logger = logging.getLogger("api.main")

host = os.getenv("API_HOST", "127.0.0.1")
# Swagger UI на GitHub Pages виконує запити з іншого домену, тому його origin дозволено явно.
CORS_ORIGINS = [
    origin.strip()
    for origin in os.getenv("API_CORS_ORIGINS", "https://ukma-fin-ssdm-2026.github.io").split(",")
    if origin.strip()
]
WEB_DIR = Path(__file__).resolve().parent / "web"


def operation_id(route: APIRoute) -> str:
    return route.name


@asynccontextmanager
async def lifespan(app: FastAPI):
    seed_db()
    try:
        save_openapi_spec(app)
    except OSError as exc:
        logger.warning("OpenAPI specification was not saved, API starts without it: %s", exc)
    yield


app = FastAPI(
    title="NRI Organizer API",
    description=(
        "REST API організатора настільних рольових ігор: ігри, гравці та кімнати клубу. "
        "Дані зберігаються у SQLite. Для захищених операцій натисніть Authorize "
        "і введіть демо-токен: master-token, player-token або owner-token."
    ),
    version="1.0.0",
    docs_url="/api-docs",
    redoc_url="/redoc",
    # Змінено сервери для коректної роботи Swagger на Render
    servers=[
        {"url": "https://vibecoders-api.onrender.com", "description": "Продакшн сервер"},
        {"url": "http://localhost:3000", "description": "Локальний сервер"},
    ],
    openapi_tags=[
        {"name": "Auth", "description": "Вхід у систему"},
        {"name": "Games", "description": "Ігрові сесії та запис гравців"},
        {"name": "Rooms", "description": "Кімнати клубу"},
        {"name": "Users", "description": "Керування акаунтами користувачів"},
        {"name": "Notifications", "description": "Сповіщення поточного користувача"},
    ],
    generate_unique_id_function=operation_id,
    lifespan=lifespan,
)

register_error_handlers(app)
install_openapi(app)

# Токен передається в заголовку Authorization, cookie не використовуються, тому credentials вимкнено.
app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
    expose_headers=["Retry-After", "Location"],
)

app.include_router(auth_router)
app.include_router(games_router)
app.include_router(rooms_router)
app.include_router(notifications_router)
app.include_router(users_router)
app.include_router(health_router)

app.mount("/app", StaticFiles(directory=str(WEB_DIR), html=True), name="web")

if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host=os.getenv("API_HOST", "127.0.0.1"), port=3000)
