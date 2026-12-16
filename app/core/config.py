import os
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

ENV = os.getenv("APP_ENV", "dev")

class Settings(BaseSettings):
    OAUTH_CLIENT_ID: str = "dummy-client-id"
    OAUTH_CLIENT_SECRET: str = "dummy-client-secret"
    OAUTH_REDIRECT_URI: str = "http://localhost:8000/api/v1/auth/oauth/callback"
    APP_ENV: str = ENV
    DATABASE_URL: str = "sqlite+aiosqlite:///./task_tracker.db"
    UPLOAD_DIR: Path = Path("uploads")
    MAX_FILE_SIZE: int = 5 * 1024 * 1024
    ALLOWED_MIME_TYPES: list[str] = [
        "image/jpeg",
        "image/png",
        "image/gif",
        "application/pdf",
        "text/plain",
    ]

    # Зовнішнє API свят
    EXTERNAL_API_URL: str = "https://date.nager.at/api/v3"
    HTTP_TIMEOUT: float = 5.0
    CACHE_TTL: int = 3600

    # Налаштування JWT
    SECRET_KEY: str = "CHANGE_ME_TO_A_STRONG_RANDOM_SECRET_KEY"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 15
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    # Безпека, CORS та HTTPS
    CORS_ORIGINS: list[str] = [
        "http://localhost:3000",
        "http://127.0.0.1:5173",
    ]
    ALLOWED_HOSTS: list[str] = ["*"]

    @property
    def is_prod(self) -> bool:
        return self.APP_ENV.lower() == "prod"

    model_config = SettingsConfigDict(
        env_file=(f".env.{ENV}", ".env"),
        extra="ignore",
    )


settings = Settings()