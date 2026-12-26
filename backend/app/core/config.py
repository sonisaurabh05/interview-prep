"""Application settings, read from environment variables and backend/.env."""
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=BACKEND_DIR / ".env", env_file_encoding="utf-8", extra="ignore"
    )

    environment: Literal["development", "test", "production"] = "development"
    log_level: str = "INFO"
    log_json: bool = False

    database_url: str = f"sqlite:///{BACKEND_DIR / 'interview_prep.db'}"

    # No default on purpose: a shared default secret lets anyone forge tokens.
    jwt_secret_key: SecretStr = Field(...)
    access_token_minutes: int = 30  # the web app renews it with the refresh token
    refresh_token_days: int = 30

    cors_origins: str = "http://localhost:5173"
    rate_limit_enabled: bool = True
    # Where the host puts the visitor's address, such as CF-Connecting-IP on Render. Only name a header that the host
    # always overwrites: with any other, visitors can choose their address and avoid the limits.
    client_ip_header: str = ""

    upload_dir: Path = BACKEND_DIR / "uploads"
    max_resume_mb: int = 5
    max_audio_mb: int = 15

    # AI is off until a provider is chosen and its key is set. See backend/README.md.
    ai_provider: Literal["none", "gemini", "openai", "claude"] = "none"
    gemini_api_key: SecretStr = SecretStr("")
    openai_api_key: SecretStr = SecretStr("")
    anthropic_api_key: SecretStr = SecretStr("")
    # Refuses every model that is not free of charge on the Gemini Free Tier, OpenAI and Claude included.
    ai_free_tier_only: bool = True
    ai_model: str = ""  # empty means the default in app/services/ai/factory.py
    ai_reasoning: Literal["low", "medium", "high"] = "medium"
    ai_base_url: str = ""  # for a gateway or proxy

    ai_timeout_seconds: float = Field(default=45, gt=0, le=300)
    ai_max_retries: int = Field(default=2, ge=0, le=3)
    ai_max_output_tokens: int = Field(default=4096, ge=256)  # reasoning tokens count too
    ai_max_input_chars: int = Field(default=24_000, ge=1000)  # of a resume
    ai_max_concurrent: int = Field(default=8, ge=1)
    ai_daily_calls_per_user: int = Field(default=100, ge=0)
    ai_daily_budget_usd: float = Field(default=1.0, ge=0)  # whole server, paid use only. 0 switches it off
    # Set both to estimate the cost of a model that app/services/ai/pricing.py does not list.
    ai_input_price: float | None = Field(default=None, ge=0)
    ai_output_price: float | None = Field(default=None, ge=0)

    @field_validator("ai_input_price", "ai_output_price", mode="before")
    @classmethod
    def _blank_price(cls, value):
        return None if value == "" else value

    @field_validator("jwt_secret_key")
    @classmethod
    def _secret_is_strong(cls, value: SecretStr) -> SecretStr:
        if len(value.get_secret_value()) < 32:
            raise ValueError(
                "JWT_SECRET_KEY must be at least 32 characters. Generate one with: "
                'python -c "import secrets; print(secrets.token_hex(32))"'
            )
        return value

    @property
    def cors_origin_list(self) -> list[str]:
        origins = [o.strip() for o in self.cors_origins.split(",") if o.strip()]
        return [o for o in origins if o != "*"]

    @property
    def is_production(self) -> bool:
        return self.environment == "production"


@lru_cache
def get_settings() -> Settings:
    return Settings()
