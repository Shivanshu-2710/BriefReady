"""Environment-backed application settings."""

from __future__ import annotations

import os
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from dotenv import load_dotenv

MAX_REQUEST_LENGTH_HARD_LIMIT = 12_000

# Load backend/.env for local development. Hosted environments should inject
# environment variables directly; no secret file is required in deployment.
load_dotenv(Path(__file__).resolve().parents[2] / ".env")


def _env_int(name: str, default: int, minimum: int, maximum: int) -> int:
    try:
        value = int(os.getenv(name, str(default)))
    except (TypeError, ValueError):
        value = default
    return min(maximum, max(minimum, value))


def _env_float(name: str, default: float, minimum: float, maximum: float) -> float:
    try:
        value = float(os.getenv(name, str(default)))
    except (TypeError, ValueError):
        value = default
    return min(maximum, max(minimum, value))


@dataclass(frozen=True, slots=True)
class Settings:
    app_name: str = "BriefReady API"
    app_environment: str = os.getenv("APP_ENV", "development")
    ai_provider: str = os.getenv("AI_PROVIDER", "openai").strip().lower()
    # Keep the provider-neutral fields so existing service/tests remain compatible.
    # Select credentials/model from the active provider's environment variables.
    ai_api_key: str | None = None
    ai_model: str = ""

    def __post_init__(self) -> None:
        provider = self.ai_provider.strip().lower()
        object.__setattr__(self, "ai_provider", provider)
        if self.ai_api_key is None:
            key_name = "GEMINI_API_KEY" if provider == "gemini" else "OPENAI_API_KEY"
            object.__setattr__(self, "ai_api_key", os.getenv(key_name))
        if not self.ai_model:
            model_name = "GEMINI_MODEL" if provider == "gemini" else "OPENAI_MODEL"
            default_model = "gemini-helium" if provider == "gemini" else "gpt-6-luna"
            object.__setattr__(self, "ai_model", os.getenv(model_name, default_model).strip())
    ai_timeout_seconds: float = _env_float("AI_TIMEOUT_SECONDS", 35.0, 1.0, 120.0)
    ai_max_output_tokens: int = _env_int("AI_MAX_OUTPUT_TOKENS", 7000, 1000, 16000)
    max_request_length: int = _env_int(
        "MAX_REQUEST_LENGTH", 12000, 1, MAX_REQUEST_LENGTH_HARD_LIMIT
    )
    max_validation_retries: int = _env_int("AI_VALIDATION_RETRIES", 1, 0, 1)
    cors_origins_raw: str = os.getenv(
        "CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173"
    )

    @property
    def ai_configured(self) -> bool:
        return (
            self.ai_provider in {"openai", "gemini"}
            and bool(self.ai_api_key and self.ai_api_key.strip())
            and bool(self.ai_model)
        )

    @property
    def cors_origins(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins_raw.split(",") if origin.strip()]


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
