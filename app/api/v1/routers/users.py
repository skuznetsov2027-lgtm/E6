import uuid
from datetime import datetime

from fastapi import APIRouter, Depends, status
from pydantic import BaseModel, ConfigDict, EmailStr, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.deps import CurrentUser, DbSession, get_db, require_roles
from app.core.exceptions import NotFoundException
from app.core.security import hash_password  # перевір назву функції в app/core/security.py
from app.models.domain import User, UserRole

router = APIRouter(prefix="/users", tags=["Users"])


class UserCreateByAdmin(BaseModel):
    email: EmailStr
    full_name: str = Field(..., min_length=2, max_length=150)
    password: str = Field(..., min_length=6)
    role: UserRole = UserRole.MEMBER


class UserRoleUpdate(BaseModel):
    role: UserRole


class UserRead(BaseModel):
    id: uuid.UUID
    email: str
    full_name: str
    role: UserRole
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)


@router.get("/me", response_model=UserRead)
async def read_current_user(current_user: CurrentUser) -> User:
    """Перегляд власного профілю (доступно будь-якому аутентифікованому користувачеві)."""
    return current_user


@router.post(
    "",
    response_model=UserRead,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_roles(UserRole.ADMIN))],
)
async def create_user(data: UserCreateByAdmin, db: DbSession) -> User:
    """Створення користувача з довільною роллю (лише для ADMIN)."""
    user = User(
        email=data.email,
        full_name=data.full_name,
        password_hash=hash_password(data.password),
        role=data.role,
    )
    db.add(user)
    await db.commit()
    await db.refresh(user)
    return user


@router.get(
    "",
    response_model=list[UserRead],
    dependencies=[Depends(require_roles(UserRole.ADMIN))],
)
async def list_users(db: DbSession) -> list[User]:
    """Отримання списку всіх користувачів (лише для ADMIN)."""
    result = await db.execute(select(User))
    return list(result.scalars().all())


@router.patch(
    "/{user_id}/role",
    response_model=UserRead,
    dependencies=[Depends(require_roles(UserRole.ADMIN))],
)
async def update_user_role(
    user_id: uuid.UUID,
    data: UserRoleUpdate,
    db: DbSession,
) -> User:
    """Зміна ролі користувача (лише для ADMIN)."""
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if user is None:
        raise NotFoundException("User", user_id)

    user.role = data.role
    await db.commit()
    await db.refresh(user)
    return user