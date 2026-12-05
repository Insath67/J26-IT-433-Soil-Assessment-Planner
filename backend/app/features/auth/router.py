import os

from fastapi import APIRouter, Depends, Header, HTTPException, Request, Response, status

from app.features.auth.dependencies import get_current_user
from app.features.auth.schemas import (
    AuthTokenResponse,
    LoginRequest,
    RegisterRequest,
    UserResponse,
)
from app.features.auth.security import (
    refresh_cookie_name,
    refresh_cookie_secure,
    refresh_cookie_samesite,
)
from app.features.auth.service import (
    login as authenticate,
    refresh as rotate_refresh_token,
    register_user,
    revoke_refresh_token,
)


router = APIRouter(prefix="/auth", tags=["Authentication"])
_COOKIE_PATH = "/api/auth"
_COOKIE_MAX_AGE = 30 * 24 * 60 * 60


def _set_refresh_cookie(response: Response, token: str) -> None:
    response.set_cookie(
        key=refresh_cookie_name(),
        value=token,
        max_age=_COOKIE_MAX_AGE,
        httponly=True,
        secure=refresh_cookie_secure(),
        samesite=refresh_cookie_samesite(),
        path=_COOKIE_PATH,
    )


def _clear_refresh_cookie(response: Response) -> None:
    response.delete_cookie(
        key=refresh_cookie_name(),
        httponly=True,
        secure=refresh_cookie_secure(),
        samesite=refresh_cookie_samesite(),
        path=_COOKIE_PATH,
    )


def _verify_origin(origin: str | None) -> None:
    if origin is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="A valid request origin is required.",
        )
    allowed_origins = {
        item.strip()
        for item in os.getenv(
            "FRONTEND_ORIGINS",
            "http://localhost:5173,http://127.0.0.1:5173",
        ).split(",")
        if item.strip()
    }
    if origin not in allowed_origins:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This request origin is not allowed.",
        )


@router.post("/register", response_model=UserResponse, status_code=201)
def register(payload: RegisterRequest):
    return register_user(payload)


@router.post("/login", response_model=AuthTokenResponse)
def login(payload: LoginRequest, response: Response):
    token_response, refresh_token = authenticate(payload)
    _set_refresh_cookie(response, refresh_token)
    return token_response


@router.post("/refresh", response_model=AuthTokenResponse)
def refresh(
    request: Request,
    response: Response,
    origin: str | None = Header(default=None),
):
    _verify_origin(origin)
    token = request.cookies.get(refresh_cookie_name())
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token is missing. Please sign in again.",
        )
    token_response, replacement = rotate_refresh_token(token)
    _set_refresh_cookie(response, replacement)
    return token_response


@router.post("/logout")
def logout(
    request: Request,
    response: Response,
    origin: str | None = Header(default=None),
):
    _verify_origin(origin)
    revoke_refresh_token(request.cookies.get(refresh_cookie_name()))
    _clear_refresh_cookie(response)
    return {"status": "success"}


@router.get("/me", response_model=UserResponse)
def current_user(user: UserResponse = Depends(get_current_user)):
    return user
