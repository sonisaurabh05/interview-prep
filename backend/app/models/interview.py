from datetime import datetime

from sqlalchemy import ForeignKey, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, JsonText, utcnow


class InterviewSession(Base):
    __tablename__ = "interview_sessions"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    role: Mapped[str] = mapped_column(String(100))
    category: Mapped[str] = mapped_column(String(30))
    difficulty: Mapped[str] = mapped_column(String(10))
    experience_level: Mapped[str] = mapped_column(String(10))
    tech_stack: Mapped[list] = mapped_column("tech_stack_json", JsonText, default=list)

    status: Mapped[str] = mapped_column(String(15), default="in_progress")  # in_progress | completed
    evaluator: Mapped[str] = mapped_column(String(20), default="rule_based")
    overall_score: Mapped[float | None]
    dimension_scores: Mapped[dict | None] = mapped_column("dimension_scores_json", JsonText)

    # "bank": fixed questions, scored by rules. "ai": a language model asks and evaluates.
    mode: Mapped[str] = mapped_column(String(10), default="bank", server_default="bank")
    planned_count: Mapped[int | None]  # AI interviews create their questions one at a time
    topics: Mapped[list | None] = mapped_column("topics_json", JsonText)
    report_status: Mapped[str | None] = mapped_column(String(10))  # pending | done | failed
    report_error: Mapped[str | None] = mapped_column(String(200))
    report_started_at: Mapped[datetime | None]
    report: Mapped[dict | None] = mapped_column("report_json", JsonText)

    created_at: Mapped[datetime] = mapped_column(default=utcnow)
    completed_at: Mapped[datetime | None]

    questions: Mapped[list["InterviewQuestion"]] = relationship(
        back_populates="session", cascade="all, delete-orphan", order_by="InterviewQuestion.position"
    )


class InterviewQuestion(Base):
    """A question as it was asked, with the user's answer and its evaluation."""

    __tablename__ = "interview_questions"
    __table_args__ = (UniqueConstraint("session_id", "position"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    session_id: Mapped[int] = mapped_column(
        ForeignKey("interview_sessions.id", ondelete="CASCADE"), index=True
    )
    position: Mapped[int]
    question_key: Mapped[str] = mapped_column(String(60))
    text: Mapped[str] = mapped_column(Text)
    topic: Mapped[str] = mapped_column(String(60))
    category: Mapped[str] = mapped_column(String(30))
    difficulty: Mapped[str] = mapped_column(String(10))
    concepts: Mapped[list] = mapped_column("concepts_json", JsonText, default=list)

    status: Mapped[str] = mapped_column(String(10), default="pending")  # pending | answered | skipped
    answer_text: Mapped[str | None] = mapped_column(Text)
    duration_seconds: Mapped[int | None]
    audio_file: Mapped[str | None] = mapped_column(String(80))
    audio_mime: Mapped[str | None] = mapped_column(String(40))
    score: Mapped[float | None]
    evaluation: Mapped[dict | None] = mapped_column("evaluation_json", JsonText)
    answered_at: Mapped[datetime | None]

    kind: Mapped[str] = mapped_column(String(10), default="main", server_default="main")  # main | follow_up
    # AI interviews only: pending | done | failed
    evaluation_status: Mapped[str | None] = mapped_column(String(10))
    evaluation_error: Mapped[str | None] = mapped_column(String(200))
    evaluation_started_at: Mapped[datetime | None]

    session: Mapped[InterviewSession] = relationship(back_populates="questions")
