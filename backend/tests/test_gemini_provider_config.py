from app.core.config import Settings
from app.main import create_app
from app.providers.gemini_provider import GeminiProvider


def test_gemini_settings_read_gemini_environment(monkeypatch) -> None:
    monkeypatch.setenv("GEMINI_API_KEY", "test-gemini-key")
    monkeypatch.setenv("GEMINI_MODEL", "gemini-helium")

    settings = Settings(ai_provider="gemini")

    assert settings.ai_provider == "gemini"
    assert settings.ai_api_key == "test-gemini-key"
    assert settings.ai_model == "gemini-helium"
    assert settings.ai_configured is True


def test_gemini_is_not_configured_without_key(monkeypatch) -> None:
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)

    settings = Settings(ai_provider="gemini", ai_api_key=None, ai_model="gemini-helium")

    assert settings.ai_configured is False


def test_app_selects_gemini_provider(monkeypatch) -> None:
    monkeypatch.setenv("GEMINI_API_KEY", "test-gemini-key")
    settings = Settings(ai_provider="gemini", ai_model="gemini-helium")

    application = create_app(settings=settings)

    assert isinstance(application.state.provider, GeminiProvider)
