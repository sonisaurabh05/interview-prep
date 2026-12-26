"""Resume rules, rounding and statistics on awkward input."""
import subprocess
import sys
import time

import pytest
from sqlalchemy import event

from app.core.numbers import round_half_up
from app.db.base import utcnow
from app.db.session import engine
from app.models import InterviewQuestion, InterviewSession
from app.services.evaluator import AnswerContext, RuleBasedEvaluator
from app.services.progress_service import build_progress
from app.services.resume_analyzer import _headings, _run_checks, analyze_resume
from tests.test_interviews import start


def skill(text, name, role="Web Developer"):
    return next(s for s in analyze_resume(text, role)["skills"] if s["name"] == name)


@pytest.mark.parametrize("text,name,role,mentions", [
    ("Built a REST API", "REST APIs", "Web Developer", 1),
    ("Built RESTful APIs and a GraphQL gateway", "REST APIs", "Web Developer", 2),
    ("She expressed an interest", "Node.js", "Web Developer", 0),
    ("I reacted quickly", "React", "Web Developer", 0),
    ("ReactJS, React.js and React 18", "React", "Web Developer", 3),
    ("HTML5 and CSS3", "HTML/CSS", "Web Developer", 2),
    ("finished swiftly", "Swift/Kotlin", "Mobile Developer", 0),
    ("exposure to exponential growth", "React Native", "Mobile Developer", 0),
    ("wore a helmet", "Kubernetes", "DevOps Engineer", 0),
    ("containerised services with Docker", "Docker", "DevOps Engineer", 2),
    ("PostgreSQL and MySQL", "SQL", "Software Engineer", 2),
    ("personal website", "User Research", "UI/UX Designer", 0),
])
def test_skill_mentions(text, name, role, mentions):
    assert skill(text, name, role)["mentions"] == mentions


@pytest.mark.parametrize("line,section", [
    ("EXPERIENCE & INTERNSHIPS", "Experience"), ("Professional Experience:", "Experience"), ("Work History", "Experience"),
    ("Education and Certifications", "Education"), ("E D U C A T I O N", "Education"),
    ("W O R K   E X P E R I E N C E", "Experience"), ("Projects & Achievements", "Projects"),
    ("Technical Skills", "Skills"), ("Skills: Python, SQL, Docker", "Skills"), ("— PROJECTS —", "Projects"),
])
def test_headings_found(line, section):
    assert section in _headings(f"Asha\n{line}\nsomething else")


@pytest.mark.parametrize("line", [
    "I have experience in teaching people", "and projects", "My education was interrupted.", "Project managers like me",
])
def test_prose_is_not_a_heading(line):
    assert _headings(line) == set()


def test_contact_details_and_figures():
    checks = {c.key: c for c in _run_checks("a.b+c@mail.example.co.in\n(+91) 98765-43210\n2019 - 2023, 1,200+ users, 40%, ₹5 lakh, 3x")}
    assert checks["email"].passed and checks["phone"].passed
    assert checks["numbers"].detail == "4 quantified results"
    assert not {c.key: c for c in _run_checks("2019-2023 2015-2019")}["phone"].passed


@pytest.mark.parametrize("text", ["." * 10_000, "a" * 10_000, "\n" * 9_998 + "a.", " " * 9_998 + "a.", "1" * 10_000, "1. " * 3_333, "x@" * 5_000])
def test_strange_text_is_handled_quickly(text):
    started = time.perf_counter()
    RuleBasedEvaluator().evaluate_answer(AnswerContext("Q", "technical", "a" + text, ["index"]))
    analyze_resume(text * 10, "Web Developer")
    assert time.perf_counter() - started < 1


def test_rounding_matches_the_browser():
    assert [round_half_up(v) for v in (62.5, 63.5, 62.4, -0.5, -1.5, 0)] == [63, 64, 62, 0, -1, 0]


def _finished(score, topic="SQL"):
    return InterviewSession(id=1, role="Software Engineer", category="technical", status="completed", overall_score=score,
                            completed_at=utcnow(), dimension_scores={}, questions=[InterviewQuestion(topic=topic, status="answered", score=score)])


def test_statistics_by_hand():
    stats = build_progress([_finished(62), _finished(63), _finished(None)], None)
    assert stats["totals"] == {"interviews": 3, "questions_answered": 3, "average_score": 63, "best_score": 63, "change": 1}
    assert [t["score"] for t in stats["trend"]] == [62, 63]
    assert stats["topics"] == [{"topic": "SQL", "average": 63, "answers": 2}]


def test_statistics_do_not_load_answers(client, auth):
    start(client, auth)
    statements = []
    listener = lambda conn, cursor, statement, *_: statements.append(statement)
    event.listen(engine, "before_cursor_execute", listener)
    try:
        assert client.get("/api/v1/dashboard", headers=auth).status_code == 200
    finally:
        event.remove(engine, "before_cursor_execute", listener)
    assert len(statements) <= 6
    assert not any("answer_text" in s or "evaluation_json" in s for s in statements)


def test_technologies_must_belong_to_the_role(client, auth):
    assert start(client, auth, tech_stack=["<b>"]).status_code == 422
    assert start(client, auth, tech_stack=["SQL", "SQL"]).json()["interview"]["tech_stack"] == ["SQL"]


@pytest.mark.parametrize("module", ["app.services.evaluator", "app.services.question_service", "app.services.ai.factory"])
def test_modules_import_on_their_own(module):
    """Regression: importing the evaluator first used to fail with a circular import."""
    assert subprocess.run([sys.executable, "-c", f"import {module}"], capture_output=True).returncode == 0
