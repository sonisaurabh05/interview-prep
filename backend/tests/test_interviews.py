import pytest

from tests.conftest import UPLOADS

URL = "/api/v1/interviews"
WEBM, OGG, MP4 = b"\x1a\x45\xdf\xa3", b"OggS", b"\x00\x00\x00\x18ftypmp42"
ANSWER = (
    "The first thing I would do is measure, because guessing wastes time. For example, in my last project a page "
    "took 4 seconds, so I profiled it and found a missing index. As a result, the query dropped to 50 milliseconds. "
    "Then I added a cache for the common case, and finally I set an alert so that we would notice a regression."
)


def start(client, headers, **overrides):
    return client.post(URL, headers=headers, json={
        "role": "Software Engineer", "category": "technical", "difficulty": "medium",
        "experience_level": "mid", "tech_stack": ["SQL"], "question_count": 3, **overrides})


@pytest.fixture
def interview(client, auth):
    return start(client, auth).json()["interview"]


def answer(client, headers, interview, index, text=ANSWER, **extra):
    question = interview["questions"][index]["id"]
    return client.put(f"{URL}/{interview['id']}/questions/{question}/answer", headers=headers,
                      json={"answer_text": text, **extra})


def complete(client, headers, interview):
    return client.post(f"{URL}/{interview['id']}/complete", headers=headers)


def test_catalog_is_public(client):
    body = client.get("/api/v1/catalog").json()
    assert len(body["roles"]) == 9 and len(body["categories"]) == 5
    assert body["ai"] == {"enabled": False, "provider": None, "label": None, "free_tier": False}


def test_browse_questions(client, auth):
    params = {"role": "Web Developer", "category": "technical", "difficulty": "easy"}
    questions = client.get("/api/v1/questions", headers=auth, params=params).json()["questions"]
    assert questions and all(q["difficulty"] == "easy" for q in questions)
    assert client.get("/api/v1/questions", params=params).status_code == 401


def test_create_uses_the_chosen_options(client, auth, interview):
    assert interview["status"] == "in_progress" and interview["question_count"] == 3
    assert {q["difficulty"] for q in interview["questions"]} == {"medium"}
    # Both medium SQL questions for this role come first, thanks to the chosen stack.
    assert {"Databases"} <= {q["topic"] for q in interview["questions"]}
    assert "concepts" not in interview["questions"][0], "expected concepts must not leak before the answer"


def test_next_interview_avoids_recent_questions(client, auth):
    first, second = (start(client, auth, category="hr", question_count=2).json()["interview"] for _ in range(2))
    assert not {q["text"] for q in first["questions"]} & {q["text"] for q in second["questions"]}


@pytest.mark.parametrize("overrides", [
    {"role": "Astronaut"}, {"category": "karaoke"}, {"difficulty": "extreme"}, {"question_count": 0},
    {"question_count": 11}, {"role": "Product Manager", "category": "coding"},
])
def test_invalid_setup(client, auth, overrides):
    assert start(client, auth, **overrides).status_code == 422


def test_full_interview(client, auth, interview):
    saved = answer(client, auth, interview, 0, duration_seconds=75).json()["question"]
    assert saved["status"] == "answered" and saved["duration_seconds"] == 75
    assert saved["score"] is None and saved["evaluation"] is None
    assert answer(client, auth, interview, 1, "  ").json()["question"]["status"] == "skipped"

    body = complete(client, auth, interview).json()["interview"]
    assert body["status"] == "completed" and body["evaluator"] == "rule_based" and body["answered_count"] == 1
    scores = [q["score"] for q in body["questions"]]
    assert scores[0] > 0 and scores[1:] == [0, 0]
    assert body["overall_score"] == pytest.approx(scores[0] / 3, abs=0.1)
    dimensions = {d["key"]: d["score"] for d in body["questions"][0]["evaluation"]["dimensions"]}
    assert dimensions["technical_accuracy"] is None, "rules cannot judge accuracy, so it must not be scored"

    assert answer(client, auth, interview, 1).status_code == 409
    assert complete(client, auth, interview).json()["interview"]["completed_at"] == body["completed_at"]


