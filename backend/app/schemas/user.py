from typing import Annotated

from pydantic import AfterValidator, BaseModel, ConfigDict, EmailStr, Field, StringConstraints

from app.core.security import BCRYPT_MAX_BYTES
from app.schemas.common import Input, Role, UtcDatetime


def _check_password(value: str) -> str:
    if len(value) < 8:
        raise ValueError("Password must be at least 8 characters")
    if len(value.encode()) > BCRYPT_MAX_BYTES:
        raise ValueError("Password must be at most 72 bytes")
    return value


Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
Email = Annotated[EmailStr, Field(max_length=255), AfterValidator(str.lower)]
Password = Annotated[str, AfterValidator(_check_password)]


class SignupIn(Input):
    full_name: Name
    email: Email
    password: Password


class LoginIn(Input):
    email: Annotated[str, StringConstraints(strip_whitespace=True, to_lower=True, min_length=1, max_length=255)]
    password: Annotated[str, Field(min_length=1, max_length=1024)]


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    full_name: str
    email: str
    target_role: str | None
    avatar_initials: str | None
    created_at: UtcDatetime | None


class UserEnvelope(BaseModel):
    user: UserOut


class AuthOut(UserEnvelope):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"


class AccessTokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"


class ProfileUpdate(Input):
    full_name: Name | None = None
    email: Email | None = None
    target_role: Role | None = None
    current_password: Annotated[str, Field(max_length=1024)] | None = None


class PasswordChange(Input):
    current_password: Annotated[str, Field(max_length=1024)]
    new_password: Password


class SettingsOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    dark_mode: bool
    email_notifications: bool
    compact_sidebar: bool


class SettingsEnvelope(BaseModel):
    settings: SettingsOut


class SettingsUpdate(BaseModel):
    model_config = ConfigDict(strict=True)

    dark_mode: bool | None = None
    email_notifications: bool | None = None
    compact_sidebar: bool | None = None


class MessageOut(BaseModel):
    message: str
