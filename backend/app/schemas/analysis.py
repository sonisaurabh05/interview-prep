from typing import Annotated, Any

from pydantic import BaseModel, BeforeValidator, ConfigDict, StringConstraints, model_validator

from app.schemas.common import Input, UtcDatetime
from app.services.claims import visible_status

ListOrEmpty = Annotated[list[Any], BeforeValidator(lambda v: v or [])]
Score = Annotated[float, BeforeValidator(lambda v: v or 0)]


class AnalysisSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    role: str
    filename: str
    method: str
    overall_score: Score
    ats_score: Score
    keyword_match: Score
    formatting_score: Score
    created_at: UtcDatetime | None


class AnalysisDetail(AnalysisSummary):
    skills: ListOrEmpty
    checks: ListOrEmpty
    technical_questions: ListOrEmpty
    hr_questions: ListOrEmpty
    tips: ListOrEmpty
    plan: ListOrEmpty
    plan_progress: ListOrEmpty
    job_description: str | None
    ai_status: str | None
    ai_error: str | None
    ai_result: dict[str, Any] | None

    @model_validator(mode="before")
    @classmethod
    def _expired_claims_failed(cls, value):
        if hasattr(value, "ai_started_at"):
            status = visible_status(value.ai_status, value.ai_started_at)
            value = {name: getattr(value, name) for name in cls.model_fields} | {"ai_status": status}
        return value


class AssessmentIn(Input):
    job_description: Annotated[str, StringConstraints(strip_whitespace=True, max_length=8000)] = ""


class AnalysisList(BaseModel):
    analyses: list[AnalysisSummary]


class AnalysisEnvelope(BaseModel):
    analysis: AnalysisDetail


class SkillGapOut(BaseModel):
    role: str
    method: str
    skills: list[dict[str, Any]]
    recommendation: str


class PlanOut(BaseModel):
    plan: list[dict[str, Any]]
    progress: list[bool]
    days_done: int
    total_days: int


class PlanProgressUpdate(Input):
    """Send either the whole `progress` array, or one `day_index` with an optional `completed`."""

    progress: list[bool] | None = None
    day_index: int | None = None
    completed: bool | None = None

    @model_validator(mode="after")
    def _one_of(self):
        if self.progress is None and self.day_index is None:
            raise ValueError("Provide 'progress' or 'day_index'")
        return self


class PlanProgressOut(BaseModel):
    progress: list[bool]
    days_done: int
    total_days: int
