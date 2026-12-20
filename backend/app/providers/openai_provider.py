"""OpenAI Responses API adapter using Pydantic Structured Outputs."""

from __future__ import annotations

import logging
from typing import Any

from pydantic import ValidationError

from app.core.config import Settings
from app.core.errors import (
    ProviderConfigurationError,
    ProviderRefusalError,
    ProviderTimeoutError,
    ProviderUnavailableError,
    RecoverableModelOutputError,
)
from app.schemas.ai import AIAnalysisDraft
from app.services.prompt_builder import build_messages

logger = logging.getLogger(__name__)


class OpenAIResponsesProvider:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._client: Any | None = None

    def _get_client(self) -> Any:
        if self.settings.ai_provider != "openai":
            raise ProviderConfigurationError("Only AI_PROVIDER=openai is currently supported.")
        if not self.settings.ai_model:
            raise ProviderConfigurationError("OPENAI_MODEL must not be empty.")
        if not self.settings.ai_configured:
            raise ProviderConfigurationError()
        if self._client is None:
            try:
                from openai import AsyncOpenAI
            except ImportError as exc:
                raise ProviderConfigurationError(
                    "The OpenAI SDK is not installed. Install backend requirements first."
                ) from exc
            self._client = AsyncOpenAI(
                api_key=self.settings.ai_api_key,
                timeout=self.settings.ai_timeout_seconds,
                max_retries=0,
            )
        return self._client

    async def extract(
        self, request_text: str, repair_feedback: str | None = None
    ) -> AIAnalysisDraft:
        client = self._get_client()
        try:
            response = await client.responses.parse(
                model=self.settings.ai_model,
                input=build_messages(request_text, repair_feedback),
                text_format=AIAnalysisDraft,
                max_output_tokens=self.settings.ai_max_output_tokens,
                store=False,
            )
        except ProviderConfigurationError:
            raise
        except Exception as exc:
            # Import SDK exception types lazily; this keeps unit tests and health checks
            # runnable without a live provider SDK or credentials.
            try:
                from openai import (
                    APIConnectionError,
                    APIStatusError,
                    APITimeoutError,
                    RateLimitError,
                )
                from openai import APIError
            except ImportError:
                logger.warning("AI provider call failed (%s)", type(exc).__name__)
                raise ProviderUnavailableError() from None

            if type(exc).__name__ == "LengthFinishReasonError" or isinstance(exc, ValidationError):
                raise RecoverableModelOutputError(
                    "The model returned incomplete or unparsable structured output."
                ) from None
            if type(exc).__name__ == "ContentFilterFinishReasonError":
                raise ProviderRefusalError() from None
            if isinstance(exc, (APITimeoutError, TimeoutError)):
                raise ProviderTimeoutError() from None
            if isinstance(exc, APIConnectionError):
                raise ProviderUnavailableError() from None
            if isinstance(exc, RateLimitError):
                raise ProviderUnavailableError(
                    "The AI provider rate limit was reached. Please try again shortly."
                ) from None
            if isinstance(exc, (APIStatusError, APIError)):
                logger.warning("AI provider returned an API error (%s)", type(exc).__name__)
                raise ProviderUnavailableError() from None
            logger.warning("AI provider integration failed (%s)", type(exc).__name__)
            raise ProviderUnavailableError() from None

        status = getattr(response, "status", None)
        if status == "incomplete":
            raise RecoverableModelOutputError("The model response was incomplete.")
        if status is not None and status not in {"completed", "incomplete"}:
            raise ProviderUnavailableError()

        parsed = getattr(response, "output_parsed", None)
        if parsed is None:
            if self._contains_refusal(response):
                raise ProviderRefusalError()
            raise RecoverableModelOutputError("The provider returned no parsed structured output.")

        if isinstance(parsed, AIAnalysisDraft):
            return parsed
        try:
            return AIAnalysisDraft.model_validate(parsed)
        except ValidationError as exc:
            raise RecoverableModelOutputError("The provider output did not match the extraction schema.") from exc

    @staticmethod
    def _contains_refusal(response: Any) -> bool:
        for item in getattr(response, "output", []) or []:
            for block in getattr(item, "content", []) or []:
                if getattr(block, "type", None) == "refusal":
                    return True
        return False

    async def aclose(self) -> None:
        if self._client is not None:
            await self._client.close()
            self._client = None
