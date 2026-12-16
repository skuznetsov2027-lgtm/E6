import secrets
from urllib.parse import urlencode
from fastapi import APIRouter, Depends, status, Cookie, HTTPException, Query
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.ext.asyncio import AsyncSession
from fastapi.responses import RedirectResponse
from app.core.config import settings
from app.api.v1.deps import get_current_user, get_db
from app.models.domain import User
from app.repositories.user_repository import UserRepository
from app.schemas.auth import RefreshRequest, TokenPair, UserRegister, UserResponse
from app.services.auth_service import AuthService

router = APIRouter(prefix="/auth", tags=["Auth"])


def get_auth_service(db: AsyncSession = Depends(get_db)) -> AuthService:
    return AuthService(UserRepository(db))


@router.post("/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
async def register(
    data: UserRegister, service: AuthService = Depends(get_auth_service)
) -> User:
    return await service.register(data)


@router.post("/login", response_model=TokenPair)
async def login(
    form_data: OAuth2PasswordRequestForm = Depends(),
    service: AuthService = Depends(get_auth_service),
) -> TokenPair:
    return await service.login(email=form_data.username, password=form_data.password)


@router.post("/refresh", response_model=TokenPair)
async def refresh_token(
    data: RefreshRequest, service: AuthService = Depends(get_auth_service)
) -> TokenPair:
    return await service.refresh(data.refresh_token)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(
    data: RefreshRequest,
    current_user: User = Depends(get_current_user),
    service: AuthService = Depends(get_auth_service),
) -> None:
    await service.logout(data.refresh_token)

@router.get("/oauth/login", summary="Ініціація входу через GitHub OAuth")
async def oauth_login():
    state = secrets.token_urlsafe(32)
    params = urlencode(
        {
            "client_id": settings.OAUTH_CLIENT_ID,
            "redirect_uri": settings.OAUTH_REDIRECT_URI,
            "scope": "read:user user:email",
            "state": state,
        }
    )
    auth_url = f"https://github.com/login/oauth/authorize?{params}"

    response = RedirectResponse(url=auth_url, status_code=status.HTTP_302_FOUND)
    response.set_cookie(
        key="oauth_state",
        value=state,
        httponly=True,
        samesite="lax",
        max_age=300,
    )
    return response

@router.get("/oauth/callback", summary="Callback від OAuth-провайдера")
async def oauth_callback(
    code: str = Query(...),
    state: str = Query(...),
    oauth_state: str | None = Cookie(default=None),
    auth_service: AuthService = Depends(get_auth_service),
):
    if not oauth_state or not secrets.compare_digest(state, oauth_state):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Невалідний параметр state (підозра на CSRF)",
        )

    tokens = await auth_service.authenticate_oauth(code=code)

    # Формуємо відповідь і видаляємо одноразову state-cookie
    from fastapi.responses import JSONResponse
    response = JSONResponse(content=tokens)
    response.delete_cookie(key="oauth_state")
    return response