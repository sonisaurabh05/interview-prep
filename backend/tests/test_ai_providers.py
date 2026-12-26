"""The provider layer: requests, failures, limits, free-tier rules and usage records."""
import json
from datetime import date

import httpx
import pytest
from pydantic import SecretStr
from sqlalchemy import delete, select

from app.core.config import get_settings
from app.models import AICall
from app.services.ai import client as ai_client
from app.services.ai import factory, prompts, providers
from app.services.ai.base import AIError, Prompt
from app.services.ai.pricing import estimate_cost
from app.services.ai.schema import output_schema
from tests.fake_ai import DAILY_QUOTA, MINUTE_QUOTA, REPORT, failure, reply

PROMPT = Prompt("system text", "user text", {"type": "object"}, 500)


@pytest.fixture
def ask(ai, user):
    return lambda: ai_client.generate(user["user"]["id"], "report", "system", {"a": "ü"}, prompts.InterviewReport)


def calls(db, user):
    return list(db.scalars(select(AICall).where(AICall.user_id == user["user"]["id"]).order_by(AICall.id)))


def provider(cls, response, seen=None):
    def handle(request):
        if seen is not None:
            seen.append(request)
        return httpx.Response(200, json=response) if isinstance(response, dict) else response
    providers.transport = httpx.MockTransport(handle)
    return cls("the-key", "some-model", 45, "low")


# ── Each provider's format ──

def test_gemini_request(ai, ask):
    ai.will(REPORT)
    assert ask().readiness == "nearly_ready"
    request, body = ai.requests[0], ai.body()
    assert str(request.url) == "https://generativelanguage.googleapis.com/v1beta/models/gemini-3.5-flash-lite:generateContent"
    assert request.headers["x-goog-api-key"] == "test-key-123"
    assert body["generationConfig"] == {
        "responseMimeType": "application/json", "responseJsonSchema": output_schema(prompts.InterviewReport),
        "maxOutputTokens": 4096, "thinkingConfig": {"thinkingLevel": "LOW"}}
    assert ai.data() == {"a": "ü"}


def test_openai_format():
    seen = []
    result = provider(providers.OpenAIProvider, {
        "status": "completed", "usage": {"input_tokens": 5, "output_tokens": 7},
        "output": [{"type": "reasoning"}, {"type": "message", "content": [{"type": "output_text", "text": "{}"}]}]}, seen).complete(PROMPT)
    assert (result.text, result.input_tokens, result.output_tokens) == ("{}", 5, 7)
    body = json.loads(seen[0].content)
    assert seen[0].headers["authorization"] == "Bearer the-key" and seen[0].url.path == "/v1/responses"
    assert body["store"] is False and body["text"]["format"]["strict"] is True and body["max_output_tokens"] == 500


def test_claude_format():
    seen = []
    result = provider(providers.ClaudeProvider, {
        "stop_reason": "end_turn", "usage": {"input_tokens": 5, "cache_read_input_tokens": 2, "output_tokens": 7},
        "content": [{"type": "thinking", "thinking": ""}, {"type": "text", "text": "{}"}]}, seen).complete(PROMPT)
    assert (result.text, result.input_tokens, result.output_tokens) == ("{}", 7, 7)
    body = json.loads(seen[0].content)
    assert seen[0].headers["x-api-key"] == "the-key" and body["output_config"]["format"]["type"] == "json_schema"


@pytest.mark.parametrize("cls,response,code", [
    (providers.GeminiProvider, {"promptFeedback": {"blockReason": "SAFETY"}}, "blocked"),
    (providers.GeminiProvider, {"candidates": [{"finishReason": "SAFETY"}]}, "blocked"),
    (providers.GeminiProvider, {"candidates": [{"finishReason": "MAX_TOKENS", "content": {}}]}, "truncated"),
    (providers.GeminiProvider, {}, "empty"),
    (providers.GeminiProvider, {"candidates": "nonsense"}, "invalid_response"),
    (providers.OpenAIProvider, {"status": "completed", "output": [{"type": "message", "content": [{"type": "refusal", "refusal": "no"}]}]}, "blocked"),
    (providers.OpenAIProvider, {"status": "incomplete", "incomplete_details": {"reason": "max_output_tokens"}, "output": []}, "truncated"),
    (providers.ClaudeProvider, {"stop_reason": "refusal", "content": []}, "blocked"),
    (providers.ClaudeProvider, {"stop_reason": "max_tokens", "content": []}, "truncated"),
    (providers.ClaudeProvider, {"unexpected": True}, "invalid_response"),
    (providers.ClaudeProvider, httpx.Response(200, text="<html>"), "invalid_response"),
    (providers.ClaudeProvider, httpx.Response(529, json={"type": "error", "error": {"type": "overloaded_error"}}), "unavailable"),
    (providers.OpenAIProvider, httpx.Response(401, json={"error": {"code": "invalid_api_key"}}), "bad_credentials"),
    (providers.OpenAIProvider, httpx.Response(429, json={"error": {"code": "rate_limit_exceeded"}}), "rate_limited"),
])
def test_unusable_responses(cls, response, code):
    with pytest.raises(AIError) as error:
        provider(cls, response).complete(PROMPT)
    assert error.value.code == code


