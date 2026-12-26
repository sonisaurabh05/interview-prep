"""Published list prices, used only to estimate cost. Checked on 2026-12-26.

Providers change prices, and a free tier costs nothing, so the provider's bill is the truth.
"""
from datetime import date

from app.core.config import get_settings

# model -> (first day the price applies, USD per million input tokens, output tokens), oldest first
PRICES: dict[str, list[tuple[date, float, float]]] = {
    "gemini-3.8-flash": [(date(2026, 1, 1), 0.75, 3.75), (date(2027, 1, 1), 1.50, 7.50)],
    "gemini-3.6-flash": [(date(2026, 1, 1), 0.75, 3.75), (date(2027, 1, 1), 1.50, 7.50)],
    "gemini-3.5-flash-lite": [(date(2026, 1, 1), 0.30, 2.50)],
    "gemini-3.1-flash-lite": [(date(2026, 1, 1), 0.25, 1.50)],
    "gpt-6-luna": [(date(2026, 1, 1), 0.10, 0.50)],
    "claude-haiku-5-5": [(date(2026, 1, 1), 0.10, 0.50)],
    "claude-sonnet-5-6": [(date(2026, 1, 1), 2.00, 10.00)],
}


def estimate_cost(model: str, input_tokens: int, output_tokens: int, day: date) -> float | None:
    """USD, or None when the price is not known. An unknown price is never reported as zero."""
    settings = get_settings()
    if settings.ai_input_price is not None and settings.ai_output_price is not None:
        rate_in, rate_out = settings.ai_input_price, settings.ai_output_price
    else:
        current = [p for p in PRICES.get(model, []) if p[0] <= day]
        if not current:
            return None
        _, rate_in, rate_out = current[-1]
    return (input_tokens * rate_in + output_tokens * rate_out) / 1_000_000
