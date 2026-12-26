"""An AI assessment of a resume. Separate from the keyword checks, and never mixed into their scores."""
import re

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import AppError
from app.db.base import utcnow
from app.models import Analysis
from app.repositories import analyses as repo
from app.services import storage
from app.services.ai import client, prompts
from app.services.ai.base import AIError, not_configured
from app.services.ai.factory import get_provider
from app.services.claims import DONE, FAILED, PENDING, is_running
from app.services.resume_parser import UnreadableResume, extract_text


def redact(text: str) -> str:
    """Remove what the assessment does not need. A name cannot be found reliably, so it may remain."""
    text = re.sub(r"(?<![\w.+-])[\w.+-]+@[\w-]+\.[\w.-]+", "[email]", text)
    text = re.sub(r"(?:https?://|www\.)\S+|\b(?:linkedin|github|gitlab)\.com/\S+", "[link]", text, flags=re.IGNORECASE)

    def phone(match: re.Match) -> str:
        groups = re.findall(r"\d+", match.group())
        years = [g for g in groups if re.fullmatch(r"(?:19|20)\d\d", g)]
        # "2019-2023" and "01.2019 - 03.2023" are dates, which the assessment needs.
        is_dates = years and all(g in years or len(g) <= 2 for g in groups)
        return match.group() if is_dates or len("".join(groups)) < 10 else "[phone]"
    return re.sub(r"(?<![\d,])[+(]{0,2}\d[\d ().\-+]{8,}\d(?![\d,])", phone, text)


def _plain(text: str) -> str:
    return " ".join(re.findall(r"[a-z0-9+#.%]+", text.lower()))


def assess(db: Session, analysis: Analysis, job_description: str) -> Analysis:
    """Needs a locked analysis."""
    provider = get_provider()
    if provider is None:
        raise not_configured()
    if is_running(analysis.ai_status, analysis.ai_started_at):
        raise AppError(409, "This resume is being assessed")
    path = storage.stored_path(storage.resume_dir(), analysis.file_path)
    if path is None:
        raise AppError(409, "The uploaded file is no longer here. Upload your resume again for an AI assessment.")
    analysis.ai_started_at = claimed = utcnow()
    analysis.ai_status, analysis.ai_error = PENDING, None
    analysis.job_description = job_description or None
    ids, role = (analysis.id, analysis.user_id), analysis.role
    db.commit()

    result, error = None, None
    try:
        client.check_allowed(ids[1], provider)  # before the slow reading of the file
        text = redact(extract_text(path))
        limit = get_settings().ai_max_input_chars
        data = {"role": role, "job_description": job_description or None, "resume": text[:limit]}
        found = client.generate(ids[1], "resume", prompts.RESUME, data, prompts.ResumeAssessment)
        result = found.model_dump() | {"method": provider.name, "model": provider.model, "truncated": len(text) > limit,
                                       "used_job_description": bool(job_description)}
        # A model can invent quotes. Show only those that really are in the resume.
        plain = _plain(text)
        for skill in result["technical_skills"]:
            quote = _plain(skill["evidence"])
            if not quote or quote not in plain:
                skill["evidence"] = skill["level"] = None
    except AIError as exc:
        error = exc.message
    except UnreadableResume as exc:
        error = str(exc)

    analysis = repo.get_owned(db, *ids, lock=True)
    if analysis.ai_started_at == claimed:
        analysis.ai_status, analysis.ai_error = (FAILED, error) if error else (DONE, None)
        if result:  # a failed retry keeps the earlier assessment
            analysis.ai_result = result
    db.commit()
    return analysis
