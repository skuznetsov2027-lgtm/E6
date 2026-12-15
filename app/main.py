from fastapi import FastAPI

from app.api.v1.routers import auth, projects, tasks, users
from app.core.exceptions import register_exception_handlers

app = FastAPI(
    title="Task Tracker API",
    description="API для управління проєктами, завданнями та вкладеннями.",
    version="1.0.0",
    openapi_tags=[
        {"name": "Auth", "description": "Реєстрація, вхід, оновлення токенів та вихід"},
        {"name": "Users", "description": "Управління користувачами"},
        {"name": "Projects", "description": "Операції з проєктами"},
        {"name": "Tasks", "description": "Управління завданнями та файлами"},
        {"name": "Health", "description": "Перевірка стану сервісу"},
    ],
)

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