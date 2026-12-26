"""Interviews led by a language model: one question at a time, each chosen from the answers so far.

Every AI step works the same way: save and commit the user's input, call the model without
holding a lock, then lock the interview again and store the result. A failed step leaves the
answer saved and marked "failed". It is never scored by the rules instead.
"""
import logging
import re
from statistics import mean

from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.db.base import utcnow
from app.models import InterviewQuestion, InterviewSession, User
from app.repositories import interviews as repo
from app.schemas.interview import AnswerIn, InterviewCreate
from app.services.ai import client, prompts
from app.services.ai.base import AIError, not_configured
from app.services.ai.factory import get_provider
from app.services.claims import DONE, FAILED, PENDING, is_running

logger = logging.getLogger(__name__)

DIMENSIONS = {
    "technical_accuracy": "Technical accuracy", "understanding": "Conceptual understanding", "relevance": "Relevance",
    "clarity": "Clarity", "communication": "Communication", "structure": "Answer structure",
}
FACTUAL = ("technical", "coding", "system_design")  # HR and behavioral answers have no technical accuracy
MAX_FOLLOW_UPS = 2  # in a row, so that one topic cannot fill the interview
EARLIER_ANSWER_CHARS = 700  # earlier answers are context only, and every token is paid for


def _same(a: str, b: str) -> bool:
    words = [set(re.findall(r"[a-z0-9]+", text.lower())) for text in (a, b)]
    return len(words[0] & words[1]) >= 0.85 * max(1, len(words[0] | words[1]))


def _reject_repeats(text: str, asked: list[str]) -> None:
    if any(_same(text, other) for other in asked):
        raise ValueError("the question was already asked")


def _setup(interview: InterviewSession) -> dict:
    return {"role": interview.role, "experience_level": interview.experience_level, "interview_type": interview.category,
            "technology_stack": interview.tech_stack or []}


def _new_question(position: int, category: str, question) -> InterviewQuestion:
    return InterviewQuestion(position=position, question_key="ai", kind=question.kind, text=question.text, topic=question.topic,
                             category=category, difficulty=question.difficulty, concepts=[])


# ── Starting ────────────────────────────────────────────────────────────────

def create(db: Session, user: User, data: InterviewCreate) -> InterviewSession:
    provider = get_provider()
    if provider is None:
        raise not_configured()
    user_id, asked = user.id, repo.recent_question_texts(db, user.id, data.role, data.category)
    db.commit()
    opening = client.generate(
        user_id, "first_question", prompts.FIRST_QUESTION,
        {"role": data.role, "experience_level": data.experience_level, "interview_type": data.category,
         "difficulty": data.difficulty, "technology_stack": data.tech_stack, "question_count": data.question_count,
         "already_asked": asked},
        prompts.first_question_model(data.difficulty), lambda result: _reject_repeats(result.question.text, asked))
    interview = InterviewSession(
        user_id=user_id, role=data.role, category=data.category, difficulty=data.difficulty,
        experience_level=data.experience_level, tech_stack=data.tech_stack, mode="ai", evaluator=provider.name,
        planned_count=data.question_count, topics=opening.topics, questions=[_new_question(0, data.category, opening.question)])
    db.add(interview)
    db.commit()
    return interview


# ── Answering ───────────────────────────────────────────────────────────────

def ensure_open(interview: InterviewSession, question: InterviewQuestion) -> None:
    """Only the newest question can change: the ones before it already shaped the interview."""
    if question.evaluation_status == DONE or question is not interview.questions[-1]:
        raise AppError(409, "This answer was already submitted, so it can no longer change")
    if is_running(question.evaluation_status, question.evaluation_started_at):
        raise AppError(409, "This answer is being evaluated")


def submit(db: Session, interview: InterviewSession, question: InterviewQuestion, data: AnswerIn) -> InterviewSession:
    """Evaluate the answer and ask the next question, with one request for both. Needs a locked interview."""
    ensure_open(interview, question)
    is_last = question.position + 1 >= interview.planned_count
    question.answer_text = data.answer_text or None
    if data.duration_seconds is not None:
        question.duration_seconds = data.duration_seconds
    question.status = "answered" if data.answer_text or question.audio_file else "skipped"
    question.answered_at = question.evaluation_started_at = claimed = utcnow()
    question.evaluation_status, question.evaluation_error = PENDING, None
    evaluate, ask = bool(question.answer_text), not is_last
    if not evaluate and not ask:
        _store_turn(interview, question, None)
        db.commit()
        return interview
    request = _turn_request(interview, question, evaluate, ask, repo.recent_question_texts(
        db, interview.user_id, interview.role, interview.category))
    ids = interview.id, interview.user_id, question.id
    db.commit()  # the answer is safe, and the lock is released before the slow part

    try:
        result, error = client.generate(ids[1], "answer" if evaluate else "next_question", *request), None
    except AIError as exc:
        result, error = None, exc
    interview, question = _claimed(db, *ids, claimed)
    if error:
        question.evaluation_status, question.evaluation_error = FAILED, error.message
        if question.status == "skipped":
            question.status = "pending"
    else:
        _store_turn(interview, question, result)
    db.commit()
    return interview


