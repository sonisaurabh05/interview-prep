"""A scripted stand-in for the Gemini API. No request leaves the computer."""
import itertools
import json

import httpx

_numbers = itertools.count(1)


def evaluation(score=70, technical=True, **changes):
    result = {"accuracy_note": "Mostly right.", "verdict": "complete", "understanding": score, "relevance": score, "clarity": score,
              "communication": score, "structure": score, "strengths": ["You measured first."], "weaknesses": ["No numbers."],
              "missing_concepts": ["Query plan"], "improvements": ["Name the tool."], "sample_answer": "First I would measure.",
              "overall_score": score}
    return result | ({"technical_accuracy": score} if technical else {}) | changes


def question(**changes):
    n = next(_numbers)
    words = f"alpha{n} bravo{n} charlie{n} delta{n} echo{n}"
    return {"kind": "main", "difficulty": "medium", "topic": f"Topic {n}", "text": f"How would you handle {words}?"} | changes


def opening(**changes):
    return {"topics": ["Databases", "APIs", "Caching"], "question": question(**changes)}


REPORT = {"summary": "You explain ideas well.", "readiness": "nearly_ready", "strengths": ["Clear"], "weaknesses": ["Depth"],
          "study_topics": [{"topic": "Indexes", "reason": "You left them out."}], "next_steps": ["Practise aloud."]}


def reply(data, finish="STOP", **usage) -> httpx.Response:
    text = data if isinstance(data, str) else json.dumps(data)
    return httpx.Response(200, json={
        "candidates": [{"content": {"parts": [{"text": "hidden reasoning", "thought": True}, {"text": text}]}, "finishReason": finish}],
        "usageMetadata": {"promptTokenCount": 1000, "candidatesTokenCount": 300, "thoughtsTokenCount": 200} | usage})


def failure(status, code="ERROR", details=()) -> httpx.Response:
    return httpx.Response(status, json={"error": {"code": status, "status": code, "details": list(details),
                                                  "message": "secret provider text with test-key-123"}})


DAILY_QUOTA = failure(429, "RESOURCE_EXHAUSTED", [
    {"@type": "type.googleapis.com/google.rpc.QuotaFailure",
     "violations": [{"quotaId": "GenerateRequestsPerDayPerProjectPerModel-FreeTier"}]},
    {"@type": "type.googleapis.com/google.rpc.RetryInfo", "retryDelay": "31s"}])
MINUTE_QUOTA = failure(429, "RESOURCE_EXHAUSTED", [
    {"@type": "type.googleapis.com/google.rpc.QuotaFailure",
     "violations": [{"quotaId": "GenerateRequestsPerMinutePerProjectPerModel-FreeTier"}]},
    {"@type": "type.googleapis.com/google.rpc.RetryInfo", "retryDelay": "31s"}])


class FakeGemini:
    """Plays back `script` in order: an answer (dict or text), a Response, an exception, or a function."""

    def __init__(self):
        self.script, self.requests = [], []

    def will(self, *steps):
        self.script.extend(steps)
        return self

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        assert self.script, "the application made an AI request that the test did not expect"
        step = self.script.pop(0)
        if callable(step) and not isinstance(step, httpx.Response):
            step = step(request)
        if isinstance(step, Exception):
            raise step
        return step if isinstance(step, httpx.Response) else reply(step)

    def body(self, index=-1) -> dict:
        return json.loads(self.requests[index].content)

    def data(self, index=-1) -> dict:
        """What the application told the model."""
        return json.loads(self.body(index)["contents"][0]["parts"][0]["text"])

    def schema(self, index=-1) -> dict:
        return self.body(index)["generationConfig"]["responseJsonSchema"]
