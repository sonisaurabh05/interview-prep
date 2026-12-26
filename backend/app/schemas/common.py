from datetime import datetime
from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, PlainSerializer, model_validator

from app.data.question_bank import ROLES

# Datetimes are stored as naive UTC. The "Z" stops browsers reading them as local time.
UtcDatetime = Annotated[datetime, PlainSerializer(lambda d: d.isoformat(timespec="seconds") + "Z", return_type=str)]


def without_nul(data):
    """PostgreSQL cannot store the NUL character, which text copied from a PDF can contain."""
    if isinstance(data, dict):
        return {k: v.replace("\x00", "") if isinstance(v, str) else v for k, v in data.items()}
    return data


class Input(BaseModel):
    """Base of every request body."""

    _clean = model_validator(mode="before")(without_nul)


def _known_role(value: str) -> str:
    if value not in ROLES:
        raise ValueError(f"Unsupported role. Choose one of: {', '.join(ROLES)}")
    return value


Role = Annotated[str, AfterValidator(_known_role)]
Category = Literal["technical", "hr", "behavioral", "coding", "system_design"]
Difficulty = Literal["easy", "medium", "hard"]
ExperienceLevel = Literal["entry", "mid", "senior"]