def _claimed(db: Session, interview_id: int, user_id: int, question_id: int, claimed):
    interview = repo.get_owned(db, interview_id, user_id, lock=True)
    question = next((q for q in interview.questions if q.id == question_id), None)
    if question is None or question.evaluation_status != PENDING or question.evaluation_started_at != claimed:
        raise AppError(409, "This answer changed while it was being evaluated. Reload the page to see it.")
    return interview, question


def _turn_request(interview, question, evaluate: bool, ask: bool, recent: list[str]) -> tuple:
    asked = [q.text for q in interview.questions]
    follow_ups = 0
    for q in reversed(interview.questions):
        if q.kind != "follow_up":
            break
        follow_ups += 1
    may_follow_up = evaluate and follow_ups < MAX_FOLLOW_UPS
    level = prompts.LEVELS.index(question.difficulty)
    # A skipped question can only lead to the same level or an easier one.
    reachable = prompts.LEVELS[max(0, level - 1):level + 2 if evaluate else level + 1]
    data = {
        "interview": _setup(interview) | {"topics": interview.topics or [], "question_number": question.position + 1,
                                          "question_count": interview.planned_count},
        "earlier": [_earlier(q) for q in interview.questions if q.position < question.position],
        "current": {"question": question.text, "topic": question.topic, "difficulty": question.difficulty,
                    "answer": question.answer_text or "(skipped)", "seconds_taken": question.duration_seconds},
        **({"already_asked": [*asked, *(t for t in recent if t not in asked)]} if ask else {}),
    }
    next_model = prompts.question_model(("main", "follow_up") if may_follow_up else ("main",), reachable) if ask else None
    model = prompts.turn_model(_evaluation_model(interview) if evaluate else None, next_model)
    check = (lambda result: _reject_repeats(result.next_question.text, asked)) if ask else (lambda result: None)
    return prompts.turn_prompt(evaluate, ask, interview.category in FACTUAL), data, model, check


def _earlier(q: InterviewQuestion) -> dict:
    return {"question": q.text, "topic": q.topic, "difficulty": q.difficulty, "kind": q.kind, "score": q.score,
            "answer": (q.answer_text or f"({q.status})")[:EARLIER_ANSWER_CHARS]}


def _evaluation_model(interview: InterviewSession):
    return prompts.TechnicalEvaluation if interview.category in FACTUAL else prompts.AnswerEvaluation


def _store_turn(interview: InterviewSession, question: InterviewQuestion, result) -> None:
    question.evaluation_status, question.evaluation_error = DONE, None
    if question.answer_text:
        _store_evaluation(interview, question, result.evaluation)
    elif not question.audio_file:
        question.score = 0  # skipped. A recording without text stays unscored: nothing can read it.
    if result is not None and "next_question" in type(result).model_fields:
        interview.questions.append(_new_question(question.position + 1, interview.category, result.next_question))


def _store_evaluation(interview: InterviewSession, question: InterviewQuestion, e: prompts.AnswerEvaluation) -> None:
    provider = get_provider()
    question.score = e.overall_score
    question.evaluation = {
        "method": provider.name if provider else interview.evaluator,
        "model": provider.model if provider else None,
        "score": e.overall_score,
        "dimensions": [{"key": key, "label": label, "score": getattr(e, key), "summary": None}
                       for key, label in DIMENSIONS.items() if hasattr(e, key)],
        **e.model_dump(include={"accuracy_note", "strengths", "weaknesses", "missing_concepts", "improvements", "sample_answer"}),
    }


# ── Finishing ───────────────────────────────────────────────────────────────

