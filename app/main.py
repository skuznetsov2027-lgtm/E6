import logging
from collections.abc import Awaitable, Callable
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError
from starlette.middleware.base import BaseHTTPMiddleware
from fastapi import FastAPI, Request, Response, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from uvicorn.middleware.proxy_headers import ProxyHeadersMiddleware

from app.api.v1.routers import auth, projects, tasks, users
from app.core.config import settings
from app.core.exceptions import (
    sqlalchemy_exception_handler,
    unhandled_exception_handler,
    register_exception_handlers,
)

logger = logging.getLogger(__name__)

MAX_JSON_BODY_SIZE = 1 * 1024 * 1024

async def sqlalchemy_exception_handler(
    request: Request, exc: SQLAlchemyError
) -> JSONResponse:
    logger.exception(
        "Database error while processing %s %s",
        request.method,
        request.url.path,
    )
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={
            "type": "about:blank",
            "title": "Database Error",
            "status": 500,
            "detail": "Помилка обробки даних на сервері",
        },
    )

async def unhandled_exception_handler(
    request: Request, exc: Exception
) -> JSONResponse:
    logger.exception(
        "Unhandled exception while processing %s %s",
        request.method,
        request.url.path,
    )
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={
            "type": "about:blank",
            "title": "Internal Server Error",
            "status": 500,
            "detail": "Внутрішня помилка сервера",
        },
    )

def register_exception_handlers(app: FastAPI) -> None:
    # Тут залишаються ваші існуючі app.add_exception_handler(...) з попередніх етапів
    app.add_exception_handler(SQLAlchemyError, sqlalchemy_exception_handler)
    app.add_exception_handler(Exception, unhandled_exception_handler)

class LimitRequestSizeMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        # Для завантаження вкладень діє власний ліміт 5 МБ у роутері tasks.py
        if not request.url.path.endswith("/attachment"):
            content_length = request.headers.get("content-length")
            if content_length:
                try:
                    if int(content_length) > MAX_JSON_BODY_SIZE:
                        return JSONResponse(
                            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                            content={"detail": "Розмір тіла запиту перевищує 1 МБ"},
                        )
                except ValueError:
                    return JSONResponse(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        content={"detail": "Некоректний заголовок Content-Length"},
                    )
        return await call_next(request)


app = FastAPI(title="Task Tracker API")

# 1. Middleware обмеження розміру запитів
app.add_middleware(LimitRequestSizeMiddleware)

# 2. Безпечна обробка помилок без витоку внутрішніх деталей
app.add_exception_handler(SQLAlchemyError, sqlalchemy_exception_handler)
app.add_exception_handler(Exception, unhandled_exception_handler)

# 3. Підключення роутерів (як у вашому поточному main.py)
app.include_router(auth.router, prefix="/api/v1")
app.include_router(users.router, prefix="/api/v1")
app.include_router(projects.router, prefix="/api/v1")
app.include_router(tasks.router, prefix="/api/v1")

app = FastAPI(
    title="Task Tracker API",
    description="API для управління проєктами, завданнями та вкладеннями.",
    version="1.0.0",
    docs_url=None if settings.is_prod else "/docs",
    redoc_url=None if settings.is_prod else "/redoc",
    openapi_url=None if settings.is_prod else "/openapi.json",
    openapi_tags=[
        {"name": "Auth", "description": "Реєстрація, вхід, оновлення токенів та вихід"},
        {"name": "Users", "description": "Управління користувачами"},
        {"name": "Projects", "description": "Операції з проєктами"},
        {"name": "Tasks", "description": "Управління завданнями та файлами"},
        {"name": "Health", "description": "Перевірка стану сервісу"},
    ],
)

# 1. Розпізнавання HTTPS-заголовків від reverse-proxy (Nginx/Caddy)
app.add_middleware(ProxyHeadersMiddleware, trusted_hosts="*")

# 2. Захист від підміни заголовка Host (один раз, із підтримкою тестового хоста)
app.add_middleware(
    TrustedHostMiddleware,
    allowed_hosts=[*settings.ALLOWED_HOSTS, "localhost", "127.0.0.1", "test", "testserver"],
)

# 3. Політика CORS для клієнтського застосунку
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)


# 4. Заголовки безпеки (захист від XSS, MIME-sniffing, Clickjacking, HSTS)
@app.middleware("http")
async def add_security_headers(
    request: Request, call_next: Callable[[Request], Awaitable[Response]]
) -> Response:
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Permissions-Policy"] = "geolocation=(), microphone=(), camera=()"

    # Для Swagger UI у dev-режимі потрібні стилі/скрипти, для API у prod — суворий CSP
    if settings.is_prod:
        response.headers["Content-Security-Policy"] = (
            "default-src 'none'; frame-ancestors 'none'"
        )
        response.headers["Strict-Transport-Security"] = (
            "max-age=31536000; includeSubDomains; preload"
        )
    return response


# Реєстрація єдиного формату помилок (RFC 7807)
register_exception_handlers(app)

# Підключення роутерів
app.include_router(auth.router, prefix="/api/v1")
app.include_router(users.router, prefix="/api/v1")
app.include_router(projects.router, prefix="/api/v1")
app.include_router(tasks.router, prefix="/api/v1")


@app.get("/health", tags=["Health"], summary="Перевірка працездатності API")
async def health_check() -> dict[str, str]:
    return {"status": "ok"}