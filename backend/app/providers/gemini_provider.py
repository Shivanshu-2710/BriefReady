"""Google Gemini adapter using the official google-genai SDK."""

from __future__ import annotations
from google.genai import types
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
from app.services.prompt_builder import SYSTEM_INSTRUCTIONS, build_messages

logger = logging.getLogger(__name__)


def make_gemini_schema(model):
    schema = model.model_json_schema()

    # These constraints remain enforced by Pydantic locally.
    # Remove them only from the schema sent to Gemini.
    unsupported_constraints = {
        "additionalProperties",
        "maxItems",
        "minItems",
        "maxLength",
        "minLength",
    }

    def clean(node):
        if isinstance(node, dict):
            for key in unsupported_constraints:
                node.pop(key, None)

            for value in node.values():
                clean(value)

        elif isinstance(node, list):
            for item in node:
                clean(item)

    clean(schema)
    return schema

class GeminiProvider:
    """Generate a schema-constrained AI draft; deterministic validation stays in services."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._client: Any | None = None

    def _get_client(self) -> Any:
        if self.settings.ai_provider != "gemini":
            raise ProviderConfigurationError("Set AI_PROVIDER=gemini to use the Gemini adapter.")
        if not self.settings.ai_model:
            raise ProviderConfigurationError("GEMINI_MODEL must not be empty.")
        if not self.settings.ai_configured:
            raise ProviderConfigurationError("Set GEMINI_API_KEY and GEMINI_MODEL in the backend environment.")
        if self._client is None:
            try:
                from google import genai
            except ImportError as exc:
                raise ProviderConfigurationError(
                    "The Google Gen AI SDK is not installed. Run: pip install google-genai"
                ) from exc
            self._client = genai.Client(
            api_key=self.settings.ai_api_key,
            http_options=types.HttpOptions(
                timeout=int(self.settings.ai_timeout_seconds * 1000),
                    retry_options=types.HttpRetryOptions(
                        attempts=1
        ),
    ),
)
        return self._client

    async def extract(
        self, request_text: str, repair_feedback: str | None = None
    ) -> AIAnalysisDraft:
        client = self._get_client()
        messages = build_messages(request_text, repair_feedback)
        try:
            from google.genai import types
            logger.info(
                "Sending request to Gemini model: %s",
                self.settings.ai_model,
                )
            response = await client.aio.models.generate_content(
                model=self.settings.ai_model,
                contents=messages[1]["content"],
                config=types.GenerateContentConfig(
                    system_instruction=messages[0]["content"],
                    response_mime_type="application/json",
                    response_schema=make_gemini_schema(AIAnalysisDraft),
                    max_output_tokens=self.settings.ai_max_output_tokens,
                    temperature=0.1,
                    thinking_config=types.ThinkingConfig(
                        thinking_level=types.ThinkingLevel.MINIMAL
                    ),
                ),
            )
        
        except ProviderConfigurationError:
            raise

        except Exception as exc:
            error_name = type(exc).__name__.casefold()

            status = (
                getattr(exc, "code", None)
                or getattr(exc, "status_code", None)
            )

            try:
                status = int(status) if status is not None else None
            except (TypeError, ValueError):
                status = None

            # Request timeout
            if (
                "timeout" in error_name
                or isinstance(exc, TimeoutError)
                or status in {408, 504}
            ):
                logger.exception(
                    "Gemini request timed out after %s seconds",
                    self.settings.ai_timeout_seconds,
                )
                raise ProviderTimeoutError() from None

            # Safety refusal
            if "block" in error_name or "safety" in error_name:
                logger.warning("Gemini blocked the request for safety reasons.")
                raise ProviderRefusalError() from None

            # Rate limit / quota
            if (
                status == 429
                or "resourceexhausted" in error_name
                or "ratelimit" in error_name
            ):
                logger.warning("Gemini rate limit or quota error.")
                raise ProviderUnavailableError(
                    "The Gemini rate limit or quota was reached. Please wait before trying again."
                ) from None

            # Invalid API key or insufficient permissions
            if (
                status in {401, 403}
                or "permissiondenied" in error_name
                or "unauthenticated" in error_name
            ):
                logger.warning(
                    "Gemini authentication/permission error: %s",
                    type(exc).__name__,
                )
                raise ProviderConfigurationError(
                    "Gemini authentication failed. Check GEMINI_API_KEY and API access for this project."
                ) from None

            # Model not found / unavailable to this API project
            if status == 404:
                logger.error(
                    "Gemini model not found or unavailable: model=%s",
                    self.settings.ai_model,
                )
                raise ProviderConfigurationError(
                    f"The configured Gemini model '{self.settings.ai_model}' was not found or is unavailable to this API project. Check GEMINI_MODEL."
                ) from None

            # Invalid request or unsupported schema/configuration
            if status == 400:
                logger.exception(
                    "Gemini rejected the request. Check the model and response schema."
                )
                raise ProviderConfigurationError(
                    "Gemini rejected the request. Check the configured model and structured-output schema."
                ) from None

            # Temporary Gemini server-side failures
            if status is not None and status >= 500:
                logger.exception(
                    "Gemini server error: HTTP %s",
                    status,
                )
                raise ProviderUnavailableError(
                    "Gemini is temporarily unavailable. Please try again later."
                ) from None

            # Unknown errors: preserve diagnostic details in backend logs
            logger.exception(
                "Unexpected Gemini provider error: %s",
                type(exc).__name__,
            )
            raise ProviderUnavailableError() from None


        text = getattr(response, "text", None)
        if not text:
            prompt_feedback = getattr(response, "prompt_feedback", None)
            block_reason = getattr(prompt_feedback, "block_reason", None)
            if block_reason:
                raise ProviderRefusalError()
            raise RecoverableModelOutputError("Gemini returned no structured response.")
        try:
            return AIAnalysisDraft.model_validate_json(text)

        except ValidationError as exc:
            logger.error(
                "Gemini output validation failed. Errors: %s",
                exc.errors(include_input=False),
            )

            logger.error(
                "Gemini raw response (first 3000 characters): %s",
                text[:3000],
            )

            raise RecoverableModelOutputError(
    "Gemini returned JSON that does not match the expected analysis schema."
) from None

    async def aclose(self) -> None:
        if self._client is not None:
            await self._client.aio.aclose()
            self._client = None
