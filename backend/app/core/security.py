"""Password hashing and JWT handling."""
from datetime import UTC, datetime, timedelta
from typing import Literal

import bcrypt
import jwt

from app.core.config import get_settings

ALGORITHM = "HS256"
BCRYPT_MAX_BYTES = 72
TokenType = Literal["access", "refresh"]


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()


def verify_password(password: str, password_hash: str) -> bool:
    raw = password.encode()
    if len(raw) > BCRYPT_MAX_BYTES:
        return False
    return bcrypt.checkpw(raw, password_hash.encode())


# Checked when the email is unknown, so a login attempt takes the same time either way.
_DUMMY_HASH = hash_password("timing-equaliser")


def verify_dummy_password(password: str) -> None:
    verify_password(password, _DUMMY_HASH)


def create_token(user_id: int, token_type: TokenType, version: int = 0) -> str:
    """`version` must match the user's token_version, so raising that revokes every token."""
    settings = get_settings()
    lifetime = (
        timedelta(minutes=settings.access_token_minutes)
        if token_type == "access"
        else timedelta(days=settings.refresh_token_days)
    )
    now = datetime.now(UTC)
    claims = {"sub": str(user_id), "type": token_type, "ver": version, "iat": now, "exp": now + lifetime}
    return jwt.encode(claims, settings.jwt_secret_key.get_secret_value(), algorithm=ALGORITHM)


def read_token(token: str, expected: TokenType) -> tuple[int, int] | None:
    """Return the user id and token version, or None if the token is invalid, expired or of the wrong type."""
    try:
        claims = jwt.decode(
            token,
            get_settings().jwt_secret_key.get_secret_value(),
            algorithms=[ALGORITHM],
            options={"require": ["sub", "exp", "type"]},
        )
        if claims["type"] != expected:
            return None
        return int(claims["sub"]), int(claims.get("ver", 0))  # tokens from before versions count as 0
    except (jwt.PyJWTError, TypeError, ValueError):
        return None
