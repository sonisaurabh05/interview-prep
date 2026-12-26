"""The one way to ask a language model for something: limits, retries, validation and usage records."""
import json
import logging
import time
from collections import Counter
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from threading import BoundedSemaphore, Lock
from typing import TypeVar

from pydantic import BaseModel, ValidationError
from sqlalchemy import func, select

from app.core.config import get_settings
from app.db.base import utcnow
from app.db.session import SessionLocal
from app.models import AICall
from app.services.ai import base
from app.services.ai.base import AIError, Completion, LLMProvider, Prompt
from app.services.ai.factory import get_provider
from app.services.ai.pricing import estimate_cost
from app.services.ai.schema import output_schema

logger = logging.getLogger(__name__)

RETRY_PAUSE_SECONDS = 1.5  # doubled each time: Gemini's "high demand" errors come in short bursts
# Requests wait in the web server's thread pool, so slow AI calls must not use all of it.
_slots = BoundedSemaphore(get_settings().ai_max_concurrent)
# One person must not take every slot. Two allows for a second tab.
MAX_PER_USER = 2
_running: Counter[int] = Counter()
_running_lock = Lock()
# (provider, model) -> when to ask again, and the error to show until then.
_paused: dict[tuple[str, str], tuple[float, AIError]] = {}


def _check_pause(provider: LLMProvider) -> None:
    """While a quota is known to be used up, answer at once instead of sending requests that must fail."""
    until, error = _paused.get((provider.name, provider.model), (0.0, None))
    if error and time.monotonic() < until:
        raise AIError(error.code, error.status_code, error.message)


def check_allowed(user_id: int, provider: LLMProvider) -> None:
    _check_pause(provider)
    _check_limits(user_id)


@contextmanager
def _slot(user_id: int):
    with _running_lock:
        if _running[user_id] >= MAX_PER_USER:
            raise base.already_running()
        _running[user_id] += 1
    try:
        if not _slots.acquire(timeout=5):
            raise base.busy()
        try:
            yield
        finally:
            _slots.release()
    finally:
        with _running_lock:
            _running[user_id] -= 1
            if not _running[user_id]:
                del _running[user_id]


T = TypeVar("T", bound=BaseModel)


def generate(user_id: int, operation: str, system: str, data: dict, answer: type[T],
                           check=lambda result: None) -> T:
    """Ask for `answer`. `check` may raise ValueError to reject one that is well formed but wrong.

    Commit before calling this: it takes seconds, and must not hold a database lock.
    """
    provider = get_provider()
    if provider is None:
        raise base.not_configured()
    settings = get_settings()
    prompt = Prompt(system, json.dumps(data, ensure_ascii=False), output_schema(answer), settings.ai_max_output_tokens)
    with _slot(user_id):
        for attempt in range(settings.ai_max_retries + 1):
            check_allowed(user_id, provider)
            try:
                return _attempt(user_id, operation, provider, prompt, answer, check)
            except AIError as error:
                if not error.retryable or attempt == settings.ai_max_retries:
                    raise
            time.sleep(RETRY_PAUSE_SECONDS * 2 ** attempt)
        raise base.unavailable()


def _attempt(user_id, operation, provider: LLMProvider, prompt: Prompt, answer, check):
    started = time.monotonic()
    completion, outcome = Completion(""), "ok"
    try:
        completion = provider.complete(prompt)
        try:
            result = answer.model_validate_json(completion.text)
            check(result)
        except ValueError as exc:  # includes pydantic.ValidationError
            # Only the places are logged. The values may hold the user's own words.
            where = [".".join(map(str, e["loc"])) for e in exc.errors()][:5] if isinstance(exc, ValidationError) else str(exc)
            logger.warning("ai_answer_invalid", extra={"operation": operation, "fields": where})
            raise base.unusable("invalid_json", completion) from exc
        return result
    except AIError as error:
        if error.pause_seconds:
            _paused[provider.name, provider.model] = time.monotonic() + error.pause_seconds, error
        outcome, completion = error.code, error.completion or completion
        raise
    finally:
        _record(user_id, operation, provider, completion, outcome, round((time.monotonic() - started) * 1000))


def _record(user_id: int, operation: str, provider: LLMProvider, completion: Completion, outcome: str, ms: int) -> None:
    cost = estimate_cost(provider.model, completion.input_tokens, completion.output_tokens, datetime.now(UTC).date())
    with SessionLocal() as db:
        db.add(AICall(user_id=user_id, operation=operation, provider=provider.name, model=provider.model, outcome=outcome,
                      input_tokens=completion.input_tokens, output_tokens=completion.output_tokens,
                      estimated_cost_usd=cost, duration_ms=ms))
        db.commit()


def _check_limits(user_id: int) -> None:
    settings = get_settings()
    recent = AICall.created_at > utcnow() - timedelta(days=1)
    with SessionLocal() as db:
        calls = db.scalar(select(func.count()).select_from(AICall).where(recent, AICall.user_id == user_id))
        spent = db.scalar(select(func.sum(AICall.estimated_cost_usd)).where(recent)) or 0
    if calls >= settings.ai_daily_calls_per_user:
        raise AIError("user_limit", 429, "You have reached your AI limit for today. It frees up over the next 24 hours.")
    # On the free tier nothing is charged, so list prices must not stop anyone.
    if not settings.ai_free_tier_only and settings.ai_daily_budget_usd and spent >= settings.ai_daily_budget_usd:
        logger.warning("ai_budget_reached")
        raise AIError("budget", 503, "This server has reached its AI budget for today. Please try again tomorrow.")


def usage_for(db, user_id: int, days: int = 30) -> dict:
    mine = AICall.user_id == user_id
    rows = db.execute(
        select(AICall.operation, func.count(), func.sum(AICall.input_tokens), func.sum(AICall.output_tokens),
               func.sum(AICall.estimated_cost_usd), func.count(AICall.estimated_cost_usd))
        .where(mine, AICall.created_at > utcnow() - timedelta(days=days)).group_by(AICall.operation).order_by(AICall.operation)
    ).all()
    today = db.scalar(select(func.count()).select_from(AICall).where(mine, AICall.created_at > utcnow() - timedelta(days=1)))
    return {
        "days": days,
        # Then the real cost is zero, and the estimate shows what the same use would cost on a paid plan.
        "free_tier": get_settings().ai_free_tier_only,
        "calls": sum(r[1] for r in rows),
        "input_tokens": sum(r[2] for r in rows),
        "output_tokens": sum(r[3] for r in rows),
        "estimated_cost_usd": round(sum(r[4] or 0 for r in rows), 6),
        # True when some calls used a model without a known price, so the estimate is too low.
        "cost_incomplete": any(r[5] < r[1] for r in rows),
        "by_operation": [{"operation": r[0], "calls": r[1], "tokens": r[2] + r[3]} for r in rows],
        "calls_today": today,
        "daily_limit": get_settings().ai_daily_calls_per_user,
    }