def test_schema_uses_only_what_every_provider_accepts():
    model = prompts.turn_model(prompts.TechnicalEvaluation, prompts.question_model(("main", "follow_up"), ("easy", "medium")))

    def walk(node):
        assert set(node) <= {"type", "enum", "description", "anyOf", "items", "properties", "required", "additionalProperties"}
        if node.get("type") == "object":
            assert node["additionalProperties"] is False and node["required"] == list(node["properties"])
        for child in [*node.get("properties", {}).values(), *([node["items"]] if "items" in node else [])]:
            walk(child)
    walk(output_schema(model))
    walk(output_schema(prompts.ResumeAssessment))


# ── Failures ──

@pytest.mark.parametrize("bad", [
    "not json", "{}", {**REPORT, "readiness": "maybe"}, {**REPORT, "summary": "  "}, reply(REPORT, finish="MAX_TOKENS"), failure(503), failure(500),
    httpx.ConnectError("no route"),
])
def test_one_retry_after_a_bad_answer(ai, ask, db, user, bad):
    ai.will(bad, REPORT)
    assert ask().readiness == "nearly_ready"
    assert [c.outcome == "ok" for c in calls(db, user)] == [False, True]


def test_it_gives_up_after_the_retry_and_records_the_tokens(ai, ask, db, user):
    ai.will("not json", "still not json")
    with pytest.raises(AIError) as error:
        ask()
    assert error.value.message == "The AI gave an answer we could not use. Please try again."
    assert [(c.outcome, c.input_tokens, c.output_tokens) for c in calls(db, user)] == [("invalid_json", 1000, 500)] * 2


@pytest.mark.parametrize("step,code", [
    (httpx.ReadTimeout("slow"), "timeout"), (failure(400, "INVALID_ARGUMENT"), "bad_request"), (failure(404), "bad_request"),
    (failure(403, "PERMISSION_DENIED"), "bad_credentials"), (failure(400, "INVALID_ARGUMENT", [{"reason": "API_KEY_INVALID"}]), "bad_credentials"),
    (reply("", finish="SAFETY"), "blocked"),
])
def test_failures_that_a_retry_cannot_fix(ai, ask, step, code):
    ai.will(step)
    with pytest.raises(AIError) as error:
        ask()
    assert error.value.code == code and len(ai.requests) == 1
    assert "secret" not in error.value.message and "test-key" not in error.value.message


def test_provider_errors_are_not_logged_word_for_word(ai, ask, caplog, monkeypatch):
    import logging
    monkeypatch.setattr(logging.getLogger("app"), "propagate", True)
    caplog.set_level("DEBUG")
    ai.will(failure(500), failure(500))
    with pytest.raises(AIError):
        ask()
    assert "test-key-123" not in caplog.text and "test-key-123" not in str([r.__dict__ for r in caplog.records])


# ── Free tier and limits ──

def test_daily_free_quota_is_explained_and_not_hammered(ai, ask, db, user):
    ai.will(DAILY_QUOTA)
    for _ in range(3):
        with pytest.raises(AIError) as error:
            ask()
        assert error.value.code == "quota_exhausted" and error.value.status_code == 429
        assert "free AI quota is used up" in error.value.message and "midnight Pacific" in error.value.message
    assert len(ai.requests) == 1, "no further requests while the quota is known to be used up"
    assert len(calls(db, user)) == 1


