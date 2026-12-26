from typing import Literal

from fastapi import APIRouter

from app.api.deps import CurrentUser, DbSession
from app.repositories import analyses, interviews
from app.schemas.analysis import AnalysisSummary
from app.services.interview_service import summary
from app.services.progress_service import build_progress, split_by_mode

router = APIRouter(tags=["progress"])


@router.get("/progress")
def progress(user: CurrentUser, db: DbSession, mode: Literal["ai", "bank"] | None = None):
    """Trends, strengths, weaknesses and recommendations across completed interviews of one mode."""
    mode, chosen, counts = split_by_mode(interviews.completed_for(db, user.id), mode)
    return {"mode": mode, "mode_counts": counts, **build_progress(chosen, user.target_role)}


@router.get("/dashboard")
def dashboard(user: CurrentUser, db: DbSession):
    """Everything the dashboard shows, in one request."""
    completed = interviews.completed_for(db, user.id)
    mode, chosen, counts = split_by_mode(completed, None)
    stats = build_progress(chosen, user.target_role)
    unfinished = interviews.latest_unfinished(db, user.id)
    latest = analyses.latest_for(db, user.id)
    return {
        "mode": mode,
        "mode_counts": counts,
        "totals": stats["totals"],
        "trend": stats["trend"][-12:],
        "recommendations": stats["recommendations"],
        "weaknesses": stats["weaknesses"],
        "recent_interviews": [summary(i) for i in reversed(completed[-5:])],
        "unfinished_interview": summary(unfinished) if unfinished else None,
        "resume": {
            **AnalysisSummary.model_validate(latest).model_dump(),
            "plan": latest.plan or [],
            "plan_progress": ([bool(v) for v in latest.plan_progress or []]
                              + [False] * len(latest.plan or []))[:len(latest.plan or [])],
        } if latest else None,
    }
