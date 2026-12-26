"""Progress statistics, all derived from completed interviews."""
from collections import defaultdict
from statistics import mean

from app.core.numbers import round_half_up
from app.data.question_bank import CATEGORIES
from app.models import InterviewSession
from app.services.question_service import questions_for

STRONG, WEAK = 75, 60

DIMENSION_ADVICE = {
    "concepts": "Before writing an answer, list the four or five ideas it must mention.",
    "content": "Add a concrete example with a specific figure to each answer.",
    "structure": "Plan the shape of each answer first. For behavioral questions, use STAR.",
    "clarity": "Keep sentences under 25 words and cut filler words.",
    "technical_accuracy": "Check the facts behind each weak answer before you practise it again.",
    "understanding": "Explain why something works, not only what it is called.",
    "relevance": "Answer the exact question in your first sentence, then add detail.",
    "communication": "Say it aloud once before writing, and support each claim with one example.",
    "confidence": "Replace hedging such as “I think” with direct statements.",
}


def _average(values) -> int | None:
    values = list(values)
    return round_half_up(mean(values)) if values else None


def _grouped(pairs: list[tuple[str, float]]) -> dict[str, list[float]]:
    groups: dict[str, list[float]] = defaultdict(list)
    for key, value in pairs:
        groups[key].append(value)
    return groups


def split_by_mode(interviews: list[InterviewSession], wanted: str | None) -> tuple[str, list[InterviewSession], dict]:
    """AI scores and rule-based scores mean different things, so they are never averaged together.

    Without a choice, AI interviews are shown as soon as there is one.
    """
    counts = {mode: sum(i.mode == mode for i in interviews) for mode in ("ai", "bank")}
    mode = wanted or ("ai" if counts["ai"] else "bank")
    return mode, [i for i in interviews if i.mode == mode], counts


def build_progress(interviews: list[InterviewSession], target_role: str | None) -> dict:
    """`interviews` must be completed ones of the same mode, oldest first."""
    scored = [i for i in interviews if i.overall_score is not None]
    questions = [q for i in interviews for q in i.questions]

    topics = [
        {"topic": topic, "average": _average(scores), "answers": len(scores)}
        for topic, scores in _grouped([(q.topic, q.score) for q in questions if q.score is not None]).items()
    ]
    topics.sort(key=lambda t: (-t["average"], t["topic"]))
    categories = [
        {"category": key, "label": CATEGORIES[key], "average": _average(scores), "interviews": len(scores)}
        for key, scores in _grouped([(i.category, i.overall_score) for i in scored]).items()
    ]
    categories.sort(key=lambda c: -c["average"])

    labels: dict[str, str] = {}
    pairs = []
    for i in scored:
        for key, d in (i.dimension_scores or {}).items():
            labels[key] = d["label"]
            if d["score"] is not None:
                pairs.append((key, d["score"]))
    grouped = _grouped(pairs)
    dimensions = [
        {"key": key, "label": label, "average": _average(grouped.get(key, []))} for key, label in labels.items()
    ]

    return {
        "totals": {
            "interviews": len(interviews),
            "questions_answered": sum(q.status == "answered" for q in questions),
            "average_score": _average(i.overall_score for i in scored),
            "best_score": round_half_up(max(i.overall_score for i in scored)) if scored else None,
            "change": _change(scored),
        },
        "trend": [
            {"id": i.id, "date": i.completed_at.isoformat(timespec="seconds") + "Z", "score": round_half_up(i.overall_score),
             "role": i.role, "category": i.category}
            for i in scored
        ],
        "categories": categories,
        "topics": topics,
        "strengths": [t for t in topics if t["average"] >= STRONG][:5],
        "weaknesses": sorted((t for t in topics if t["average"] < WEAK), key=lambda t: t["average"])[:5],
        "dimensions": dimensions,
        "recommendations": _recommendations(scored, topics, dimensions, target_role),
    }


def _change(scored: list[InterviewSession]) -> int | None:
    """Average of the last three interviews minus the average of the up to three before them."""
    if len(scored) < 2:
        return None
    size = min(3, len(scored) // 2)
    recent, earlier = scored[-size:], scored[-2 * size:-size]
    return round_half_up(mean(i.overall_score for i in recent) - mean(i.overall_score for i in earlier))


def _recommendations(scored, topics, dimensions, target_role) -> list[dict]:
    if not scored:
        return []
    latest = scored[-1]
    items = []
    weak_topics = sorted((t for t in topics if t["average"] < WEAK), key=lambda t: t["average"])
    if weak_topics:
        names = " and ".join(t["topic"] for t in weak_topics[:2])
        items.append({"title": f"Revisit {names}",
                      "detail": f"Your lowest topic average is {weak_topics[0]['average']}%.",
                      "category": None})
    assessed = [d for d in dimensions if d["average"] is not None]
    if assessed:
        lowest = min(assessed, key=lambda d: d["average"])
        if lowest["average"] < STRONG:
            items.append({"title": f"Work on {lowest['label'].lower()}",
                          "detail": DIMENSION_ADVICE.get(lowest["key"], f"Your average is {lowest['average']}%."),
                          "category": None})
    practised = {i.category for i in scored}
    role = target_role or latest.role
    unpractised = [c for c in CATEGORIES if c not in practised and questions_for(role, c)]
    if unpractised:
        label = CATEGORIES[unpractised[0]]
        items.append({"title": f"Try a {label if label == 'HR' else label.lower()} interview".replace("a HR", "an HR"),
                      "detail": "You have not practised this type yet.", "category": unpractised[0]})
    if not items:
        items.append({"title": "Raise the difficulty", "detail": "You are scoring well across the board.",
                      "category": latest.category})
    return items
