"""FastAPI application entry point for AskDocs AI Platform."""

from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api import auth, chat, dashboard, documents, interview
from app.core.config import get_settings
from app.core.database import db_manager
from app.core.logging_config import setup_logging
from app.utils.openai_client import has_openai_key, is_mock_mode

settings = get_settings()
logger = setup_logging(debug=settings.DEBUG)


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings.storage_path.mkdir(parents=True, exist_ok=True)
    await db_manager.connect()
    logger.info("AskDocs AI backend started (db=%s)", db_manager.backend_type)
    yield
    await db_manager.close()
    logger.info("AskDocs AI backend shut down cleanly.")


app = FastAPI(
    title=settings.APP_NAME,
    version="1.0.0",
    description="AI-Powered Document Intelligence (RAG) and Interview Assessment Platform",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    logger.exception("Unhandled error on %s %s: %s", request.method, request.url.path, exc)
    return JSONResponse(
        status_code=500,
        content={"detail": "An unexpected server error occurred. Please try again."},
    )


@app.get(f"{settings.API_PREFIX}/health", tags=["Health"])
async def health_check() -> dict:
    return {
        "status": "ok",
        "app": settings.APP_NAME,
        "database_backend": db_manager.backend_type,
        "openai_configured": has_openai_key(),
        "mock_ai_enabled": is_mock_mode(),
    }


app.include_router(auth.router, prefix=settings.API_PREFIX)
app.include_router(documents.router, prefix=settings.API_PREFIX)
app.include_router(chat.router, prefix=settings.API_PREFIX)
app.include_router(interview.router, prefix=settings.API_PREFIX)
app.include_router(dashboard.router, prefix=settings.API_PREFIX)
