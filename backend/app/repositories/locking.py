from sqlalchemy import update
from sqlalchemy.orm import Session

from app.core.errors import not_found


def lock_owned(db: Session, model, row_id: int, user_id: int, what: str) -> None:
    """Hold a user's row until commit, so that read-then-write changes cannot overlap.

    A write that changes nothing is used instead of SELECT FOR UPDATE, which SQLite ignores.
    It locks the database in SQLite and one row in PostgreSQL. Read the row after calling this.
    """
    result = db.execute(
        update(model).where(model.id == row_id, model.user_id == user_id).values(user_id=user_id),
        execution_options={"synchronize_session": False},
    )
    if result.rowcount == 0:
        raise not_found(what)
