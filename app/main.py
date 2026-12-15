from collections.abc import Awaitable, Callable

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from uvicorn.middleware.proxy_headers import ProxyHeadersMiddleware

from app.api.v1.routers import auth, projects, tasks, users
from app.core.config import settings
from app.core.exceptions import register_exception_handlers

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