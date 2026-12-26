from typing import Annotated, Literal

from fastapi import APIRouter, Query, UploadFile
from fastapi.responses import FileResponse

from app.api.deps import CurrentUser, DbSession, RowId
from app.core.config import get_settings
from app.core.errors import AppError, not_found
from app.models import InterviewSession
from app.repositories import interviews as repo
from app.schemas.common import Category
from app.schemas.interview import AnswerIn, InterviewCreate, InterviewEnvelope, InterviewList, QuestionEnvelope
from app.schemas.user import MessageOut
from app.services import ai_interview, storage
from app.services import interview_service as service

router = APIRouter(prefix="/interviews", tags=["interviews"])


@router.post("", response_model=InterviewEnvelope, status_code=201)
def create_interview(data: InterviewCreate, user: CurrentUser, db: DbSession):
    """Start an interview. `mode` "bank" uses fixed questions, and close matches fill in if too few fit.

    `mode` "ai" writes the first question now, and each next one after an answer is submitted.
    """
    create = ai_interview.create if data.mode == "ai" else service.create
    return {"interview": service.detail(db, create(db, user, data))}


@router.get("", response_model=InterviewList)
def list_interviews(
    user: CurrentUser, db: DbSession,
    status: Literal["in_progress", "completed"] | None = None,
    category: Category | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0, le=1_000_000)] = 0,
):
    rows, total = repo.page_for(db, user.id, status=status, category=category, limit=limit, offset=offset)
    return {"interviews": [service.summary(i) for i in rows], "total": total}


@router.get("/{interview_id}", response_model=InterviewEnvelope)
def get_interview(interview_id: RowId, user: CurrentUser, db: DbSession):
    return {"interview": service.detail(db, repo.get_owned(db, interview_id, user.id))}


@router.delete("/{interview_id}", response_model=MessageOut)
def delete_interview(interview_id: RowId, user: CurrentUser, db: DbSession):
    service.delete(db, repo.get_owned(db, interview_id, user.id, lock=True))
    return {"message": "Interview deleted"}


@router.put("/{interview_id}/questions/{question_id}/answer", response_model=QuestionEnvelope)
def save_answer(interview_id: RowId, question_id: RowId, data: AnswerIn, user: CurrentUser, db: DbSession):
    question = service.open_question(repo.get_owned(db, interview_id, user.id, lock=True), question_id)
    service.answer(db, question, data)
    return {"question": service.question_out(question)}


@router.put("/{interview_id}/questions/{question_id}/audio", response_model=QuestionEnvelope)
def save_audio(interview_id: RowId, question_id: RowId, file: UploadFile, user: CurrentUser, db: DbSession):
    """Store a recording. It is kept for playback only: nothing transcribes or analyses it."""
    mime = (file.content_type or "").split(";")[0].strip().lower()
    if mime not in storage.AUDIO_TYPES:
        raise AppError(415, "Unsupported audio format")
    data = storage.read_limited(file.file, get_settings().max_audio_mb)
    if not storage.is_audio(data, mime):
        raise AppError(415, "This file is not a valid recording")
    question = service.open_question(repo.get_owned(db, interview_id, user.id, lock=True), question_id)
    service.attach_audio(db, question, data, mime)
    return {"question": service.question_out(question)}


@router.get("/{interview_id}/questions/{question_id}/audio", response_class=FileResponse)
def get_audio(interview_id: RowId, question_id: RowId, user: CurrentUser, db: DbSession):
    question = service.find_question(repo.get_owned(db, interview_id, user.id), question_id)
    path = storage.audio_dir() / question.audio_file if question.audio_file else None
    if path is None or not path.is_file():
        raise not_found("Recording")
    return FileResponse(path, media_type=question.audio_mime)


@router.delete("/{interview_id}/questions/{question_id}/audio", response_model=QuestionEnvelope)
def delete_audio(interview_id: RowId, question_id: RowId, user: CurrentUser, db: DbSession):
    question = service.open_question(repo.get_owned(db, interview_id, user.id, lock=True), question_id)
    service.remove_audio(db, question)
    return {"question": service.question_out(question)}


@router.post("/{interview_id}/complete", response_model=InterviewEnvelope)
def complete_interview(interview_id: RowId, user: CurrentUser, db: DbSession):
    """Finish the interview and evaluate its written answers."""
    interview = repo.get_owned(db, interview_id, user.id, lock=True)
    if interview.mode == "ai":
        interview = ai_interview.complete(db, interview)
    else:
        service.complete(db, interview)
    return {"interview": service.detail(db, interview)}


@router.post("/{interview_id}/questions/{question_id}/submit", response_model=InterviewEnvelope)
def submit_answer(interview_id: RowId, question_id: RowId, data: AnswerIn, user: CurrentUser, db: DbSession):
    """AI interviews: evaluate the answer and get the next question. An empty answer skips.

    If the AI fails, the answer is still saved and the question's `evaluation_status` is "failed".
    Send the same request again to retry.
    """
    interview = _ai_interview(repo.get_owned(db, interview_id, user.id, lock=True))
    question = service.open_question(interview, question_id)
    return {"interview": service.detail(db, ai_interview.submit(db, interview, question, data))}


@router.post("/{interview_id}/questions/{question_id}/evaluate", response_model=InterviewEnvelope)
def evaluate_again(interview_id: RowId, question_id: RowId, user: CurrentUser, db: DbSession):
    """AI interviews: retry an evaluation that failed, once the interview is finished."""
    interview = _ai_interview(repo.get_owned(db, interview_id, user.id, lock=True))
    question = service.find_question(interview, question_id)
    return {"interview": service.detail(db, ai_interview.evaluate_again(db, interview, question))}


@router.post("/{interview_id}/report", response_model=InterviewEnvelope)
def write_report(interview_id: RowId, user: CurrentUser, db: DbSession):
    """AI interviews: write the final report, if that failed when the interview was finished."""
    interview = _ai_interview(repo.get_owned(db, interview_id, user.id, lock=True))
    return {"interview": service.detail(db, ai_interview.write_report(db, interview))}


def _ai_interview(interview: InterviewSession) -> InterviewSession:
    if interview.mode != "ai":
        raise AppError(409, "This interview uses the question bank, not AI")
    return interview
