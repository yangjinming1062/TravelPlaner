from datetime import datetime
from typing import Annotated

from pydantic import StringConstraints, field_validator

from backend.common.schema import Name, PlanningPreferences, Schema, ShortText

Password = Annotated[str, StringConstraints(min_length=6, max_length=256)]
Phone = Annotated[str, StringConstraints(strip_whitespace=True, pattern=r"^\+?[0-9]{6,22}$")]
Email = Annotated[
    str, StringConstraints(strip_whitespace=True, max_length=254, pattern=r"^(?:[^@\s]+@[^@\s]+\.[^@\s]+)?$")
]


class LoginRequest(Schema):
    username: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=254)]
    password: Annotated[str, StringConstraints(min_length=1, max_length=256)]


class RegisterRequest(Schema):
    username: Name
    password: Password
    phone: Phone
    email: Email | None = None

    @field_validator("username")
    @classmethod
    def normalize_username(cls, value: str) -> str:
        value = value.casefold()
        if len(value) > 128:
            raise ValueError("用户名过长")
        return value


class ChangePassword(Schema):
    old: Annotated[str, StringConstraints(min_length=1, max_length=256)]
    new: Password


class ResetPassword(LoginRequest):
    password: Password
    captcha: Annotated[str, StringConstraints(pattern=r"^[0-9]{6}$")]


class ProfileUpdate(Schema):
    nickname: ShortText | None = None
    phone: Phone | None = None
    email: Email | None = None
    gender: Annotated[str, StringConstraints(strip_whitespace=True, max_length=32)] | None = None


class Preferences(PlanningPreferences):
    display_language: ShortText = "中文"


class UserInfo(Schema):
    id: str
    username: str
    nickname: str
    email: str
    phone: str
    gender: str
    avatar: str = ""
    created_at: datetime
    preferences_configured: bool


class UserProfile(UserInfo, Preferences):
    pass


class LoginResponse(Schema):
    user: UserInfo
    token: str