def test_cannot_finish_without_an_answer(client, auth, interview):
    assert complete(client, auth, interview).status_code == 409
    answer(client, auth, interview, 0, "")
    assert complete(client, auth, interview).status_code == 409


def test_audio(client, auth, interview, new_user):
    question = interview["questions"][0]["id"]
    url = f"{URL}/{interview['id']}/questions/{question}/audio"
    put = lambda data, mime: client.put(url, headers=auth, files={"file": ("a", data, mime)})
    assert put(b"abc", "text/html").status_code == 415
    assert put(WEBM + b"first", "audio/webm;codecs=opus").json()["question"]["has_audio"] is True
    assert put(WEBM + b"second", "audio/webm").status_code == 200
    response = client.get(url, headers=auth)
    assert response.content == WEBM + b"second" and response.headers["content-type"] == "audio/webm"
    assert client.get(url, headers=new_user()["headers"]).status_code == 404

    # A recording with no text cannot be evaluated, so the interview is finished but unscored.
    body = complete(client, auth, interview).json()["interview"]
    assert body["overall_score"] is None and body["questions"][0]["score"] is None

    files = set((UPLOADS / "audio").glob("*"))
    assert client.delete(f"{URL}/{interview['id']}", headers=auth).status_code == 200
    assert len(files - set((UPLOADS / "audio").glob("*"))) == 1


def test_remove_audio(client, auth, interview):
    url = f"{URL}/{interview['id']}/questions/{interview['questions'][0]['id']}/audio"
    client.put(url, headers=auth, files={"file": ("a", OGG, "audio/ogg")})
    assert client.delete(url, headers=auth).json()["question"]["status"] == "pending"
    assert client.get(url, headers=auth).status_code == 404


def test_list_and_filters(client, auth, interview):
    start(client, auth, category="hr")
    answer(client, auth, interview, 0)
    complete(client, auth, interview)
    get = lambda **params: client.get(URL, headers=auth, params=params).json()
    assert get()["total"] == 2 and len(get(limit=1)["interviews"]) == 1
    assert [i["id"] for i in get(status="completed")["interviews"]] == [interview["id"]]
    assert get(category="hr")["total"] == 1


def test_other_users_cannot_reach_an_interview(client, interview, new_user):
    other = new_user()["headers"]
    assert client.get(f"{URL}/{interview['id']}", headers=other).status_code == 404
    assert answer(client, other, interview, 0).status_code == 404
    assert complete(client, other, interview).status_code == 404
    assert client.delete(f"{URL}/{interview['id']}", headers=other).status_code == 404
    assert client.get(URL, headers=other).json()["total"] == 0


def test_progress_and_dashboard(client, auth, resume_docx):
    empty = client.get("/api/v1/progress", headers=auth).json()
    assert empty["totals"]["interviews"] == 0 and empty["totals"]["average_score"] is None
    assert empty["recommendations"] == []
    dashboard = client.get("/api/v1/dashboard", headers=auth).json()
    assert dashboard["resume"] is None and dashboard["unfinished_interview"] is None

    finished = []
    for text in ("No idea.", ANSWER):
        interview = start(client, auth, question_count=1).json()["interview"]
        answer(client, auth, interview, 0, text)
        finished.append(complete(client, auth, interview).json()["interview"])
    assert finished[0]["comparison"] is None
    assert finished[1]["comparison"]["previous_id"] == finished[0]["id"]
    assert finished[1]["comparison"]["change"] > 0

    progress = client.get("/api/v1/progress", headers=auth).json()
    assert progress["totals"]["interviews"] == 2 and progress["totals"]["change"] > 0
    assert [t["id"] for t in progress["trend"]] == [i["id"] for i in finished]
    assert progress["categories"][0]["category"] == "technical"
    assert progress["weaknesses"] and progress["recommendations"]

    unfinished = start(client, auth).json()["interview"]
    client.post("/api/v1/analyses", headers=auth, files={"file": ("r.docx", resume_docx)}, data={"role": "Web Developer"})
    dashboard = client.get("/api/v1/dashboard", headers=auth).json()
    assert dashboard["unfinished_interview"]["id"] == unfinished["id"]
    assert len(dashboard["recent_interviews"]) == 2
    assert dashboard["resume"]["method"] == "rule_based" and len(dashboard["resume"]["plan_progress"]) == 7
