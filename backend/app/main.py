"""BriefReady FastAPI application."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from app.api.routes import router
from app.core.config import Settings, get_settings
from app.core.errors import AppError
from app.providers.openai_provider import OpenAIResponsesProvider
from app.providers.gemini_provider import GeminiProvider
from app.core.errors import ProviderConfigurationError
from app.services.analysis_service import AnalysisService

logger = logging.getLogger("briefready")
FRONTEND_DIST_DIR = Path(__file__).resolve().parents[2] / "frontend" / "dist"


def _configure_frontend(application: FastAPI) -> None:
    """Serve the built Vite application when present; keep API-only dev usable."""
    dist_dir = FRONTEND_DIST_DIR.resolve()
    index_file = dist_dir / "index.html"

    if not index_file.is_file():
        @application.get("/", include_in_schema=False)
        async def frontend_not_built() -> JSONResponse:
            return JSONResponse(
                status_code=503,
                content={
                    "service": "briefready",
                    "frontend": "not_built",
                    "message": "Build the frontend from the frontend directory with npm run build.",
                },
            )
        return

    assets_dir = dist_dir / "assets"
    if assets_dir.is_dir():
        application.mount(
            "/assets", StaticFiles(directory=str(assets_dir)), name="frontend-assets"
        )

    @application.get("/", include_in_schema=False)
    async def frontend_index() -> FileResponse:
        return FileResponse(index_file)

    @application.get("/{full_path:path}", include_in_schema=False)
    async def frontend_fallback(full_path: str) -> FileResponse:
        # Do not turn unknown API paths into successful HTML responses.
        if full_path == "health" or full_path.startswith("api/"):
            from fastapi import HTTPException

            raise HTTPException(status_code=404, detail="Not found")

        requested_file = (dist_dir / full_path).resolve()
        if requested_file != dist_dir and dist_dir not in requested_file.parents:
            from fastapi import HTTPException

            raise HTTPException(status_code=404, detail="Not found")
        if requested_file.is_file():
            return FileResponse(requested_file)
        return FileResponse(index_file)


def create_app(settings: Settings | None = None, provider: Any | None = None) -> FastAPI:
    active_settings = settings or get_settings()
    if provider is not None:
        active_provider = provider
    elif active_settings.ai_provider == "gemini":
        active_provider = GeminiProvider(active_settings)
    elif active_settings.ai_provider == "openai":
        active_provider = OpenAIResponsesProvider(active_settings)
    else:
        raise ProviderConfigurationError("Unsupported AI_PROVIDER. Use 'gemini' or 'openai'.")

    @asynccontextmanager
    async def lifespan(application: FastAPI):
        yield
        close = getattr(active_provider, "aclose", None)
        if close is not None:
            await close()

    application = FastAPI(
        title="BriefReady API",
        description="Evidence-backed analysis of informal client project requests.",
        version="0.1.0",
        lifespan=lifespan,
    )
    application.state.settings = active_settings
    application.state.provider = active_provider
    application.state.analysis_service = AnalysisService(
        provider=active_provider,
        validation_retries=active_settings.max_validation_retries,
    )

    application.add_middleware(
        CORSMiddleware,
        allow_origins=active_settings.cors_origins,
        allow_credentials=False,
        allow_methods=["GET", "POST"],
        allow_headers=["Content-Type"],
    )

    @application.middleware("http")
    async def add_security_headers(request: Request, call_next):
        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        response.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
        if active_settings.app_environment.casefold() == "production":
            response.headers.setdefault("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
        return response

    @application.exception_handler(AppError)
    async def handle_app_error(_: Request, exc: AppError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={"error": {"code": exc.code, "message": exc.public_message}},
        )

    @application.exception_handler(RequestValidationError)
    async def handle_validation_error(_: Request, exc: RequestValidationError) -> JSONResponse:
        # Deliberately omit Pydantic's `input` field so submitted client text is never
        # echoed into validation responses or accidental error logs.
        safe_errors = [
            {
                "location": list(error.get("loc", ())),
                "message": error.get("msg", "Invalid request."),
                "type": error.get("type", "validation_error"),
            }
            for error in exc.errors()
        ]
        return JSONResponse(status_code=422, content={"detail": safe_errors})

    @application.exception_handler(Exception)
    async def handle_unexpected_error(_: Request, exc: Exception) -> JSONResponse:
        logger.error("Unhandled request failure (%s)", type(exc).__name__)
        return JSONResponse(
            status_code=500,
            content={
                "error": {
                    "code": "INTERNAL_ERROR",
                    "message": "An unexpected error occurred. Please try again.",
                }
            },
        )

    application.include_router(router)
    _configure_frontend(application)
    return application


app = create_app()