def complete(db: Session, interview: InterviewSession) -> InterviewSession:
    """Close the interview, then write its report. Needs a locked interview."""
    if interview.status == "completed":
        return interview
    if any(is_running(q.evaluation_status, q.evaluation_started_at) for q in interview.questions):
        raise AppError(409, "Your last answer is still being evaluated")
    last = interview.questions[-1]
    never_submitted = last.evaluation_status is None and not last.audio_file
    if len(interview.questions) > 1 and never_submitted:
        interview.questions.remove(last)  # finishing early: the page says that an unsubmitted answer does not count
    all_skipped = all(q.status == "skipped" for q in interview.questions)
    if not all_skipped and not any(q.status == "answered" for q in interview.questions):
        raise AppError(409, "Answer at least one question before finishing")
    for q in interview.questions:
        if q.answer_text and q.evaluation_status != DONE:
            q.evaluation_status = FAILED
            q.evaluation_error = q.evaluation_error or "This answer was not submitted for evaluation."
    interview.status, interview.completed_at = "completed", utcnow()
    _score(interview)
    db.commit()
    return write_report(db, repo.get_owned(db, interview.id, interview.user_id, lock=True), after_finishing=True)


def _unevaluated(interview: InterviewSession) -> list[InterviewQuestion]:
    return [q for q in interview.questions if q.answer_text and q.evaluation_status != DONE]


def _score(interview: InterviewSession) -> None:
    """Averages, worked out here rather than by the model. No score until every written answer has one."""
    evaluated = [q for q in interview.questions if q.evaluation]
    ready = evaluated and not _unevaluated(interview)
    interview.overall_score = round(mean(q.score for q in interview.questions if q.score is not None), 1) if ready else None
    values: dict[str, list[int]] = {}
    for q in evaluated:
        for d in q.evaluation["dimensions"]:
            values.setdefault(d["key"], []).append(d["score"])
    interview.dimension_scores = {key: {"label": DIMENSIONS[key], "score": round(mean(scores))} for key, scores in values.items()}


def evaluate_again(db: Session, interview: InterviewSession, question: InterviewQuestion) -> InterviewSession:
    """Retry one evaluation that failed, after the interview ended. Needs a locked interview."""
    if interview.status != "completed":
        raise AppError(409, "Submit this answer in the interview instead")
    if not question.answer_text or question.evaluation_status == DONE:
        raise AppError(409, "This answer does not need an evaluation")
    if is_running(question.evaluation_status, question.evaluation_started_at):
        raise AppError(409, "This answer is being evaluated")
    question.evaluation_started_at = claimed = utcnow()
    question.evaluation_status, question.evaluation_error = PENDING, None
    request = _turn_request(interview, question, True, False, [])
    ids = interview.id, interview.user_id, question.id
    db.commit()
    try:
        result, error = client.generate(ids[1], "answer", *request), None
    except AIError as exc:
        result, error = None, exc
    interview, question = _claimed(db, *ids, claimed)
    if error:
        question.evaluation_status, question.evaluation_error = FAILED, error.message
    else:
        _store_turn(interview, question, result)
        _score(interview)
    db.commit()
    return interview


def write_report(db: Session, interview: InterviewSession, *, after_finishing: bool = False) -> InterviewSession:
    """Summarise a finished interview. Needs a locked interview."""
    if interview.status != "completed":
        raise AppError(409, "Finish the interview first")
    if interview.report_status == DONE:
        return interview
    if is_running(interview.report_status, interview.report_started_at):
        if after_finishing:
            return interview
        raise AppError(409, "The report is being written")
    problem = None
    if _unevaluated(interview):
        problem = "The report needs every written answer to be evaluated first."
    elif not any(q.evaluation for q in interview.questions):
        problem = "The report needs at least one written answer."
    if problem:
        interview.report_status, interview.report_error = FAILED, problem
        db.commit()
        return interview
    interview.report_started_at = claimed = utcnow()
    interview.report_status, interview.report_error = PENDING, None
    data = {"interview": _setup(interview), "questions": [
        {"question": q.text, "topic": q.topic, "difficulty": q.difficulty, "result": q.status, "score": q.score,
         **{k: (q.evaluation or {}).get(k) for k in ("accuracy_note", "strengths", "weaknesses", "missing_concepts") if q.evaluation}}
        for q in interview.questions]}
    ids = interview.id, interview.user_id
    db.commit()
    try:
        report, error = client.generate(ids[1], "report", prompts.REPORT, data, prompts.InterviewReport), None
    except AIError as exc:
        report, error = None, exc
    interview = repo.get_owned(db, *ids, lock=True)
    if interview.report_started_at == claimed:
        interview.report = report.model_dump() if report else None
        interview.report_status, interview.report_error = (FAILED, error.message) if error else (DONE, None)
    db.commit()
    return interview
