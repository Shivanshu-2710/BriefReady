"""HTTP routes for BriefReady."""

from fastapi import APIRouter, HTTPException, Request

from app.schemas.analysis import AnalysisRequest, AnalysisResponse
from app.services.analysis_service import AnalysisService

router = APIRouter()


@router.get("/health")
async def health(request: Request) -> dict[str, str | bool]:
    settings = request.app.state.settings
    return {
        "status": "ok",
        "service": "briefready-api",
        "ai_provider": settings.ai_provider,
        "ai_configured": settings.ai_configured,
    }


@router.post("/api/v1/analyze", response_model=AnalysisResponse)
async def analyze(payload: AnalysisRequest, request: Request) -> AnalysisResponse:
    settings = request.app.state.settings
    if len(payload.request_text) > settings.max_request_length:
        raise HTTPException(
            status_code=422,
            detail={
                "code": "REQUEST_TOO_LONG",
                "message": f"request_text must be no longer than {settings.max_request_length} characters.",
            },
        )
    service: AnalysisService = request.app.state.analysis_service
    return await service.analyze(payload.request_text)
