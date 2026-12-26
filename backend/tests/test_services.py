import pytest

from app.data.question_bank import CATEGORIES, QUESTIONS, ROLES
from app.services.evaluator import AnswerContext, RuleBasedEvaluator
from app.services.question_service import questions_for
from app.services.resume_analyzer import ROLE_SKILLS
from app.services.text_match import count_any

CONCEPTS = ["index|indexes", "query plan|explain", "caching|cache", "joins|join"]


def evaluate(answer, category="technical", concepts=CONCEPTS):
    return RuleBasedEvaluator().evaluate_answer(AnswerContext("Q", category, answer, concepts))


def scores(evaluation):
    return {d.key: d.score for d in evaluation.dimensions}


def test_question_bank_is_consistent():
    assert len({q.key for q in QUESTIONS}) == len(QUESTIONS)
    assert set(ROLE_SKILLS) == set(ROLES)
    for role in ROLES:
        for category in ("technical", "hr", "behavioral"):
            assert len(questions_for(role, category)) >= 5
    for q in QUESTIONS:
        assert q.category in CATEGORIES
        assert bool(q.concepts) == (q.category not in ("hr", "behavioral"))


def test_better_answers_score_higher():
    good = evaluate(
        "First I read the query plan, because it shows where the time goes. For example, a report that took 8 seconds "
        "was scanning 2 million rows. Then I added an index on the filter column and rewrote two joins. As a result it "
        "ran in 90 milliseconds. Finally, I would cache the result, since the data changes once a day.")
    weak = evaluate("I guess you could maybe add an index or something, basically.")
    assert good.score > 85 > 40 > weak.score
    assert good.concepts_missed == [] and "query plan" in weak.concepts_missed


@pytest.mark.parametrize("text", ["ok", "?!", "123"])
def test_trivial_answers_score_near_zero(text):
    assert evaluate(text).score <= 5


def test_fluent_but_off_topic_answers_score_low():
    result = evaluate("First I met the team, because trust matters. For example, we had lunch 3 times in a week. As a result "
                      "we worked well together. Then we agreed on goals, and finally we celebrated the launch with everyone.")
    assert scores(result)["concepts"] == 0 and result.score < 25


def test_accuracy_is_never_claimed():
    result = evaluate("Caching an index makes the query plan explain the joins. " * 5)
    accuracy = next(d for d in result.dimensions if d.key == "technical_accuracy")
    assert accuracy.score is None and "Not assessed" in accuracy.summary


def test_star_structure_is_detected():
    story = ("While I was an intern, our team had two weeks to ship. I was responsible for the login page. The API kept "
             "failing, so I wrote a mock server and I asked the backend team for a contract. As a result we shipped on time.")
    assert scores(evaluate(story, "behavioral", []))["structure"] == 100
    assert scores(evaluate("I am a hard worker and I always do my best for everyone. " * 5, "behavioral", []))["structure"] < 50


def test_fillers_and_hedges_lower_the_score():
    plain = "The team agreed on a plan and we followed it closely until the release went out to customers. " * 4
    noisy = plain + "Um, basically I guess maybe it was, you know, probably fine. I think, not sure."
    assert scores(evaluate(noisy, "hr", []))["clarity"] < scores(evaluate(plain, "hr", []))["clarity"]
    assert scores(evaluate(noisy, "hr", []))["confidence"] < scores(evaluate(plain, "hr", []))["confidence"]


def test_keyword_matching():
    assert count_any("several indexes and an index", ["index"]) == 2
    assert count_any("the iceberg", ["ice"]) == 0
    assert count_any("ci/cd and c++", ["ci/cd"]) == 1
    assert count_any("built a rest api", ["api", "rest api"]) == 1, "one place in the text is one mention"
