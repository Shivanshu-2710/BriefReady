"""Provider protocol for structured requirement extraction."""

from typing import Protocol

from app.schemas.ai import AIAnalysisDraft


class AnalysisProvider(Protocol):
    async def extract(
        self, request_text: str, repair_feedback: str | None = None
    ) -> AIAnalysisDraft:
        ...

    async def aclose(self) -> None:
        ...
