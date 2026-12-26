from fastapi import APIRouter

from app.api.deps import CurrentUser, DbSession
from app.services.ai.client import usage_for

router = APIRouter(prefix="/ai", tags=["ai"])


@router.get("/usage")
def usage(user: CurrentUser, db: DbSession):
    """The signed-in user's AI requests in the last 30 days, with an estimated cost at list prices."""
    return usage_for(db, user.id)
