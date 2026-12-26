"""What the rest of the application knows about language models: a prompt in, checked JSON out."""
from dataclasses import dataclass
from typing import Protocol

from app.core.errors import AppError


@dataclass(frozen=True)
class Prompt:
    system: str
    user: str
    schema: dict  # JSON schema the answer must follow
    max_output_tokens: int


@dataclass(frozen=True)
class Completion:
    text: str
    input_tokens: int = 0
    output_tokens: int = 0  # includes reasoning tokens, which are billed as output


class AIError(AppError):
    """An AI request that failed. The message is written for the user and never quotes the provider."""

    def __init__(self, code: str, status_code: int, message: str, *, retryable: bool = False,
                 completion: Completion | None = None, pause_seconds: float = 0):
        super().__init__(status_code, message)
        self.code = code
        self.retryable = retryable
        self.pause_seconds = pause_seconds  # how long further requests would be pointless
        self.completion = completion  # tokens can be spent even when the answer is unusable


def not_configured() -> AIError:
    return AIError("not_configured", 503, "AI is not set up on this server.")


def timed_out() -> AIError:
    return AIError("timeout", 504, "The AI took too long to answer. Please try again.")


def unavailable() -> AIError:
    return AIError("unavailable", 503, "The AI service is not available right now. Please try again in a moment.", retryable=True)


def busy() -> AIError:
    return AIError("busy", 503, "Many people are using the AI right now. Please try again in a minute.")


def already_running() -> AIError:
    return AIError("already_running", 429, "Your earlier AI requests are still running. Please wait for them to finish.")


def rate_limited(seconds: float) -> AIError:
    """Too many requests for the moment. Not retried by itself, because a retry also uses up quota."""
    wait = "a minute" if seconds > 45 else f"{max(5, round(seconds))} seconds"
    return AIError("rate_limited", 429, f"The AI's request limit is reached for the moment. Please try again in {wait}.",
                   pause_seconds=min(seconds, 60))


def quota_exhausted(seconds_until_reset: float) -> AIError:
    hours = max(1, round(seconds_until_reset / 3600))
    return AIError("quota_exhausted", 429, "Today's free AI quota is used up. It resets at midnight Pacific time, in about "
                   f"{hours} hour{'s' * (hours != 1)}.", pause_seconds=min(seconds_until_reset, 3600))


def rejected_key() -> AIError:
    return AIError("bad_credentials", 503, "The AI service refused this server's key. Whoever runs this app needs to check it.")


def rejected_request() -> AIError:
    return AIError("bad_request", 502, "The AI service refused the request. Whoever runs this app should check the AI settings.")


def blocked(completion: Completion | None = None) -> AIError:
    return AIError("blocked", 422, "The AI declined to respond to this text. Try wording it differently.", completion=completion)


def unusable(code: str, completion: Completion | None = None) -> AIError:
    return AIError(code, 502, "The AI gave an answer we could not use. Please try again.", retryable=True, completion=completion)


class LLMProvider(Protocol):
    name: str
    label: str
    model: str

    def complete(self, prompt: Prompt) -> Completion:
        """Send one request. Raises AIError, and nothing else, when it fails."""
