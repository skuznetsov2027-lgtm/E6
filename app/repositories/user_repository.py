import uuid
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession  # або Session, залежно від вашого database.py

from app.models.domain import RefreshToken, User


class UserRepository:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_or_create_oauth_user(
        self, email: str, provider: str, oauth_sub: str
    ) -> User:
        # 1. Шукаємо за прив'язкою OAuth
        stmt = select(User).where(
            User.oauth_provider == provider,
            User.oauth_sub == oauth_sub,
        )
        result = await self.session.execute(stmt)
        user = result.scalar_one_or_none()
        if user:
            return user

        # 2. Якщо користувач уже реєструвався з цим email — прив'язуємо OAuth
        stmt_email = select(User).where(User.email == email)
        result_email = await self.session.execute(stmt_email)
        user = result_email.scalar_one_or_none()
        if user:
            user.oauth_provider = provider
            user.oauth_sub = oauth_sub
            await self.session.commit()
            await self.session.refresh(user)
            return user

        # 3. Створюємо нового користувача без пароля
        new_user = User(
            email=email,
            password_hash=None,
            oauth_provider=provider,
            oauth_sub=oauth_sub,
            role="member",
        )
        
        self.session.add(new_user)
        await self.session.commit()
        await self.session.refresh(new_user)
        return new_user

    async def get_by_email(self, email: str) -> User | None:
        result = await self.db.execute(select(User).where(User.email == email))
        return result.scalar_one_or_none()

    async def get_by_id(self, user_id: uuid.UUID) -> User | None:
        result = await self.db.execute(select(User).where(User.id == user_id))
        return result.scalar_one_or_none()

    async def create_user(self, email: str, password_hash: str, full_name: str) -> User:
        user = User(
            email=email,
            password_hash=password_hash,
            full_name=full_name,
        )
        self.db.add(user)
        await self.db.commit()
        await self.db.refresh(user)
        return user

    async def save_refresh_token(
        self, user_id: uuid.UUID, jti: str, expires_at: datetime
    ) -> RefreshToken:
        token = RefreshToken(user_id=user_id, jti=jti, expires_at=expires_at)
        self.db.add(token)
        await self.db.commit()
        return token

    async def get_refresh_token(self, jti: str) -> RefreshToken | None:
        result = await self.db.execute(select(RefreshToken).where(RefreshToken.jti == jti))
        return result.scalar_one_or_none()

    async def revoke_refresh_token(self, token_obj: RefreshToken) -> None:
        token_obj.revoked = True
        await self.db.commit()