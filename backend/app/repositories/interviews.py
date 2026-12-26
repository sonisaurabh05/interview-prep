from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.core.errors import not_found
from app.models import InterviewQuestion, InterviewSession
from app.repositories.locking import lock_owned

# Lists and statistics never need the long answer and feedback texts.
_LIGHT_QUESTIONS = selectinload(InterviewSession.questions).load_only(
    InterviewQuestion.position, InterviewQuestion.topic, InterviewQuestion.status, InterviewQuestion.score,
)


def get_owned(db: Session, interview_id: int, user_id: int, *, lock: bool = False) -> InterviewSession:
    """404 for another user's row too, so ids cannot be probed. Use `lock` before changing it."""
    if lock:
        lock_owned(db, InterviewSession, interview_id, user_id, "Interview")
    interview = db.get(InterviewSession, interview_id, options=[selectinload(InterviewSession.questions)],
                       populate_existing=lock)
    if interview is None or interview.user_id != user_id:
        raise not_found("Interview")
    return interview


def page_for(
    db: Session, user_id: int, *, status: str | None = None, category: str | None = None,
    limit: int = 50, offset: int = 0,
) -> tuple[list[InterviewSession], int]:
    filters = [InterviewSession.user_id == user_id]
    if status:
        filters.append(InterviewSession.status == status)
    if category:
        filters.append(InterviewSession.category == category)
    total = db.scalar(select(func.count()).select_from(InterviewSession).where(*filters)) or 0
    rows = db.scalars(
        select(InterviewSession).where(*filters).options(_LIGHT_QUESTIONS)
        .order_by(InterviewSession.created_at.desc(), InterviewSession.id.desc()).limit(limit).offset(offset)
    )
    return list(rows), total


def completed_for(db: Session, user_id: int) -> list[InterviewSession]:
    """Every completed interview, oldest first."""
    return list(db.scalars(
        select(InterviewSession)
        .where(InterviewSession.user_id == user_id, InterviewSession.status == "completed")
        .options(_LIGHT_QUESTIONS)
        .order_by(InterviewSession.completed_at, InterviewSession.id)
    ))


def latest_unfinished(db: Session, user_id: int) -> InterviewSession | None:
    return db.scalar(
        select(InterviewSession)
        .where(InterviewSession.user_id == user_id, InterviewSession.status == "in_progress")
        .options(_LIGHT_QUESTIONS).order_by(InterviewSession.created_at.desc(), InterviewSession.id.desc()).limit(1)
    )


def previous_comparable(db: Session, interview: InterviewSession) -> InterviewSession | None:
    """The last scored interview before this one, for the same role and category."""
    if interview.completed_at is None:
        return None
    return db.scalar(
        select(InterviewSession)
        .where(
            InterviewSession.user_id == interview.user_id,
            InterviewSession.role == interview.role,
            InterviewSession.category == interview.category,
            InterviewSession.mode == interview.mode,  # AI and rule-based scores mean different things
            InterviewSession.overall_score.is_not(None),
            InterviewSession.completed_at < interview.completed_at,
        )
        .order_by(InterviewSession.completed_at.desc()).limit(1)
    )


def recent_question_keys(db: Session, user_id: int, category: str, limit: int = 15) -> frozenset[str]:
    return frozenset(db.scalars(
        select(InterviewQuestion.question_key).join(InterviewSession)
        .where(InterviewSession.user_id == user_id, InterviewSession.category == category)
        .order_by(InterviewQuestion.id.desc()).limit(limit)
    ))


def recent_question_texts(db: Session, user_id: int, role: str, category: str, limit: int = 20) -> list[str]:
    return list(db.scalars(
        select(InterviewQuestion.text).join(InterviewSession)
        .where(InterviewSession.user_id == user_id, InterviewSession.role == role, InterviewSession.category == category)
        .order_by(InterviewQuestion.id.desc()).limit(limit)
    ))
