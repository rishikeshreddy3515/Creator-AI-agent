from __future__ import annotations

import time
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import auth, creator, deals, ops, reports, topics
from app.core.config import get_settings
from app.core.logging import REQUEST_COUNT, REQUEST_LATENCY, configure_logging, get_logger
from app.db.session import Base, SessionLocal, engine
from app.services.seed import ensure_demo_workspace
from app.services.sse_broker import sse_broker

configure_logging()
logger = get_logger("main")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    settings = get_settings()
    # Ensure schema exists cleanly in local dev / tests (Alembic runs in prod / Supabase)
    if str(engine.url).startswith("sqlite") or settings.app_env.lower() != "production":
        Base.metadata.create_all(bind=engine)
    if settings.seed_demo_on_startup and settings.app_env.lower() != "production":
        with SessionLocal() as db:
            try:
                ensure_demo_workspace(db)
                logger.info("demo_workspace_ready")
            except Exception as exc:
                logger.error("startup_seed_failed", error=str(exc))
                raise
    await sse_broker.start()
    try:
        yield
    finally:
        await sse_broker.stop()


def create_app() -> FastAPI:
    settings = get_settings()
    is_prod = settings.app_env.lower() == "production"
    app = FastAPI(
        title=settings.app_name,
        version="0.1.0",
        openapi_url=None if is_prod else "/openapi.json",
        docs_url=None if is_prod else "/docs",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.middleware("http")
    async def metrics_middleware(request: Request, call_next):
        start = time.perf_counter()
        response = await call_next(request)
        elapsed = time.perf_counter() - start
        path = request.url.path
        REQUEST_COUNT.labels(method=request.method, path=path, status=str(response.status_code)).inc()
        REQUEST_LATENCY.labels(method=request.method, path=path).observe(elapsed)
        return response

    app.include_router(ops.router)
    app.include_router(auth.router, prefix="/api/v1")
    app.include_router(creator.router, prefix="/api/v1")
    app.include_router(topics.router, prefix="/api/v1")
    app.include_router(deals.router, prefix="/api/v1")
    app.include_router(reports.router, prefix="/api/v1")
    return app


app = create_app()
