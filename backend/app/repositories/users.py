from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import User, UserSettings


def by_email(db: Session, email: str) -> User | None:
    return db.scalar(select(User).where(User.email == email))


def settings_for(db: Session, user: User) -> UserSettings:
    """The user's settings row, created with defaults if it is missing."""
    if user.settings is None:
        user.settings = UserSettings()
        try:
            db.commit()
        except IntegrityError:  # a parallel request created it first
            db.rollback()
    return user.settings
