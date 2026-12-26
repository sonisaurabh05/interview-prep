from fastapi import APIRouter, Depends
from sqlalchemy.exc import IntegrityError

from app.api.deps import CurrentUser, DbSession, RefreshUser
from app.core.errors import AppError
from app.core.rate_limit import RateLimit
from app.core.security import create_token, hash_password, verify_dummy_password, verify_password
from app.models import User, UserSettings
from app.models.user import initials
from app.repositories import users
from app.schemas.user import AccessTokenOut, AuthOut, LoginIn, MessageOut, SignupIn, UserEnvelope

router = APIRouter(prefix="/auth", tags=["auth"])


def session_for(user: User) -> dict:
    return {
        "user": user,
        "access_token": create_token(user.id, "access", user.token_version),
        "refresh_token": create_token(user.id, "refresh", user.token_version),
    }


@router.post("/signup", response_model=AuthOut, status_code=201, dependencies=[Depends(RateLimit(10, 60))])
def signup(data: SignupIn, db: DbSession):
    user = User(
        full_name=data.full_name, email=data.email, password_hash=hash_password(data.password),
        avatar_initials=initials(data.full_name), settings=UserSettings(),
    )
    db.add(user)
    try:
        db.commit()
    except IntegrityError as exc:
        raise AppError(409, "An account with this email already exists", field="email") from exc
    return session_for(user)


@router.post("/login", response_model=AuthOut, dependencies=[Depends(RateLimit(10, 60))])
def login(data: LoginIn, db: DbSession):
    user = users.by_email(db, data.email)
    if user is None or not user.password_hash:
        verify_dummy_password(data.password)
        raise AppError(401, "Incorrect email or password")
    if not verify_password(data.password, user.password_hash):
        raise AppError(401, "Incorrect email or password")
    return session_for(user)


@router.post("/oauth", status_code=501, response_model=None, summary="Social sign-in (not configured)")
def oauth():
    """The Flask version trusted any email sent here, so anyone could sign in as anyone.

    Until a provider's token is verified on the server, this endpoint signs nobody in.
    """
    raise AppError(501, "Social sign-in is not configured. Please use your email and password.")


@router.post("/refresh", response_model=AccessTokenOut)
def refresh(user: RefreshUser):
    """Send the refresh token as the bearer token."""
    return {"access_token": create_token(user.id, "access", user.token_version)}


@router.post("/logout", response_model=MessageOut)
def logout(_: CurrentUser):
    """Signs out one device, which must discard its tokens. See /logout-all to revoke them."""
    return {"message": "Signed out"}


@router.post("/logout-all", response_model=MessageOut)
def logout_all(user: CurrentUser, db: DbSession):
    """Revoke every access and refresh token this user has, on every device."""
    user.token_version = User.token_version + 1
    db.commit()
    return {"message": "Signed out on every device"}


@router.get("/me", response_model=UserEnvelope)
def me(user: CurrentUser):
    return {"user": user}
