from fastapi import APIRouter

from app.api.deps import CurrentUser
from app.data.question_bank import CATEGORIES, DIFFICULTIES, EXPERIENCE_LEVELS, ROLES, TECH_STACKS
from app.schemas.common import Category, Difficulty, Role
from app.services.ai.factory import ai_status
from app.services.question_service import questions_for

router = APIRouter(tags=["questions"])


def _options(mapping: dict[str, str]) -> list[dict[str, str]]:
    return [{"value": key, "label": label} for key, label in mapping.items()]


@router.get("/catalog")
def catalog():
    """Every option the interview setup form needs. Public."""
    return {
        "roles": [
            {"name": role, "tech_stack": TECH_STACKS[role],
             "question_counts": {c: len(questions_for(role, c)) for c in CATEGORIES}}
            for role in ROLES
        ],
        "categories": _options(CATEGORIES),
        "difficulties": _options(DIFFICULTIES),
        "experience_levels": _options(EXPERIENCE_LEVELS),
        "ai": ai_status(),
    }


@router.get("/questions")
def list_questions(_: CurrentUser, role: Role, category: Category, difficulty: Difficulty | None = None):
    """Browse the question bank."""
    return {"questions": [
        {"key": q.key, "text": q.text, "topic": q.topic, "difficulty": q.difficulty, "tech": list(q.tech)}
        for q in questions_for(role, category) if difficulty in (None, q.difficulty)
    ]}
