import re
from pathlib import Path, PureWindowsPath
from typing import Annotated

from fastapi import APIRouter, Depends, Form, Response, UploadFile

from app.api.deps import CurrentUser, DbSession, RowId
from app.core.config import get_settings
from app.core.errors import AppError
from app.core.rate_limit import RateLimit
from app.models import Analysis
from app.repositories import analyses as repo
from app.schemas.analysis import (
    AnalysisEnvelope, AnalysisList, AssessmentIn, PlanOut, PlanProgressOut, PlanProgressUpdate, SkillGapOut,
)
from app.schemas.common import Role
from app.schemas.user import MessageOut
from app.services import ai_resume, storage
from app.services.report import build_report
from app.services.resume_analyzer import analyze_resume
from app.services.resume_parser import SIGNATURES, UnreadableResume, extract_text

router = APIRouter(prefix="/analyses", tags=["resume analyses"])


def _progress(analysis: Analysis) -> list[bool]:
    """One flag per plan day, even if the stored list has a different length."""
    stored = [bool(v) for v in analysis.plan_progress or []]
    total = len(analysis.plan or [])
    return (stored + [False] * total)[:total]


@router.post("", response_model=AnalysisEnvelope, status_code=201, dependencies=[Depends(RateLimit(20, 60))])
def upload_resume(file: UploadFile, role: Annotated[Role, Form()], user: CurrentUser, db: DbSession):
    """Upload a PDF or DOCX resume and analyse it with rule-based checks."""
    filename = PureWindowsPath((file.filename or "").replace("\x00", "")).name[:255]
    suffix = Path(filename).suffix.lower()
    if suffix not in SIGNATURES:
        raise AppError(415, "Only PDF and DOCX files are supported")
    data = storage.read_limited(file.file, get_settings().max_resume_mb)
    if not data.startswith(SIGNATURES[suffix]):
        raise AppError(415, f"This file is not a valid {suffix[1:].upper()}")

    user_id = user.id
    db.commit()  # give the connection back: reading the file can take 20 seconds
    path = storage.save(storage.resume_dir(), data, suffix)
    try:
        results = analyze_resume(extract_text(path), role)
        analysis = Analysis(user_id=user_id, role=role, filename=filename, file_path=path.name, **results)
        db.add(analysis)
        db.commit()
    except Exception as exc:
        path.unlink(missing_ok=True)
        if isinstance(exc, UnreadableResume):
            raise AppError(422, str(exc)) from exc
        raise
    return {"analysis": analysis}


@router.get("", response_model=AnalysisList)
def list_analyses(user: CurrentUser, db: DbSession):
    return {"analyses": repo.list_for(db, user.id)}


@router.get("/{analysis_id}", response_model=AnalysisEnvelope)
def get_analysis(analysis_id: RowId, user: CurrentUser, db: DbSession):
    return {"analysis": repo.get_owned(db, analysis_id, user.id)}


@router.post("/{analysis_id}/assessment", response_model=AnalysisEnvelope)
def assess_resume(analysis_id: RowId, data: AssessmentIn, user: CurrentUser, db: DbSession):
    """Ask the AI to assess this resume, against a job description if you send one.

    The text goes to the configured provider, without email addresses, phone numbers and links.
    The rule-based scores stay as they are. If the AI fails, `ai_status` is "failed".
    """
    analysis = repo.get_owned(db, analysis_id, user.id, lock=True)
    return {"analysis": ai_resume.assess(db, analysis, data.job_description)}


@router.get("/{analysis_id}/skill-gap", response_model=SkillGapOut)
def skill_gap(analysis_id: RowId, user: CurrentUser, db: DbSession):
    analysis = repo.get_owned(db, analysis_id, user.id)
    skills = analysis.skills or []
    weak = [s["name"] for s in skills if s["user"] < s["required"]]
    recommendation = (f"Focus on improving: {', '.join(weak)}." if weak
                      else "Your resume shows evidence of every core skill for this role.")
    return {"role": analysis.role, "method": analysis.method, "skills": skills, "recommendation": recommendation}


@router.get("/{analysis_id}/plan", response_model=PlanOut)
def get_plan(analysis_id: RowId, user: CurrentUser, db: DbSession):
    analysis = repo.get_owned(db, analysis_id, user.id)
    progress = _progress(analysis)
    return {"plan": analysis.plan or [], "progress": progress,
            "days_done": sum(progress), "total_days": len(progress)}


@router.patch("/{analysis_id}/plan-progress", response_model=PlanProgressOut)
def update_plan_progress(analysis_id: RowId, data: PlanProgressUpdate, user: CurrentUser, db: DbSession):
    analysis = repo.get_owned(db, analysis_id, user.id, lock=True)
    progress = _progress(analysis)
    if data.progress is not None:
        if len(data.progress) != len(progress):
            raise AppError(422, f"This plan has {len(progress)} days")
        progress = data.progress
    else:
        if not 0 <= data.day_index < len(progress):
            raise AppError(422, "This plan has no such day")
        progress[data.day_index] = not progress[data.day_index] if data.completed is None else data.completed
    analysis.plan_progress = list(progress)
    db.commit()
    return {"progress": progress, "days_done": sum(progress), "total_days": len(progress)}


@router.get("/{analysis_id}/report", response_class=Response, responses={200: {"content": {"application/pdf": {}}}})
def download_report(analysis_id: RowId, user: CurrentUser, db: DbSession):
    analysis = repo.get_owned(db, analysis_id, user.id)
    slug = re.sub(r"[^a-z0-9]+", "-", analysis.role.lower()).strip("-")
    return Response(build_report(analysis), media_type="application/pdf", headers={
        "Content-Disposition": f'attachment; filename="interview-prep-{slug}-{analysis.id}.pdf"'})


@router.delete("/{analysis_id}", response_model=MessageOut)
def delete_analysis(analysis_id: RowId, user: CurrentUser, db: DbSession):
    """Delete an analysis together with its uploaded resume."""
    analysis = repo.get_owned(db, analysis_id, user.id, lock=True)
    stored = analysis.file_path
    db.delete(analysis)
    db.commit()
    storage.remove(storage.resume_dir(), stored)
    return {"message": "Analysis deleted"}
