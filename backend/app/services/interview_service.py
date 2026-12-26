"""Question-bank interviews with rule-based scores, and what both kinds of interview share.

Interviews led by a language model are in ai_interview.py."""
from statistics import mean

from sqlalchemy.orm import Session

from app.core.errors import AppError, not_found
from app.db.base import utcnow
from app.models import InterviewQuestion, InterviewSession, User
from app.repositories import interviews as repo
from app.schemas.interview import AnswerIn, Comparison, InterviewCreate, InterviewDetail, InterviewSummary, QuestionOut
from app.services import ai_interview, storage
from app.services.claims import visible_status
from app.services.evaluator import AnswerContext, RuleBasedEvaluator
from app.services.question_service import QuestionRequest, pick_questions


def create(db: Session, user: User, data: InterviewCreate) -> InterviewSession:
    questions = pick_questions(QuestionRequest(
        role=data.role, category=data.category, difficulty=data.difficulty,
        count=data.question_count, tech_stack=data.tech_stack,
        recently_asked=repo.recent_question_keys(db, user.id, data.category),
    ))
    if not questions:
        raise AppError(422, f"There are no questions of this type for {data.role} yet. Try another interview type.")
    interview = InterviewSession(
        user_id=user.id, role=data.role, category=data.category, difficulty=data.difficulty,
        experience_level=data.experience_level, tech_stack=data.tech_stack,
        questions=[
            InterviewQuestion(position=i, question_key=q.key, text=q.text, topic=q.topic,
                              category=q.category, difficulty=q.difficulty, concepts=list(q.concepts))
            for i, q in enumerate(questions)
        ],
    )
    db.add(interview)
    db.commit()
    return interview


def open_question(interview: InterviewSession, question_id: int) -> InterviewQuestion:
    question = find_question(interview, question_id)
    if interview.status == "completed":
        raise AppError(409, "This interview is finished, so its answers can no longer change")
    if interview.mode == "ai":
        ai_interview.ensure_open(interview, question)
    return question


def find_question(interview: InterviewSession, question_id: int) -> InterviewQuestion:
    question = next((q for q in interview.questions if q.id == question_id), None)
    if question is None:
        raise not_found("Question")
    return question


def answer(db: Session, question: InterviewQuestion, data: AnswerIn) -> None:
    question.answer_text = data.answer_text or None
    if data.duration_seconds is not None:
        question.duration_seconds = data.duration_seconds
    question.status = "answered" if data.answer_text or question.audio_file else "skipped"
    question.answered_at = utcnow()
    db.commit()


def attach_audio(db: Session, question: InterviewQuestion, data: bytes, mime: str) -> None:
    previous = question.audio_file
    question.audio_file = storage.save(storage.audio_dir(), data, storage.AUDIO_TYPES[mime]).name
    question.audio_mime = mime
    question.status = "answered"
    question.answered_at = utcnow()
    saved = question.audio_file
    try:
        db.commit()
    except Exception:
        storage.remove(storage.audio_dir(), saved)
        raise
    storage.remove(storage.audio_dir(), previous)


def remove_audio(db: Session, question: InterviewQuestion) -> None:
    previous = question.audio_file
    question.audio_file = question.audio_mime = None
    if not question.answer_text and question.status == "answered":
        question.status = "pending"
    db.commit()
    storage.remove(storage.audio_dir(), previous)


def complete(db: Session, interview: InterviewSession) -> None:
    """Evaluate every written answer and score the interview.

    Skipped questions count as zero. A recording without text is left out of the score,
    because nothing can transcribe it yet.
    """
    if interview.status == "completed":
        return
    if not any(q.status == "answered" for q in interview.questions):
        raise AppError(409, "Answer at least one question before finishing")

    evaluator = RuleBasedEvaluator()
    scores: list[float] = []
    by_dimension: dict[str, list[int]] = {}
    labels: dict[str, str] = {}
    for question in interview.questions:
        if question.answer_text:
            result = evaluator.evaluate_answer(AnswerContext(
                question.text, question.category, question.answer_text, question.concepts or []))
            question.score, question.evaluation = result.score, result.as_dict()
            scores.append(result.score)
            for d in result.dimensions:
                labels[d.key] = d.label
                if d.score is not None:
                    by_dimension.setdefault(d.key, []).append(d.score)
        elif not question.audio_file:
            question.status, question.score = "skipped", 0
            scores.append(0)

    has_written_answer = any(q.answer_text for q in interview.questions)
    interview.evaluator = evaluator.name
    interview.overall_score = round(mean(scores), 1) if has_written_answer else None
    interview.dimension_scores = {
        key: {"label": label, "score": round(mean(by_dimension[key])) if key in by_dimension else None}
        for key, label in labels.items()
    }
    interview.status, interview.completed_at = "completed", utcnow()
    db.commit()


def delete(db: Session, interview: InterviewSession) -> None:
    files = [q.audio_file for q in interview.questions if q.audio_file]
    db.delete(interview)
    db.commit()
    for name in files:
        storage.remove(storage.audio_dir(), name)


def _counts(interview: InterviewSession) -> dict:
    asked = len(interview.questions)
    unfinished_ai = interview.mode == "ai" and interview.status == "in_progress"
    return {"question_count": interview.planned_count if unfinished_ai else asked,
            "answered_count": sum(q.status == "answered" for q in interview.questions)}


_SUMMARY_FIELDS = set(InterviewSummary.model_fields) - {"question_count", "answered_count"}


def summary(interview: InterviewSession) -> InterviewSummary:
    return InterviewSummary(**{f: getattr(interview, f) for f in _SUMMARY_FIELDS}, **_counts(interview))


def question_out(question: InterviewQuestion) -> QuestionOut:
    values = {f: getattr(question, f) for f in set(QuestionOut.model_fields) - {"has_audio"}}
    values["evaluation_status"] = visible_status(question.evaluation_status, question.evaluation_started_at)
    if question.session.status != "completed":
        values["score"] = values["evaluation"] = None  # results wait until the end, as in a real interview
    return QuestionOut(**values, has_audio=question.audio_file is not None)


def detail(db: Session, interview: InterviewSession) -> InterviewDetail:
    previous = repo.previous_comparable(db, interview) if interview.overall_score is not None else None
    return InterviewDetail(
        **summary(interview).model_dump(mode="python") | {
            "created_at": interview.created_at, "completed_at": interview.completed_at},
        dimension_scores=interview.dimension_scores,
        report=interview.report, report_error=interview.report_error,
        report_status=visible_status(interview.report_status, interview.report_started_at),
        comparison=Comparison(
            previous_id=previous.id, previous_score=previous.overall_score,
            change=round(interview.overall_score - previous.overall_score, 1),
        ) if previous else None,
        questions=[question_out(q) for q in interview.questions],
    )
