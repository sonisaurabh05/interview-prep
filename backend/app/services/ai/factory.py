"""Chooses the provider from the AI_PROVIDER setting."""
import logging

from app.core.config import get_settings
from app.services.ai.base import LLMProvider
from app.services.ai.providers import ClaudeProvider, GeminiProvider, OpenAIProvider

logger = logging.getLogger(__name__)

# Free of charge for input and output on the Gemini API Free Tier, by Google's pricing page on 2026-12-26:
# https://ai.google.dev/gemini-api/docs/pricing. Check that page before adding a model.
FREE_TIER_MODELS = {"gemini-3.8-flash", "gemini-3.6-flash", "gemini-3.5-flash-lite", "gemini-3.1-flash-lite"}
# On 2026-12-26 the larger 3.8 and 3.6 Flash took over 55 seconds or answered "high demand" on the free tier.
DEFAULT_MODELS = {"gemini": "gemini-3.5-flash-lite", "openai": "gpt-6-luna", "claude": "claude-haiku-5-5"}


def get_provider() -> LLMProvider | None:
    """The configured provider, or None when AI is switched off or has no key."""
    settings = get_settings()
    options = {
        "gemini": (GeminiProvider, settings.gemini_api_key),
        "openai": (OpenAIProvider, settings.openai_api_key),
        "claude": (ClaudeProvider, settings.anthropic_api_key),
    }
    if settings.ai_provider == "none":
        return None
    provider, secret = options[settings.ai_provider]
    key = secret.get_secret_value().strip()
    if not key:
        logger.warning("ai_key_missing", extra={"provider": settings.ai_provider})
        return None
    model = settings.ai_model or DEFAULT_MODELS[settings.ai_provider]
    if settings.ai_free_tier_only and model not in FREE_TIER_MODELS:
        logger.warning("ai_blocked_by_free_tier_only", extra={"provider": settings.ai_provider, "model": model})
        return None
    return provider(key, model, settings.ai_timeout_seconds,
                    settings.ai_reasoning, settings.ai_base_url)


def ai_status() -> dict:
    """Safe to show to anyone: no key, and no hint of one."""
    provider = get_provider()
    return {"enabled": provider is not None, "provider": provider.name if provider else None,
            "label": provider.label if provider else None,
            # Google may use free-tier text to improve its products, and users must be told.
            "free_tier": provider is not None and get_settings().ai_free_tier_only}
