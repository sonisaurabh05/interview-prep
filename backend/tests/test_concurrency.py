"""Simultaneous requests must not lose or corrupt data."""
from concurrent.futures import ThreadPoolExecutor

from app.models import Analysis
from tests.test_interviews import ANSWER, URL, start


def together(*calls):
    with ThreadPoolExecutor(len(calls)) as pool:
        return [f.result() for f in [pool.submit(c) for c in calls]]


def test_plan_days_ticked_together_are_all_kept(client, user, db):
    for _ in range(8):
        row = Analysis(user_id=user["user"]["id"], role="Web Developer", filename="r.pdf",
                       plan=[{"day": i, "focus": "A", "tasks": "B"} for i in range(7)], plan_progress=[False] * 7)
        db.add(row)
        db.commit()
        url = f"/api/v1/analyses/{row.id}/plan-progress"
        tick = lambda day: lambda: client.patch(url, headers=user["headers"], json={"day_index": day, "completed": True})
        assert {r.status_code for r in together(*(tick(d) for d in range(7)))} == {200}
        assert client.get(url.replace("-progress", ""), headers=user["headers"]).json()["days_done"] == 7


def test_answering_while_finishing_never_leaves_an_unscored_answer(client, auth):
    for _ in range(10):
        interview = start(client, auth, question_count=2).json()["interview"]
        url = f"{URL}/{interview['id']}"
        put = lambda i: client.put(f"{url}/questions/{interview['questions'][i]['id']}/answer", headers=auth, json={"answer_text": ANSWER})
        put(0)
        late, first, second = together(
            lambda: put(1), lambda: client.post(f"{url}/complete", headers=auth), lambda: client.post(f"{url}/complete", headers=auth))
        assert late.status_code in (200, 409) and first.status_code == second.status_code == 200
        question = client.get(url, headers=auth).json()["interview"]["questions"][1]
        if late.status_code == 200:
            assert question["answer_text"] == ANSWER and question["evaluation"]
        else:
            assert question["answer_text"] is None and question["status"] == "skipped"


def test_answering_while_deleting(client, auth):
    for _ in range(6):
        interview = start(client, auth, question_count=1).json()["interview"]
        url = f"{URL}/{interview['id']}"
        answered, deleted = together(
            lambda: client.put(f"{url}/questions/{interview['questions'][0]['id']}/answer", headers=auth, json={"answer_text": "x"}),
            lambda: client.delete(url, headers=auth))
        assert deleted.status_code == 200 and answered.status_code in (200, 404)
        assert client.get(url, headers=auth).status_code == 404
