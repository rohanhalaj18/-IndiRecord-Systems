import logging
from contextlib import asynccontextmanager
from typing import AsyncGenerator

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.router import api_router
from app.core.config import settings
from app.core.logging import setup_logging

setup_logging()
logger = logging.getLogger("land_record.main")


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    logger.info(
        "starting %s v%s env=%s prefix=%s",
        settings.app_name,
        settings.app_version,
        settings.app_env,
        settings.api_v1_prefix,
    )
    yield
    logger.info("shutting down %s", settings.app_name)


app = FastAPI(
    title="Land Record Digitization API",
    description="AI-powered multimodal land record digitization & validation system",
    version=settings.app_version,
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json",
    lifespan=lifespan,
)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount API router under /api
app.include_router(api_router, prefix=settings.api_v1_prefix)


@app.get("/", tags=["root"], summary="Root")
async def root() -> dict[str, str]:
    return {
        "message": "Land Record Digitization API",
        "docs": "/docs",
        "health": f"{settings.api_v1_prefix}/health",
    }
