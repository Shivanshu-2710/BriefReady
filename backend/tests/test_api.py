from __future__ import annotations

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient

from app.core.config import Settings
from app.core.errors import ProviderTimeoutError, ProviderUnavailableError
from app.main import create_app
from tests.factories import sample_draft


class FakeProvider:
    def __init__(self, result):
        self.result = result

    async def extract(self, request_text: str, repair_feedback: str | None = None):
        if isinstance(self.result, Exception):
            raise self.result
        return self.result

    async def aclose(self):
        return None


@pytest_asyncio.fixture
async def client_factory():
    clients = []

    async def make(provider):
        settings = Settings(ai_api_key="", max_request_length=12000)
        app = create_app(settings=settings, provider=provider)
        client = AsyncClient(transport=ASGITransport(app=app), base_url="http://test")
        clients.append(client)
        return client

    yield make
    for client in clients:
        await client.aclose()


@pytest.mark.asyncio
async def test_health_endpoint(client_factory) -> None:
    client = await client_factory(FakeProvider(None))
    response = await client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"
    assert response.json()["ai_configured"] is False


@pytest.mark.asyncio
async def test_analyze_endpoint_returns_structured_result(client_factory) -> None:
    request = "Build a five-page website with modern design ASAP."
    client = await client_factory(FakeProvider(sample_draft(request)))
    response = await client.post("/api/v1/analyze", json={"request_text": request})
    assert response.status_code == 200
    body = response.json()
    assert body["original_request"] == request
    assert body["findings"][0]["status"] == "CONFIRMED"
    assert body["findings"][3]["evidence_quote"] is None
    assert len(body["deliverables_checklist"]) == 1


@pytest.mark.asyncio
async def test_empty_input_is_rejected(client_factory) -> None:
    client = await client_factory(FakeProvider(None))
    response = await client.post("/api/v1/analyze", json={"request_text": ""})
    assert response.status_code == 422


@pytest.mark.asyncio
async def test_whitespace_only_input_is_rejected(client_factory) -> None:
    client = await client_factory(FakeProvider(None))
    response = await client.post("/api/v1/analyze", json={"request_text": "   \n\t"})
    assert response.status_code == 422


@pytest.mark.asyncio
async def test_oversized_input_is_rejected_without_echoing_input(client_factory) -> None:
    client = await client_factory(FakeProvider(None))
    secret_like_text = "CLIENT-PRIVATE-" + ("x" * 12001)
    response = await client.post("/api/v1/analyze", json={"request_text": secret_like_text})
    assert response.status_code == 422
    assert "CLIENT-PRIVATE" not in response.text


@pytest.mark.asyncio
async def test_provider_failure_returns_safe_error(client_factory) -> None:
    client = await client_factory(FakeProvider(ProviderUnavailableError()))
    response = await client.post(
        "/api/v1/analyze",
        json={"request_text": "Build a website for my business."},
    )
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "AI_PROVIDER_UNAVAILABLE"


@pytest.mark.asyncio
async def test_malformed_json_is_rejected(client_factory) -> None:
    client = await client_factory(FakeProvider(None))
    response = await client.post(
        "/api/v1/analyze",
        content='{"request_text": ',
        headers={"content-type": "application/json"},
    )
    assert response.status_code == 422


@pytest.mark.asyncio
async def test_provider_timeout_returns_gateway_timeout(client_factory) -> None:
    client = await client_factory(FakeProvider(ProviderTimeoutError()))
    response = await client.post(
        "/api/v1/analyze",
        json={"request_text": "Build a website for my business."},
    )
    assert response.status_code == 504
    assert response.json()["error"]["code"] == "AI_PROVIDER_TIMEOUT"


@pytest.mark.asyncio
async def test_ai_provider_requires_backend_api_key() -> None:
    from app.core.config import Settings
    from app.core.errors import ProviderConfigurationError
    from app.providers.openai_provider import OpenAIResponsesProvider

    provider = OpenAIResponsesProvider(Settings(ai_api_key=None))
    with pytest.raises(ProviderConfigurationError):
        await provider.extract("Build a website.")


@pytest.mark.asyncio
async def test_missing_ai_api_key_returns_safe_service_error() -> None:
    from app.main import create_app
    from app.providers.openai_provider import OpenAIResponsesProvider

    settings = Settings(ai_api_key=None, ai_model="gpt-6-luna")
    app = create_app(settings=settings, provider=OpenAIResponsesProvider(settings))
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.post(
            "/api/v1/analyze",
            json={"request_text": "Build a website for my business."},
        )

    assert response.status_code == 503
    assert response.json()["error"]["code"] == "AI_CONFIGURATION_ERROR"
    assert "OPENAI_API_KEY" not in response.text


def test_raw_client_text_is_not_written_to_unhandled_error_logs(caplog) -> None:
    from fastapi.testclient import TestClient

    private_text = "CONFIDENTIAL_CLIENT_SCOPE_91A7"
    settings = Settings(ai_api_key=None)
    app = create_app(settings=settings, provider=FakeProvider(RuntimeError(private_text)))
    with TestClient(app, raise_server_exceptions=False) as client:
        with caplog.at_level("ERROR", logger="briefready"):
            response = client.post(
                "/api/v1/analyze",
                json={"request_text": "Build a website for my business."},
            )

    assert response.status_code == 500
    assert private_text not in caplog.text
    assert "Build a website for my business" not in caplog.text
