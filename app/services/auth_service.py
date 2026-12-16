import uuid
from datetime import UTC, datetime
import httpx
import jwt
from fastapi import HTTPException, status
from fastapi import HTTPException, status
from app.core.config import settings
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    verify_password,
)
from app.models.domain import User
from app.repositories.user_repository import UserRepository
from app.schemas.auth import TokenPair, UserRegister


class AuthService:
    def __init__(self, user_repo: UserRepository) -> None:
        self.user_repo = user_repo

    async def authenticate_oauth(self, code: str) -> dict:
        async with httpx.AsyncClient(timeout=10.0) as client:
            # 1. Обмін authorization code на access_token (GitHub)
            token_resp = await client.post(
                "https://github.com/login/oauth/access_token",
                headers={"Accept": "application/json"},
                data={
                    "client_id": settings.OAUTH_CLIENT_ID,
                    "client_secret": settings.OAUTH_CLIENT_SECRET,
                    "code": code,
                    "redirect_uri": settings.OAUTH_REDIRECT_URI,
                },
            )
            if token_resp.status_code != 200:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Не вдалося отримати токен від OAuth-провайдера",
                )

            token_data = token_resp.json()
            provider_token = token_data.get("access_token")
            if not provider_token:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Невалідний або прострочений код авторизації",
                )

            auth_headers = {
                "Authorization": f"Bearer {provider_token}",
                "Accept": "application/vnd.github+json",
            }

            # 2. Отримання ID профілю
            user_resp = await client.get("https://api.github.com/user", headers=auth_headers)
            if user_resp.status_code != 200:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Не вдалося отримати профіль користувача",
                )
            user_info = user_resp.json()
            oauth_sub = str(user_info["id"])
            email = user_info.get("email")

            # 3. Якщо email прихований у профілі — беремо основний підтверджений email
            if not email:
                emails_resp = await client.get(
                    "https://api.github.com/user/emails", headers=auth_headers
                )
                if emails_resp.status_code == 200:
                    for item in emails_resp.json():
                        if item.get("primary") and item.get("verified"):
                            email = item.get("email")
                            break

            if not email:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Не вдалося отримати підтверджений email від провайдера",
                )

        # 4. Створення/пошук користувача в БД та генерація локальної пари JWT-токенів
        user = await self.user_repo.get_or_create_oauth_user(
            email=email, provider="github", oauth_sub=oauth_sub
        )
        # Використовуємо ваш існуючий метод генерації access + refresh токенів
        return await self._issue_tokens_for_user(user)

    async def register(self, data: UserRegister) -> User:
        existing = await self.user_repo.get_by_email(data.email)
        if existing:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Користувач із таким email вже існує",
            )
        hashed = hash_password(data.password)
        return await self.user_repo.create_user(
            email=data.email,
            password_hash=hashed,
            full_name=data.full_name,
        )

    async def login(self, email: str, password: str) -> TokenPair:
        user = await self.user_repo.get_by_email(email)
        if not user or not verify_password(password, user.password_hash):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Невірний email або пароль",
                headers={"WWW-Authenticate": "Bearer"},
            )
        return await self._issue_token_pair(user.id)

    async def refresh(self, refresh_token: str) -> TokenPair:
        try:
            payload = decode_token(refresh_token)
            if payload.get("type") != "refresh":
                raise HTTPException(status_code=401, detail="Невірний тип токена")
            jti = payload.get("jti")
            sub = payload.get("sub")
            if not isinstance(jti, str) or not isinstance(sub, str):
                raise HTTPException(status_code=401, detail="Невалідний payload токена")
            user_id = uuid.UUID(sub)
        except (jwt.PyJWTError, ValueError, TypeError):
            raise HTTPException(
                status_code=401, detail="Невалідний або прострочений refresh токен"
            ) from None
        

        stored_token = await self.user_repo.get_refresh_token(jti)
        if not stored_token or stored_token.revoked:
            raise HTTPException(status_code=401, detail="Токен відкликано або недійсний")

        now = datetime.now(UTC)
        expires_at = (
            stored_token.expires_at.replace(tzinfo=UTC)
            if stored_token.expires_at.tzinfo is None
            else stored_token.expires_at
        )
        if expires_at < now:
            raise HTTPException(status_code=401, detail="Токен прострочений")

        await self.user_repo.revoke_refresh_token(stored_token)
        return await self._issue_token_pair(user_id)

    async def logout(self, refresh_token: str) -> None:
        try:
            payload = decode_token(refresh_token)
            jti = payload.get("jti")
        except jwt.PyJWTError:
            return

        if isinstance(jti, str):
            stored_token = await self.user_repo.get_refresh_token(jti)
            if stored_token and not stored_token.revoked:
                await self.user_repo.revoke_refresh_token(stored_token)

    async def _issue_token_pair(self, user_id: uuid.UUID) -> TokenPair:
        access = create_access_token(user_id)
        refresh, jti, expires_at = create_refresh_token(user_id)
        await self.user_repo.save_refresh_token(user_id, jti, expires_at)
        return TokenPair(access_token=access, refresh_token=refresh)