"""Gemini, OpenAI and Claude over plain HTTPS.

Keys travel in headers, never in URLs, and provider error texts are never logged or shown,
because they can repeat part of a key or of the user's text.
"""
import logging
import re
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import httpx

from app.services.ai import base
from app.services.ai.base import Completion, Prompt

logger = logging.getLogger(__name__)


def seconds_until_pacific_midnight() -> float:
    """When Google resets its daily quotas."""
    try:
        now = datetime.now(ZoneInfo("America/Los_Angeles"))
    except ZoneInfoNotFoundError:  # Windows without the tzdata package
        return 3600
    midnight = (now + timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
    return (midnight - now).total_seconds()


# Tests replace this, so that the suite can never reach the network.
transport: httpx.BaseTransport | None = None


class _HttpProvider:
    name = label = default_base = ""

    def __init__(self, api_key: str, model: str, timeout: float, reasoning: str, base_url: str = ""):
        self.model = model
        self._key = api_key
        self._reasoning = reasoning
        self._base = (base_url or self.default_base).rstrip("/")
        self._timeout = httpx.Timeout(timeout, connect=min(10, timeout))

    def _headers(self) -> dict[str, str]:
        raise NotImplementedError

    def _request(self, prompt: Prompt) -> tuple[str, dict]:
        raise NotImplementedError

    def _parse(self, body: dict) -> Completion:
        raise NotImplementedError

    def complete(self, prompt: Prompt) -> Completion:
        path, payload = self._request(prompt)
        try:
            with httpx.Client(timeout=self._timeout, transport=transport) as client:
                response = client.post(self._base + path, headers=self._headers(), json=payload)
        except httpx.TimeoutException as exc:
            raise base.timed_out() from exc
        except httpx.HTTPError as exc:
            raise base.unavailable() from exc
        try:
            body = response.json()
        except ValueError as exc:
            raise (base.unavailable() if response.status_code >= 500 else base.unusable("invalid_response")) from exc
        if response.status_code != 200:
            raise self._failure(response.status_code, body)
        try:
            return self._parse(body)
        except (KeyError, IndexError, TypeError, AttributeError) as exc:
            raise base.unusable("invalid_response") from exc

    def _failure(self, status: int, body: object) -> base.AIError:
        error = body.get("error") if isinstance(body, dict) else None
        error = error if isinstance(error, dict) else {}
        kind = str(error.get("code") if isinstance(error.get("code"), str) else error.get("status") or error.get("type") or "")
        logger.warning("ai_provider_error", extra={"provider": self.name, "status": status, "kind": kind[:60]})
        # Gemini reports a bad key as 400.
        if status in (401, 402, 403) or "API_KEY_INVALID" in str(error.get("details", "")):
            return base.rejected_key()
        if status == 429:
            return self._over_quota(error)
        if status == 408 or status >= 500:
            return base.unavailable()
        return base.rejected_request()


    def _over_quota(self, error: dict) -> base.AIError:
        return base.rate_limited(60)


class GeminiProvider(_HttpProvider):
    name, label = "gemini", "Google Gemini"
    default_base = "https://generativelanguage.googleapis.com"

    def _headers(self):
        return {"x-goog-api-key": self._key}

    def _request(self, prompt):
        config = {
            "responseMimeType": "application/json",
            "responseJsonSchema": prompt.schema,
            "maxOutputTokens": prompt.max_output_tokens,
        }
        if not self.model.startswith(("gemini-1", "gemini-2")):  # older models reject this field
            config["thinkingConfig"] = {"thinkingLevel": self._reasoning.upper()}
        return f"/v1beta/models/{self.model}:generateContent", {
            "systemInstruction": {"parts": [{"text": prompt.system}]},
            "contents": [{"role": "user", "parts": [{"text": prompt.user}]}],
            "generationConfig": config,
        }

    def _over_quota(self, error):
        """Google answers 429 both for "slow down" and for "no more today". The details tell which."""
        details = [d for d in error.get("details") or [] if isinstance(d, dict)]
        if "perday" in str([d.get("violations") for d in details]).lower():
            return base.quota_exhausted(seconds_until_pacific_midnight())
        delay = next((m for d in details if (m := re.fullmatch(r"(\d+(?:\.\d+)?)s", str(d.get("retryDelay", ""))))), None)
        return base.rate_limited(float(delay.group(1)) if delay else 60)

    def _parse(self, body):
        usage = body.get("usageMetadata") or {}
        candidates = body.get("candidates") or []
        parts = (candidates[0].get("content") or {}).get("parts") or [] if candidates else []
        done = Completion(
            "".join(p.get("text", "") for p in parts if not p.get("thought")),
            usage.get("promptTokenCount") or 0,
            (usage.get("candidatesTokenCount") or 0) + (usage.get("thoughtsTokenCount") or 0),
        )
        if not candidates:
            raise base.blocked(done) if (body.get("promptFeedback") or {}).get("blockReason") else base.unusable("empty", done)
        reason = candidates[0].get("finishReason")
        if reason == "MAX_TOKENS":
            raise base.unusable("truncated", done)
        if reason in ("SAFETY", "BLOCKLIST", "PROHIBITED_CONTENT", "SPII", "RECITATION"):
            raise base.blocked(done)
        if reason != "STOP":
            raise base.unusable("invalid_response", done)
        return done


class OpenAIProvider(_HttpProvider):
    name, label = "openai", "OpenAI"
    default_base = "https://api.openai.com"

    def _headers(self):
        return {"Authorization": f"Bearer {self._key}"}

    def _request(self, prompt):
        return "/v1/responses", {
            "model": self.model,
            "instructions": prompt.system,
            "input": prompt.user,
            "text": {"format": {"type": "json_schema", "name": "result", "strict": True, "schema": prompt.schema}},
            "max_output_tokens": prompt.max_output_tokens,
            "reasoning": {"effort": self._reasoning},
            "store": False,
        }

    def _parse(self, body):
        content = [c for item in body["output"] if item.get("type") == "message" for c in item["content"]]
        usage = body.get("usage") or {}
        done = Completion("".join(c["text"] for c in content if c["type"] == "output_text"),
                          usage.get("input_tokens") or 0, usage.get("output_tokens") or 0)
        reason = (body.get("incomplete_details") or {}).get("reason")
        if any(c["type"] == "refusal" for c in content) or reason == "content_filter":
            raise base.blocked(done)
        if body.get("status") != "completed":
            raise base.unusable("truncated" if reason == "max_output_tokens" else "invalid_response", done)
        return done


class ClaudeProvider(_HttpProvider):
    name, label = "claude", "Anthropic Claude"
    default_base = "https://api.anthropic.com"

    def _headers(self):
        return {"x-api-key": self._key, "anthropic-version": "2026-10-21"}

    def _request(self, prompt):
        return "/v1/messages", {
            "model": self.model,
            "max_tokens": prompt.max_output_tokens,
            "system": prompt.system,
            "messages": [{"role": "user", "content": prompt.user}],
            "output_config": {"effort": self._reasoning, "format": {"type": "json_schema", "schema": prompt.schema}},
        }

    def _parse(self, body):
        usage = body.get("usage") or {}
        done = Completion(
            "".join(block["text"] for block in body["content"] if block["type"] == "text"),
            sum(usage.get(k) or 0 for k in ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens")),
            usage.get("output_tokens") or 0,
        )
        reason = body.get("stop_reason")
        if reason == "refusal":
            raise base.blocked(done)
        if reason != "end_turn":
            raise base.unusable("truncated" if reason == "max_tokens" else "invalid_response", done)
        return done
