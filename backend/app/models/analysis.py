from datetime import datetime

from sqlalchemy import ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, JsonText, utcnow


class Analysis(Base):
    """One resume analysis.

    `method` is "rule_based" for scores computed from the resume text. Rows created
    before the FastAPI migration are "simulated": the old code drew their scores at random.
    """

    __tablename__ = "analyses"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    role: Mapped[str] = mapped_column(String(100))
    filename: Mapped[str] = mapped_column(String(255))
    file_path: Mapped[str | None] = mapped_column(String(500))
    method: Mapped[str] = mapped_column(String(20), default="rule_based")

    overall_score: Mapped[float | None] = mapped_column(default=0)
    ats_score: Mapped[float | None] = mapped_column(default=0)
    keyword_match: Mapped[float | None] = mapped_column(default=0)
    formatting_score: Mapped[float | None] = mapped_column(default=0)

    skills: Mapped[list | None] = mapped_column("skills_json", JsonText, default=list)
    technical_questions: Mapped[list | None] = mapped_column("technical_questions_json", JsonText, default=list)
    hr_questions: Mapped[list | None] = mapped_column("hr_questions_json", JsonText, default=list)
    tips: Mapped[list | None] = mapped_column("tips_json", JsonText, default=list)
    checks: Mapped[list | None] = mapped_column("checks_json", JsonText, default=list)
    plan: Mapped[list | None] = mapped_column("plan_json", JsonText, default=list)
    plan_progress: Mapped[list | None] = mapped_column("plan_progress_json", JsonText, default=list)

    # The AI assessment is optional and separate. It never changes the scores above.
    job_description: Mapped[str | None] = mapped_column(Text)
    ai_status: Mapped[str | None] = mapped_column(String(10))  # pending | done | failed
    ai_error: Mapped[str | None] = mapped_column(String(200))
    ai_started_at: Mapped[datetime | None]
    ai_result: Mapped[dict | None] = mapped_column("ai_json", JsonText)

    created_at: Mapped[datetime | None] = mapped_column(default=utcnow)
    updated_at: Mapped[datetime | None] = mapped_column(default=utcnow, onupdate=utcnow)
