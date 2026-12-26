from fastapi import APIRouter, Request
from sqlalchemy.exc import IntegrityError

from app.api.deps import CurrentUser, DbSession
from app.api.v1.auth import session_for
from app.core.errors import AppError
from app.core.rate_limit import RateLimit
from app.core.security import hash_password, verify_password
from app.models import User
from app.models.user import initials
from app.repositories import users
from app.schemas.user import AuthOut, PasswordChange, ProfileUpdate, SettingsEnvelope, SettingsUpdate, UserEnvelope

router = APIRouter(prefix="/users/me", tags=["users"])
_password_attempts = RateLimit(10, 60)


def _confirm_password(request: Request, user: User, password: str | None) -> None:
    """A stolen token alone must not be enough to take over the account."""
    if user.password_hash is None:
        return
    if not password:
        raise AppError(422, "Enter your current password", field="current_password")
    _password_attempts(request)
    if not verify_password(password, user.password_hash):
        raise AppError(400, "Current password is incorrect", field="current_password")


@router.get("", response_model=UserEnvelope)
def get_profile(user: CurrentUser):
    return {"user": user}


@router.patch("", response_model=UserEnvelope)
def update_profile(data: ProfileUpdate, request: Request, user: CurrentUser, db: DbSession):
    """Only the fields you send are changed. A null `target_role` clears it.

    Changing the email also needs `current_password`, because the email is the sign-in name.
    """
    changes = data.model_dump(exclude_unset=True, exclude={"current_password"})
    for field in ("full_name", "email"):
        if field in changes and changes[field] is None:
            raise AppError(422, f"{field.replace('_', ' ').capitalize()} cannot be empty", field=field)
    if changes.get("email", user.email) != user.email:
        _confirm_password(request, user, data.current_password)
    for field, value in changes.items():
        setattr(user, field, value)
    if "full_name" in changes:
        user.avatar_initials = initials(user.full_name)
    try:
        db.commit()
    except IntegrityError as exc:
        raise AppError(409, "An account with this email already exists", field="email") from exc
    return {"user": user}


@router.post("/password", response_model=AuthOut)
def change_password(data: PasswordChange, request: Request, user: CurrentUser, db: DbSession):
    """Signs out every other device. The new tokens in the response keep this one signed in."""
    _confirm_password(request, user, data.current_password)
    user.password_hash = hash_password(data.new_password)
    user.token_version = User.token_version + 1
    db.commit()
    db.refresh(user)
    return session_for(user)


@router.get("/settings", response_model=SettingsEnvelope)
def get_settings(user: CurrentUser, db: DbSession):
    return {"settings": users.settings_for(db, user)}


@router.patch("/settings", response_model=SettingsEnvelope)
def update_settings(data: SettingsUpdate, user: CurrentUser, db: DbSession):
    changes = data.model_dump(exclude_none=True)
    if not changes:
        raise AppError(400, "Send at least one setting to change")
    settings = users.settings_for(db, user)
    for field, value in changes.items():
        setattr(settings, field, value)
    db.commit()
    return {"settings": settings}
