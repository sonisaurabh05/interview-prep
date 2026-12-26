from typing import Annotated

from fastapi import Depends, Path
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.core.security import TokenType, read_token
from app.db.session import get_db
from app.models import User

DbSession = Annotated[Session, Depends(get_db)]
_bearer = HTTPBearer(auto_error=False)
# The largest id an INTEGER column can hold in PostgreSQL. Anything above it cannot be a real id.
RowId = Annotated[int, Path(ge=1, le=2**31 - 1)]
Credentials = Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)]


def _user_from(token_type: TokenType):
    def dependency(credentials: Credentials, db: DbSession) -> User:
        token = read_token(credentials.credentials, token_type) if credentials else None
        user = db.get(User, token[0]) if token else None
        if user is None or user.token_version != token[1]:
            raise AppError(401, "Please sign in to continue", headers={"WWW-Authenticate": "Bearer"})
        return user
    return dependency


CurrentUser = Annotated[User, Depends(_user_from("access"))]
RefreshUser = Annotated[User, Depends(_user_from("refresh"))]
