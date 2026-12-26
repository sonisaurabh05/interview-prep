from sqlalchemy import select
from sqlalchemy.orm import Session, load_only

from app.core.errors import not_found
from app.models import Analysis
from app.repositories.locking import lock_owned

_SUMMARY = load_only(
    Analysis.role, Analysis.filename, Analysis.method, Analysis.overall_score, Analysis.ats_score,
    Analysis.keyword_match, Analysis.formatting_score, Analysis.created_at,
)
_NEWEST = Analysis.created_at.desc(), Analysis.id.desc()


def list_for(db: Session, user_id: int) -> list[Analysis]:
    return list(db.scalars(select(Analysis).where(Analysis.user_id == user_id).options(_SUMMARY).order_by(*_NEWEST)))


def latest_for(db: Session, user_id: int) -> Analysis | None:
    return db.scalar(select(Analysis).where(Analysis.user_id == user_id).order_by(*_NEWEST).limit(1))


def get_owned(db: Session, analysis_id: int, user_id: int, *, lock: bool = False) -> Analysis:
    """404 for another user's row too, so ids cannot be probed. Use `lock` before changing it."""
    if lock:
        lock_owned(db, Analysis, analysis_id, user_id, "Analysis")
    analysis = db.get(Analysis, analysis_id, populate_existing=lock)
    if analysis is None or analysis.user_id != user_id:
        raise not_found("Analysis")
    return analysis
