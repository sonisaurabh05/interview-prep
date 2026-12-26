import pytest

from app.models import Analysis
from app.services.resume_analyzer import analyze_resume
from tests.conftest import RESUME_LINES, UPLOADS

URL = "/api/v1/analyses"


def upload(client, headers, data, name="resume.docx", role="Web Developer"):
    return client.post(URL, headers=headers, files={"file": (name, data)}, data={"role": role})


@pytest.fixture
def analysis(client, auth, resume_docx):
    return upload(client, auth, resume_docx).json()["analysis"]


@pytest.mark.parametrize("kind", ["pdf", "docx"])
def test_upload(client, auth, kind, request):
    response = upload(client, auth, request.getfixturevalue(f"resume_{kind}"), f"My Resume.{kind}")
    assert response.status_code == 201
    result = response.json()["analysis"]
    assert result["method"] == "rule_based"
    assert result["filename"] == f"My Resume.{kind}"
    assert result["keyword_match"] == 93, "four skills are shown twice, REST APIs only once"
    assert result["ats_score"] == 100
    assert len(result["technical_questions"]) == len(result["hr_questions"]) == 5
    assert len(result["plan"]) == len(result["plan_progress"]) == 7


def test_scores_follow_from_the_resume_text():
    """Regression: the Flask version drew scores at random."""
    text = "\n".join(RESUME_LINES)
    assert analyze_resume(text, "Web Developer") == analyze_resume(text, "Web Developer")
    without_react = analyze_resume(text.replace("React", "Thing"), "Web Developer")
    skill = next(s for s in without_react["skills"] if s["name"] == "React")
    assert skill["user"] == 0 and skill["mentions"] == 0
    assert without_react["keyword_match"] == 73
    assert "React" in without_react["tips"][0]
    assert without_react["plan"][0]["focus"] == "Close the gap: React"


def test_scoring_a_poor_resume():
    result = analyze_resume("I am looking for a job and I like computers. " * 5, "DevOps Engineer")
    assert (result["overall_score"], result["keyword_match"], result["ats_score"]) == (0, 0, 0)


@pytest.mark.parametrize("name,data,role,status", [
    ("resume.txt", b"hello", "Web Developer", 415),
    ("resume.pdf", b"not really a pdf", "Web Developer", 415),
    ("resume.pdf", b"%PDF-1.4 damaged", "Web Developer", 422),
    ("resume.pdf", b"", "Web Developer", 400),
    ("resume.pdf", b"%PDF-" + b"0" * (5 * 1024 * 1024), "Web Developer", 413),
    ("resume.pdf", b"%PDF-1.4", "Astronaut", 422),
])
def test_bad_uploads_leave_nothing_behind(client, auth, name, data, role, status):
    before = set(UPLOADS.glob("*"))
    response = upload(client, auth, data, name, role)
    assert response.status_code == status and response.json()["error"]
    assert set(UPLOADS.glob("*")) == before
    assert client.get(URL, headers=auth).json()["analyses"] == []


def test_list_and_detail(client, auth, analysis):
    listed = client.get(URL, headers=auth).json()["analyses"]
    assert [a["id"] for a in listed] == [analysis["id"]] and "skills" not in listed[0]
    assert client.get(f"{URL}/{analysis['id']}", headers=auth).json()["analysis"] == analysis
    gap = client.get(f"{URL}/{analysis['id']}/skill-gap", headers=auth).json()
    assert gap["role"] == "Web Developer" and len(gap["skills"]) == 5


def test_plan_progress(client, auth, analysis):
    url = f"{URL}/{analysis['id']}"
    patch = lambda body: client.patch(f"{url}/plan-progress", headers=auth, json=body)
    assert patch({"day_index": 2, "completed": True}).json()["days_done"] == 1
    assert patch({"day_index": 2}).json()["days_done"] == 0
    assert patch({"progress": [True] * 7}).json()["days_done"] == 7
    assert client.get(f"{url}/plan", headers=auth).json()["days_done"] == 7
    for bad in ({}, {"day_index": 7}, {"day_index": -1}, {"progress": [True]}):
        assert patch(bad).status_code == 422


def test_report(client, auth, analysis):
    response = client.get(f"{URL}/{analysis['id']}/report", headers=auth)
    assert response.headers["content-type"] == "application/pdf"
    assert response.content.startswith(b"%PDF-")


def test_rows_from_the_flask_app(client, user, db):
    row = Analysis(
        user_id=user["user"]["id"], role="Software Engineer", filename="old <b>.pdf", method="simulated",
        file_path="C:\\Users\\someone\\uploads\\missing.pdf", overall_score=59,
        skills=[{"name": "SQL", "user": 64, "required": 75}], plan=[{"day": 1, "focus": "A", "tasks": "B"}],
        plan_progress=None, checks=None)
    db.add(row)
    db.commit()
    url, auth = f"{URL}/{row.id}", user["headers"]
    detail = client.get(url, headers=auth).json()["analysis"]
    assert detail["method"] == "simulated" and detail["checks"] == []
    assert client.get(f"{url}/plan", headers=auth).json()["progress"] == [False]
    assert client.get(f"{url}/report", headers=auth).status_code == 200
    assert client.delete(url, headers=auth).status_code == 200


def test_delete_removes_the_file(client, auth, analysis, db):
    path = UPLOADS / db.get(Analysis, analysis["id"]).file_path
    assert path.is_file()
    assert client.delete(f"{URL}/{analysis['id']}", headers=auth).status_code == 200
    assert not path.exists()
    assert client.get(f"{URL}/{analysis['id']}", headers=auth).status_code == 404


def test_other_users_cannot_reach_an_analysis(client, analysis, new_user):
    other, url = new_user()["headers"], f"{URL}/{analysis['id']}"
    for path in ("", "/plan", "/skill-gap", "/report"):
        assert client.get(url + path, headers=other).status_code == 404
    assert client.patch(f"{url}/plan-progress", headers=other, json={"day_index": 0}).status_code == 404
    assert client.delete(url, headers=other).status_code == 404
