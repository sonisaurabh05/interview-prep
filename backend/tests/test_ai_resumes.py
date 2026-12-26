"""The AI assessment of a resume, next to the rule-based checks."""
import httpx
import pytest

from app.models import Analysis
from app.services.ai_resume import redact
from tests.conftest import UPLOADS
from tests.fake_ai import DAILY_QUOTA
from tests.test_analyses import URL, upload

RESULT = {
    "summary": "A solid junior profile.", "role_match_score": 72, "skills_score": 75, "experience_score": 60, "relevance_score": 80,
    "technical_skills": [
        {"name": "React", "level": "strong", "evidence": "Built a React and JavaScript dashboard used by 1,200+ customers"},
        {"name": "Rust", "level": "strong", "evidence": "Wrote an operating system in Rust"}],
    "relevant_experience": ["Built a dashboard."], "missing_skills": [{"name": "Testing", "importance": "useful", "reason": "Not shown."}],
    "improvements": [{"issue": "No dates.", "suggestion": "Add them."}],
}


@pytest.fixture
def analysis(client, auth, resume_docx):
    return upload(client, auth, resume_docx).json()["analysis"]


@pytest.fixture
def assess(client, auth, analysis):
    return lambda **body: client.post(f"{URL}/{analysis['id']}/assessment", headers=auth, json=body)


def test_upload_alone_uses_no_ai(ai, analysis):
    assert analysis["ai_status"] is None and analysis["ai_result"] is None and ai.requests == []


def test_assessment_with_a_job_description(client, auth, ai, analysis, assess):
    ai.will(RESULT)
    result = assess(job_description="React developer").json()["analysis"]
    assert result["ai_status"] == "done" and result["ai_result"]["role_match_score"] == 72
    assert result["ai_result"]["method"] == "gemini" and result["ai_result"]["used_job_description"] is True
    assert ai.data()["job_description"] == "React developer" and ai.data()["role"] == "Web Developer"
    for key in ("overall_score", "keyword_match", "ats_score", "method", "skills"):
        assert result[key] == analysis[key], "the rule-based scores stay as they were"
    assert client.get(f"{URL}/{analysis['id']}/report", headers=auth).content.startswith(b"%PDF-")


def test_contact_details_are_not_sent(ai, assess):
    ai.will(RESULT)
    assess()
    sent = ai.requests[0].content.decode()
    assert "asha@example.com" not in sent and "98765" not in sent
    assert "[email]" in sent and "1,200+ customers" in sent


@pytest.mark.parametrize("text,expected", [
    ("a.b@mail.co.in", "[email]"), ("+91 98765 43210", "[phone]"), ("(022) 2345-6789", "[phone]"), ("9876543210", "[phone]"),
    ("+91 98765 43210 (022) 2345-6789", "[phone]"), ("98765-43210 +1 (415) 555-0100", "[phone]"),
    ("https://x.com/me linkedin.com/in/me", "[link] [link]"),
    ("2019-2023", "2019-2023"), ("2015 - 2019 2019-2023", "2015 - 2019 2019-2023"), ("01.2019 - 03.2023", "01.2019 - 03.2023"),
    ("1,200 users, 40%, 1,000,000,000 rows", "1,200 users, 40%, 1,000,000,000 rows"),
])
def test_redaction(text, expected):
    assert redact(text) == expected


def test_invented_quotes_are_removed(ai, assess):
    ai.will(RESULT)
    skills = assess().json()["analysis"]["ai_result"]["technical_skills"]
    assert skills[0]["evidence"].startswith("Built a React") and skills[1]["evidence"] is None
    assert skills[1]["level"] is None  # a claim without proof is not "strong"


def test_long_resumes_are_shortened_and_marked(ai, assess, monkeypatch):
    from app.core.config import get_settings
    monkeypatch.setattr(get_settings(), "ai_max_input_chars", 100)
    ai.will(RESULT)
    assert assess().json()["analysis"]["ai_result"]["truncated"] is True and len(ai.data()["resume"]) == 100


@pytest.mark.parametrize("steps,message", [
    ([httpx.ReadTimeout("slow")], "took too long"), ([DAILY_QUOTA], "free AI quota is used up"), ([{**RESULT, "skills_score": -1}] * 2, "could not use"),
])
def test_failures_are_shown_and_can_be_retried(ai, assess, steps, message):
    from app.services.ai import client as ai_client
    ai.will(*steps)
    failed = assess().json()["analysis"]
    assert failed["ai_status"] == "failed" and message in failed["ai_error"] and failed["ai_result"] is None
    ai_client._paused.clear()
    ai.will(RESULT)
    assert assess().json()["analysis"]["ai_status"] == "done"


def test_not_set_up(assess):
    assert assess().status_code == 503


def test_missing_file(client, auth, ai, analysis, assess, db):
    (UPLOADS / db.get(Analysis, analysis["id"]).file_path).unlink()
    assert assess().status_code == 409 and ai.requests == []


def test_limits_and_ownership(client, ai, analysis, assess, new_user):
    assert assess(job_description="x" * 8001).status_code == 422
    other = client.post(f"{URL}/{analysis['id']}/assessment", headers=new_user()["headers"], json={})
    assert other.status_code == 404 and ai.requests == []
