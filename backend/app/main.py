"""CareerForge FastAPI production application entrypoint."""

from __future__ import annotations

import time
import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.router import api_router
from app.core.config import get_settings
from app.core.errors import register_exception_handlers
from app.core.logging import configure_logging, correlation_id_ctx, get_logger
from app.db.base import Base
from app.db.seed import seed_database
from app.db.session import SessionLocal, engine

logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(_: FastAPI):
    settings = get_settings()
    configure_logging("DEBUG" if settings.debug else "INFO")
    # Ensure schema exists in dev/test; staging/production use Alembic + one-shot seed_cli
    if settings.app_env in ("development", "test"):
        Base.metadata.create_all(bind=engine)
        with SessionLocal() as db:
            seed_database(db)
    logger.info("CareerForge started in env=%s ai_provider=%s sandbox=%s", settings.app_env, settings.ai_provider, settings.sandbox_enabled)
    yield
    logger.info("CareerForge shutting down cleanly")


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title=settings.app_name,
        version="2.0.0",
        description="Production API for CareerForge — AI Career & Placement Assistant.",
        docs_url="/docs" if settings.app_env != "production" else None,
        redoc_url="/redoc" if settings.app_env != "production" else None,
        lifespan=lifespan,
    )

    register_exception_handlers(app)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "X-CSRF-Token", "X-Correlation-ID"],
    )

    @app.middleware("http")
    async def security_and_correlation_middleware(request: Request, call_next) -> Response:
        corr_id = request.headers.get("x-correlation-id") or str(uuid.uuid4())
        token = correlation_id_ctx.set(corr_id)
        started = time.perf_counter()
        try:
            response = await call_next(request)
        finally:
            correlation_id_ctx.reset(token)

        elapsed_ms = round((time.perf_counter() - started) * 1000.0, 2)
        response.headers["X-Correlation-ID"] = corr_id
        response.headers["X-Process-Time-Ms"] = str(elapsed_ms)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
        if settings.app_env in ("staging", "production"):
            response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
        return response

    @app.get("/api/info", tags=["Root"])
    def root() -> dict[str, str]:
        return {"name": "CareerForge API", "version": "2.0.0", "api": "/api/v1"}

    app.include_router(api_router, prefix="/api/v1")

    # Single-service mode (e.g., Cloud Run): serve built React SPA if present
    from pathlib import Path
    from fastapi.responses import FileResponse
    from fastapi.staticfiles import StaticFiles

    here = Path(__file__).resolve()
    spa_dir = next((p for p in (here.parents[1] / "web_dist", here.parents[2] / "web" / "dist") if p.is_dir()), None)
    if spa_dir is not None:
        assets_dir = spa_dir / "assets"
        if assets_dir.is_dir():
            app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

        @app.get("/{full_path:path}", include_in_schema=False)
        def serve_spa(full_path: str):
            if full_path.startswith("api/"):
                from fastapi import HTTPException
                raise HTTPException(status_code=404, detail="API route not found")
            candidate = (spa_dir / full_path).resolve()
            if full_path and candidate.is_file() and spa_dir.resolve() in candidate.parents:
                return FileResponse(str(candidate))
            return FileResponse(str(spa_dir / "index.html"))

    return app


app = create_app()
