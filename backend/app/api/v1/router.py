from fastapi import APIRouter
from sqlalchemy import text

from app.api.deps import DbSession
from app.api.v1 import ai, analyses, auth, interviews, progress, questions, users

api_router = APIRouter(prefix="/api/v1")
for module in (auth, users, questions, interviews, analyses, progress, ai):
    api_router.include_router(module.router)


@api_router.get("/health", tags=["health"])
def health(db: DbSession):
    db.execute(text("SELECT 1"))
    return {"status": "ok"}
