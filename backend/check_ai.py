"""Check the AI settings with one tiny real request: python check_ai.py

On the Gemini Free Tier this costs nothing, but it uses one request of the daily quota. The key is never printed.
"""
import sys

from pydantic import BaseModel

from app.core.config import get_settings
from app.services.ai.base import AIError, Prompt
from app.services.ai.factory import get_provider
from app.services.ai.schema import output_schema


class Reply(BaseModel):
    answer: int


def main() -> int:
    settings = get_settings()
    provider = get_provider()
    if provider is None:
        print(f"AI is off. AI_PROVIDER is '{settings.ai_provider}'. Check that its key is set in backend/.env, "
              "and that AI_MODEL is a free model while AI_FREE_TIER_ONLY=true.")
        return 1
    print(f"Asking {provider.label} ({provider.model})...")
    try:
        completion = provider.complete(Prompt("Answer the question.", "What is 2 + 3?", output_schema(Reply), 1024))
        Reply.model_validate_json(completion.text)
    except AIError as error:
        print(f"Failed ({error.code}): {error.message}")
        return 1
    except ValueError:
        print("Failed: the AI replied, but not in the format we asked for.")
        return 1
    print(f"It works. Tokens used: {completion.input_tokens} in, {completion.output_tokens} out.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
