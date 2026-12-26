from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

from app.data.question_bank import TECH_STACKS
from app.schemas.common import Category, Difficulty, ExperienceLevel, Input, Role, UtcDatetime


class InterviewCreate(Input):
    role: Role
    category: Category
    difficulty: Difficulty
    experience_level: ExperienceLevel
    tech_stack: list[Annotated[str, StringConstraints(max_length=40)]] = Field(default=[], max_length=10)
    question_count: int = Field(default=5, ge=1, le=10)
    # Never chosen for the caller: asking for "ai" on a server without AI is an error, not a bank interview.
    mode: Literal["bank", "ai"] = "bank"

    @model_validator(mode="after")
    def _stack_belongs_to_role(self):
        self.tech_stack = list(dict.fromkeys(self.tech_stack))
        unknown = [t for t in self.tech_stack if t not in TECH_STACKS[self.role]]
        if unknown:
            raise ValueError(f"Not a technology for {self.role}: {', '.join(unknown)}")
        return self


class AnswerIn(Input):
    """An empty answer marks the question as skipped, unless a recording is attached to it."""

    answer_text: Annotated[str, StringConstraints(strip_whitespace=True, max_length=10_000)] = ""
    duration_seconds: int | None = Field(default=None, ge=0, le=7200)


class QuestionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    position: int
    text: str
    topic: str
    category: str
    difficulty: str
    status: str
    answer_text: str | None
    duration_seconds: int | None
    has_audio: bool
    kind: str
    evaluation_status: str | None
    evaluation_error: str | None
    # Both stay null until the interview is completed.
    score: float | None
    evaluation: dict[str, Any] | None


class InterviewSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    mode: str
    role: str
    category: str
    difficulty: str
    experience_level: str
    tech_stack: list[str]
    status: str
    evaluator: str
    overall_score: float | None
    question_count: int
    answered_count: int
    created_at: UtcDatetime
    completed_at: UtcDatetime | None


class Comparison(BaseModel):
    previous_id: int
    previous_score: float
    change: float


class InterviewDetail(InterviewSummary):
    dimension_scores: dict[str, Any] | None
    comparison: Comparison | None = None
    report: dict[str, Any] | None
    report_status: str | None
    report_error: str | None
    questions: list[QuestionOut]


class InterviewEnvelope(BaseModel):
    interview: InterviewDetail


class InterviewList(BaseModel):
    interviews: list[InterviewSummary]
    total: int


class QuestionEnvelope(BaseModel):
    question: QuestionOut
