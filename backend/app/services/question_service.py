"""Picks interview questions from the curated bank."""
import random
from dataclasses import dataclass, field

from app.data.question_bank import QUESTIONS, Question


@dataclass(frozen=True)
class QuestionRequest:
    role: str
    category: str
    difficulty: str
    count: int
    tech_stack: list[str] = field(default_factory=list)
    recently_asked: frozenset[str] = frozenset()


_LEVEL = {"easy": 0, "medium": 1, "hard": 2}


def questions_for(role: str, category: str) -> list[Question]:
    return [q for q in QUESTIONS if q.category == category and (q.roles is None or role in q.roles)]


def pick_questions(request: QuestionRequest) -> list[Question]:
    """Prefers the requested difficulty, then questions not asked recently, then the chosen stack."""
    pool = questions_for(request.role, request.category)
    random.shuffle(pool)
    stack = set(request.tech_stack)
    pool.sort(key=lambda q: (
        abs(_LEVEL[q.difficulty] - _LEVEL[request.difficulty]),
        q.key in request.recently_asked,
        bool(stack) and not stack.intersection(q.tech),
    ))
    return sorted(pool[:request.count], key=lambda q: _LEVEL[q.difficulty])
