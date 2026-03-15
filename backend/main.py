"""
main.py
--------
Student Digital Twin — Central Hub (FastAPI)

Architecture
────────────
┌─────────────────────────────────────────────────────┐
│                  FastAPI Central Hub                │
│  /ingest  │  /risk  │  /chat  │  /knowledge  │  /  │
└─────┬─────┴────┬────┴────┬────┴──────┬──────────────┘
      │          │         │           │
   BKT/IRT   XGBoost   FAISS +     llama-cpp
   Engine    Risk Eng  Neo4j KG    GGUF LLM
             
All services are singletons injected via FastAPI Depends().
Model loading occurs in the lifespan async context manager —
guaranteeing clean startup AND teardown (no dangling file handles).
"""
from __future__ import annotations

import sys
import time
from contextlib import asynccontextmanager
from typing import AsyncIterator

import uvicorn
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from core.config import get_settings
from core.logger import get_logger, setup_logging
from api.dependencies import get_all_singletons, get_rag_pipeline
from api.models import HealthResponse
from api.routes import ingest, risk, chat, knowledge
from api.routes import twin, diagnosis, trajectory, intervention, assessment, content, assets, dashboard, generate

# ── Bootstrap ────────────────────────────────────────────────
setup_logging()
logger = get_logger("main")
_cfg   = get_settings()


# ──────────────────────────────────────────────────────────────
# Lifespan: Startup / Shutdown
# ──────────────────────────────────────────────────────────────

@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """
    Async lifespan context manager.
    Order matters: embedding model → FAISS → KG → LLM
    """
    singletons = get_all_singletons()
    logger.info("startup_begin", service=_cfg.APP_NAME, env=_cfg.ENV)

    # 1. Load sentence-transformer embedding model (local, no API)
    logger.info("loading_embedding_model")
    singletons["faiss"].load_model()
    singletons["faiss"].load_or_create_index()

    # 2. Connect to Neo4j and ensure schema constraints
    logger.info("connecting_neo4j")
    try:
        await singletons["kg"].connect()
        await singletons["kg"].create_schema()
    except Exception as exc:
        logger.warning("neo4j_startup_failed", error=str(exc),
                       note="KG features will degrade gracefully")

    # 3. Initialise RAG pipeline (binds FAISS + KG)
    _rag = get_rag_pipeline()
    logger.info("rag_pipeline_ready")

    # 4. Load GGUF LLM (most expensive — last)
    logger.info("loading_llm_model", path=_cfg.LLM_MODEL_PATH)
    try:
        singletons["llm"].load()
    except Exception as exc:
        logger.error("llm_load_failed", error=str(exc),
                     note="Chat endpoint will return 503 until model is available")

    logger.info("startup_complete", service=_cfg.APP_NAME)
    yield  # ← server is live here

    # ── Teardown ──────────────────────────────────────────────
    logger.info("shutdown_begin")
    singletons["llm"].unload()
    await singletons["kg"].close()
    logger.info("shutdown_complete")


# ──────────────────────────────────────────────────────────────
# Application Factory
# ──────────────────────────────────────────────────────────────

def create_app() -> FastAPI:
    app = FastAPI(
        title="Student Digital Twin — Intelligence Engine",
        description=(
            "Advanced Educational AI: BKT + IRT + XGBoost risk engine + "
            "KG-RAG + local GGUF LLM + Causal Diagnosis + Trajectory Forecasting + "
            "Intervention Selection + Adaptive Assessment + Content Generation."
        ),
        version="2.0.0",
        lifespan=lifespan,
        docs_url="/docs",
        redoc_url="/redoc",
    )

    # ── CORS ──────────────────────────────────────────────────
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],       # tighten for production
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # ── Static Outputs Mount ──────────────────────────────────
    import os
    outputs_dir = os.path.join(os.path.dirname(__file__), "local_content_gen", "outputs")
    os.makedirs(outputs_dir, exist_ok=True)
    app.mount("/outputs", StaticFiles(directory=outputs_dir), name="outputs")

    # ── Request Timing Middleware ─────────────────────────────
    @app.middleware("http")
    async def add_process_time_header(request: Request, call_next):
        start = time.perf_counter()
        response = await call_next(request)
        elapsed = time.perf_counter() - start
        response.headers["X-Process-Time"] = f"{elapsed:.4f}s"
        return response

    # ── Global Exception Handler ──────────────────────────────
    @app.exception_handler(Exception)
    async def global_exception_handler(request: Request, exc: Exception):
        logger.error("unhandled_exception", path=request.url.path, error=str(exc))
        return JSONResponse(
            status_code=500,
            content={"detail": "Internal server error", "error": str(exc)},
        )

    # ── Core routers ──────────────────────────────────────────
    app.include_router(ingest.router)
    app.include_router(risk.router)
    app.include_router(chat.router)
    app.include_router(knowledge.router)

    # ── Intelligence Engine routers ───────────────────────────
    app.include_router(twin.router)
    app.include_router(diagnosis.router)
    app.include_router(trajectory.router)
    app.include_router(intervention.router)
    app.include_router(assessment.router)
    app.include_router(content.router)
    app.include_router(assets.router)
    app.include_router(dashboard.router)
    app.include_router(generate.router)

    # ── Health Check ──────────────────────────────────────────
    @app.get("/health", response_model=HealthResponse, tags=["System"])
    async def health_check() -> HealthResponse:
        singletons = get_all_singletons()
        faiss_idx  = singletons["faiss"]._index
        return HealthResponse(
            status="ok",
            llm_ready=singletons["llm"].is_ready(),
            neo4j_connected=singletons["kg"]._driver is not None,
            faiss_vectors=faiss_idx.ntotal if faiss_idx else 0,
        )

    @app.get("/", tags=["System"])
    async def root():
        return {
            "service": "Student Digital Twin — Intelligence Engine v2",
            "version": "2.0.0",
            "docs":    "/docs",
            "health":  "/health",
            "endpoints": {
                "core":          ["/ingest", "/risk", "/chat", "/knowledge"],
                "intelligence":  ["/student/{id}/twin", "/diagnosis",
                                  "/trajectory", "/intervention",
                                  "/assessment", "/content"],
            },
        }

    return app


# ──────────────────────────────────────────────────────────────
# Entry Point
# ──────────────────────────────────────────────────────────────

app = create_app()

if __name__ == "__main__":
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=8000,
        reload=(_cfg.ENV == "development"),
        log_level=_cfg.LOG_LEVEL.lower(),
        workers=1,  # llama-cpp state is not fork-safe; always 1 worker
    )
