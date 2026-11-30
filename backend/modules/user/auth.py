from datetime import timedelta
from secrets import token_urlsafe
from typing import Annotated

import jwt
from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pwdlib import PasswordHash
from sqlalchemy import select

from backend.common.api import Database
from backend.common.model import in_utc, utc_now
from backend.config import Settings

from .models import User
from .schemas import LoginResponse, UserInfo

passwords = PasswordHash.recommended()
dummy_hash = passwords.hash(token_urlsafe(32))
bearer = HTTPBearer(auto_error=False)
TOKEN_ISSUER = "travelplanner"


def find_user(db: Database, identifier: str) -> User | None:
    name = identifier.casefold()
    user = db.scalar(select(User).where(User.username == name))
    if user:
        return user
    return db.scalar(select(User).where((User.phone == identifier) | (User.email == name)))


def user_info(user: User) -> UserInfo:
    return UserInfo(
        id=user.id,
        username=user.username,
        nickname=user.nickname,
        email=user.email or "",
        phone=user.phone,
        gender=user.gender,
        created_at=in_utc(user.created_at),
        preferences_configured=user.preferences_configured,
    )


def login_response(user: User, settings: Settings) -> LoginResponse:
    now = utc_now()
    claims = {
        "sub": user.id,
        "iss": TOKEN_ISSUER,
        "iat": now,
        "exp": now + timedelta(days=settings.jwt_token_expire_days),
        "ver": user.token_version,
    }
    token = jwt.encode(claims, settings.jwt_secret.get_secret_value(), algorithm="HS256")
    return LoginResponse(user=user_info(user), token=token)


def get_user(
    request: Request,
    db: Database,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
) -> User:
    unauthorized = HTTPException(
        401,
        detail={"code": "unauthorized", "message": "请登录或重新登录"},
        headers={"WWW-Authenticate": "Bearer"},
    )
    if credentials is None:
        raise unauthorized
    try:
        claims = jwt.decode(
            credentials.credentials,
            request.app.state.settings.jwt_secret.get_secret_value(),
            algorithms=["HS256"],
            issuer=TOKEN_ISSUER,
            options={"require": ["sub", "exp", "iat", "ver"]},
        )
    except jwt.InvalidTokenError:
        raise unauthorized from None
    user = db.get(User, claims["sub"])
    if user is None or user.token_version != claims["ver"]:
        raise unauthorized
    return user


CurrentUser = Annotated[User, Depends(get_user)]
