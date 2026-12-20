"""Application-level errors with safe public messages."""


class AppError(Exception):
    status_code = 500
    code = "INTERNAL_ERROR"
    public_message = "An unexpected error occurred. Please try again."

    def __init__(self, public_message: str | None = None) -> None:
        super().__init__(public_message or self.public_message)
        if public_message:
            self.public_message = public_message


class ProviderConfigurationError(AppError):
    status_code = 503
    code = "AI_CONFIGURATION_ERROR"
    public_message = "AI analysis is not configured. Set the backend AI provider credentials."


class ProviderUnavailableError(AppError):
    status_code = 503
    code = "AI_PROVIDER_UNAVAILABLE"
    public_message = "The AI service is temporarily unavailable. Please try again."


class ProviderTimeoutError(AppError):
    status_code = 504
    code = "AI_PROVIDER_TIMEOUT"
    public_message = "The AI service took too long to respond. Please try again."


class ProviderRefusalError(AppError):
    status_code = 502
    code = "AI_PROVIDER_REFUSAL"
    public_message = "The AI service could not process this request. Try revising the request."


class RecoverableModelOutputError(Exception):
    """Malformed or incomplete structured output; one controlled retry is allowed."""


class DraftValidationError(Exception):
    """Model output failed BriefReady's deterministic business rules."""


class InvalidModelOutputError(AppError):
    status_code = 502
    code = "INVALID_AI_OUTPUT"
    public_message = "The AI response could not be validated. Please try again."
