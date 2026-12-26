from datetime import datetime

from sqlalchemy import ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, utcnow


class AICall(Base):
    """One request to an AI provider, for limits and cost. It never stores prompts or answers."""

    __tablename__ = "ai_calls"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    operation: Mapped[str] = mapped_column(String(30))
    provider: Mapped[str] = mapped_column(String(20))
    model: Mapped[str] = mapped_column(String(80))
    outcome: Mapped[str] = mapped_column(String(30))  # "ok" or an AIError code
    input_tokens: Mapped[int]
    output_tokens: Mapped[int]
    estimated_cost_usd: Mapped[float | None]
    duration_ms: Mapped[int]
    created_at: Mapped[datetime] = mapped_column(default=utcnow, index=True)
