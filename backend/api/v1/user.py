from typing import Annotated

from fastapi import APIRouter, Query, Request
from sqlalchemy import delete, update
from sqlalchemy.exc import IntegrityError

from backend.common.api import Database, api_error
from backend.modules.user import reset
from backend.modules.user.auth import (
    CurrentUser,
    dummy_hash,
    find_user,
    login_response,
    passwords,
    user_info,
)
from backend.modules.user.models import PasswordReset, User
from backend.modules.user.schemas import (
    ChangePassword,
    LoginRequest,
    LoginResponse,
    Preferences,
    ProfileUpdate,
    RegisterRequest,
    ResetPassword,
    UserInfo,
    UserProfile,
)

router = APIRouter(prefix="/user", tags=["用户"])


def email_value(value: str | None) -> str | None:
    return value.lower() if value else None


def commit_profile(db: Database) -> None:
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise api_error(409, "account_conflict", "用户名、手机号或邮箱已被使用") from None


@router.post("/register")
def register(data: RegisterRequest, request: Request, db: Database) -> LoginResponse:
    user = User(
        username=data.username,
        password_hash=passwords.hash(data.password),
        phone=data.phone,
        email=email_value(data.email),
    )
    db.add(user)
    commit_profile(db)
    return login_response(user, request.app.state.settings)


@router.post("/login")
def login(data: LoginRequest, request: Request, db: Database) -> LoginResponse:
    user = find_user(db, data.username)
    verified = passwords.verify(data.password, user.password_hash if user else dummy_hash)
    if not user or not verified:
        raise api_error(400, "bad_credentials", "账号或密码不正确")
    return login_response(user, request.app.state.settings)


@router.get("/info")
def info(user: CurrentUser) -> UserInfo:
    return user_info(user)


@router.get("/profile")
def profile(user: CurrentUser) -> UserProfile:
    return UserProfile(**user_info(user).model_dump(), **user.preferences)


@router.put("/profile")
def update_profile(data: ProfileUpdate, user: CurrentUser, db: Database) -> UserInfo:
    changes = data.model_dump(exclude_none=True)
    if "email" in changes:
        changes["email"] = email_value(changes["email"])
        if changes["email"] != user.email:
            db.execute(delete(PasswordReset).where(PasswordReset.user_id == user.id))
    for key, value in changes.items():
        setattr(user, key, value)
    commit_profile(db)
    return user_info(user)


@router.post("/password")
def change_password(data: ChangePassword, user: CurrentUser, db: Database) -> dict[str, str]:
    if not passwords.verify(data.old, user.password_hash):
        raise api_error(400, "bad_credentials", "原密码不正确")
    changed = db.execute(
        update(User)
        .where(User.id == user.id, User.token_version == user.token_version)
        .values(password_hash=passwords.hash(data.new), token_version=User.token_version + 1)
    ).rowcount
    if not changed:
        raise api_error(409, "password_changed", "密码已变更，请重新登录")
    db.execute(delete(PasswordReset).where(PasswordReset.user_id == user.id))
    db.commit()
    return {"message": "密码已修改，请重新登录"}


@router.get("/preferences")
def preferences(user: CurrentUser) -> Preferences:
    return Preferences.model_validate(user.preferences)


@router.put("/preferences")
def update_preferences(data: Preferences, user: CurrentUser, db: Database) -> Preferences:
    from pydantic import ValidationError

    try:
        merged = Preferences.model_validate(user.preferences | data.model_dump(exclude_unset=True))
    except ValidationError:
        raise api_error(422, "invalid_preferences", "最低预算不能高于最高预算") from None
    user.preferences = merged.model_dump(exclude_none=True)
    user.preferences_configured = True
    db.commit()
    return merged


@router.get("/captcha")
def get_captcha(
    username: Annotated[str, Query(min_length=1, max_length=254)],
    request: Request,
    db: Database,
) -> dict[str, str]:
    settings = request.app.state.settings
    if not settings.smtp_host:
        raise api_error(503, "reset_unavailable", "密码重置邮件服务尚未配置")
    user = find_user(db, username.strip())
    if user and user.email:
        reset.issue_code(db, settings, user)
    return {"message": "如果账号已绑定邮箱，验证码将发送至该邮箱"}


@router.post("/reset-password")
def reset_password(data: ResetPassword, request: Request, db: Database) -> LoginResponse:
    user = find_user(db, data.username)
    if user is None:
        raise api_error(400, "invalid_captcha", "验证码无效或已过期")
    settings = request.app.state.settings
    reset.consume_code(db, settings, user.id, data.captcha)
    user.password_hash = passwords.hash(data.password)
    user.token_version += 1
    db.commit()
    return login_response(user, settings)
