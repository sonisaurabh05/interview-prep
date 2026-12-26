"""Problems found in the audit before deployment. Several only failed on PostgreSQL."""
import logging
import threading

import pytest
from sqlalchemy import text

from app.models.user import initials
from app.services import ai_resume, resume_parser
from app.services.ai import base, client as ai_client
from tests.conftest import PASSWORD
from tests.fake_ai import opening
from tests.test_ai_interviews import ANSWER, start, submit  # noqa: F401  (fixtures)
from tests.test_interviews import URL, complete
from tests.test_interviews import start as start_any


def test_nul_characters_are_removed_everywhere(client, auth, resume_docx, new_user):
    signup = client.post("/api/v1/auth/signup", json={"full_name": "A\x00sha", "email": "n\x00ul@example.com", "password": PASSWORD})
    assert signup.status_code == 201 and signup.json()["user"]["full_name"] == "Asha"
    assert client.post("/api/v1/auth/login", json={"email": "x\x00@example.com", "password": "whatever"}).status_code == 401
    interview = start_any(client, auth).json()["interview"]
    saved = client.put(f"{URL}/{interview['id']}/questions/{interview['questions'][0]['id']}/answer", headers=auth,
                       json={"answer_text": "an\x00 index"})
    assert saved.json()["question"]["answer_text"] == "an index"


def test_nul_in_an_ai_question_is_removed(ai, start):  # noqa: F811
    from app.services.ai import prompts
    question = opening()
    question["question"]["text"] = "How would\x00 you debug this?"
    assert prompts.first_question_model("medium").model_validate(question).question.text == "How would you debug this?"


@pytest.mark.parametrize("name", ["ﬃa ﬃb", "asha example", "ß"])
def test_initials_fit_their_column(name):
    assert 1 <= len(initials(name)) <= 4


def test_ids_too_large_for_the_database_are_not_found(client, auth):
    assert client.get(f"{URL}/{2**31}", headers=auth).status_code == 404
    assert client.get(f"{URL}/{2**31 - 1}", headers=auth).status_code == 404


def test_database_errors_do_not_log_personal_data(db):
    with pytest.raises(Exception) as caught:
        db.execute(text("INSERT INTO missing_table VALUES (:v)"), {"v": "my private answer"})
    assert "my private answer" not in str(caught.value)
    logging.getLogger("test").error("shown", exc_info=caught.value)


def test_resume_parser_gets_no_secrets(monkeypatch):
    monkeypatch.setenv("JWT_SECRET_KEY", "x" * 40)
    monkeypatch.setenv("GEMINI_API_KEY", "secret")
    assert "PATH" in resume_parser._parser_env()
    assert not {"JWT_SECRET_KEY", "GEMINI_API_KEY", "DATABASE_URL"} & resume_parser._parser_env().keys()


def test_limits_are_checked_before_a_resume_is_read(client, auth, ai, resume_docx, monkeypatch):
    upload = client.post("/api/v1/analyses", headers=auth, data={"role": "Web Developer"}, files={"file": ("r.docx", resume_docx)})
    monkeypatch.setattr(ai_client.get_settings(), "ai_daily_calls_per_user", 0)
    monkeypatch.setattr(ai_resume, "extract_text", lambda path: pytest.fail("the file was read"))
    result = client.post(f"/api/v1/analyses/{upload.json()['analysis']['id']}/assessment", headers=auth, json={})
    assert result.json()["analysis"]["ai_status"] == "failed"


def test_one_user_cannot_take_every_ai_slot():
    release, entered = threading.Event(), threading.Barrier(3)

    def hold():
        with ai_client._slot(1):
            entered.wait(5)
            release.wait(5)
    threads = [threading.Thread(target=hold) for _ in range(2)]
    [t.start() for t in threads]
    entered.wait(5)
    try:
        with pytest.raises(base.AIError, match="still running"), ai_client._slot(1):
            pass
        with ai_client._slot(2):  # someone else is not affected
            pass
    finally:
        release.set()
        [t.join() for t in threads]
    assert not ai_client._running


def test_an_interview_with_every_question_skipped_can_be_finished(client, auth, ai, start, submit):  # noqa: F811
    interview = start(count=1)
    submit(interview, "")
    done = complete(client, auth, interview)
    assert done.status_code == 200, done.text
    result = done.json()["interview"]
    assert result["status"] == "completed" and result["overall_score"] is None and result["report"] is None


def test_an_unsubmitted_draft_does_not_block_the_report(client, auth, ai, start, submit):  # noqa: F811
    from tests.fake_ai import REPORT, evaluation, question
    interview = start(count=3)
    ai.will({"evaluation": evaluation(80), "next_question": question()}, REPORT)
    interview = submit(interview, ANSWER)
    client.put(f"{URL}/{interview['id']}/questions/{interview['questions'][-1]['id']}/answer", headers=auth, json={"answer_text": "half a thought"})
    result = complete(client, auth, interview).json()["interview"]
    assert result["overall_score"] == 80 and result["report"] and len(result["questions"]) == 1


def test_limits_can_count_visitors_by_the_hosts_address_header(client, monkeypatch):
    from app.core.config import get_settings
    monkeypatch.setattr(get_settings(), "rate_limit_enabled", True)

    def codes(address, times):
        return [client.post("/api/v1/auth/login", json={"email": "a@example.com", "password": "b"},
                            headers={"CF-Connecting-IP": address}).status_code for _ in range(times)]

    monkeypatch.setattr(get_settings(), "client_ip_header", "CF-Connecting-IP")
    assert codes("203.0.113.1", 11) == [401] * 10 + [429]
    assert codes("203.0.113.2", 1) == [401]  # another visitor is not blocked
    # Without the setting the header is only something a visitor claims.
    monkeypatch.setattr(get_settings(), "client_ip_header", "")
    assert codes("203.0.113.3", 11)[-1] == 429