def test_minute_limit_pauses_only_for_as_long_as_google_asks(ai, ask, monkeypatch):
    ai.will(MINUTE_QUOTA, REPORT)
    with pytest.raises(AIError, match="31 seconds"):
        ask()
    with pytest.raises(AIError):
        ask()
    now = ai_client.time.monotonic()
    monkeypatch.setattr(ai_client.time, "monotonic", lambda: now + 32)
    assert ask().readiness == "nearly_ready"


def test_seconds_until_reset():
    assert 0 < providers.seconds_until_pacific_midnight() <= 25 * 3600


@pytest.mark.parametrize("name,model,key,free_only,enabled", [
    ("gemini", "", "k", True, True), ("gemini", "gemini-3.5-flash-lite", "k", True, True),
    ("gemini", "gemini-4-argon", "k", True, False), ("openai", "", "k", True, False), ("claude", "", "k", True, False),
    ("openai", "", "k", False, True), ("claude", "", "k", False, True), ("gemini", "", "", True, False), ("none", "", "k", True, False),
])
def test_only_free_models_unless_allowed(monkeypatch, name, model, key, free_only, enabled):
    settings = get_settings()
    for field, value in {"ai_provider": name, "ai_model": model, "ai_free_tier_only": free_only, "gemini_api_key": SecretStr(key),
                         "openai_api_key": SecretStr(key), "anthropic_api_key": SecretStr(key)}.items():
        monkeypatch.setattr(settings, field, value)
    assert (factory.get_provider() is not None) is enabled
    assert factory.ai_status()["enabled"] is enabled


def test_free_tier_is_the_default():
    from app.core.config import Settings
    assert Settings.model_fields["ai_free_tier_only"].default is True
    assert factory.DEFAULT_MODELS["gemini"] in factory.FREE_TIER_MODELS


def test_daily_limit_per_user(ai, ask, monkeypatch):
    monkeypatch.setattr(get_settings(), "ai_daily_calls_per_user", 1)
    ai.will(REPORT)
    ask()
    with pytest.raises(AIError) as error:
        ask()
    assert error.value.code == "user_limit" and len(ai.requests) == 1


@pytest.mark.parametrize("free_only,stopped", [(False, True), (True, False)])
def test_budget_applies_to_paid_use_only(ai, ask, db, monkeypatch, free_only, stopped):
    db.execute(delete(AICall))  # the budget covers the whole server, so other tests' calls would count
    db.commit()
    monkeypatch.setattr(get_settings(), "ai_free_tier_only", free_only)
    monkeypatch.setattr(get_settings(), "ai_daily_budget_usd", 0.000001)
    ai.will(REPORT, REPORT)
    ask()
    if stopped:
        with pytest.raises(AIError, match="budget"):
            ask()
    else:
        ask()


def test_cost_estimates(monkeypatch):
    assert estimate_cost("gemini-3.8-flash", 1_000_000, 1_000_000, date(2026, 12, 31)) == 4.5
    assert estimate_cost("gemini-3.8-flash", 1_000_000, 1_000_000, date(2027, 1, 1)) == 9
    assert estimate_cost("unknown", 1, 1, date(2027, 1, 1)) is None
    monkeypatch.setattr(get_settings(), "ai_input_price", 1.0)
    monkeypatch.setattr(get_settings(), "ai_output_price", 2.0)
    assert estimate_cost("unknown", 1_000_000, 500_000, date(2027, 1, 1)) == 2


def test_usage_report(client, ai, ask, user, new_user):
    ai.will("bad", REPORT)
    ask()
    usage = client.get("/api/v1/ai/usage", headers=user["headers"]).json()
    assert (usage["calls"], usage["input_tokens"], usage["output_tokens"], usage["calls_today"]) == (2, 2000, 1000, 2)
    assert usage["free_tier"] is True and usage["estimated_cost_usd"] > 0 and usage["cost_incomplete"] is False
    assert client.get("/api/v1/ai/usage", headers=new_user()["headers"]).json()["calls"] == 0


def test_nothing_public_reveals_the_key(client, ai):
    body = client.get("/api/v1/catalog").text + client.get("/openapi.json").text
    assert "test-key-123" not in body
    assert client.get("/api/v1/catalog").json()["ai"] == {
        "enabled": True, "provider": "gemini", "label": "Google Gemini", "free_tier": True}
