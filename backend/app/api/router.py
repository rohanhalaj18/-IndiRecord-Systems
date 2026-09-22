from fastapi import APIRouter

from app.api.documents import router as documents_router
from app.api.health import router as health_router
from app.api.preprocessing import router as preprocessing_router

api_router = APIRouter()

# Health is mounted directly under /api
api_router.include_router(health_router, prefix="")

# Preprocessing must be before generic {document_id} routes to avoid shadowing
api_router.include_router(preprocessing_router, prefix="/documents", tags=["preprocessing"])
# Documents
api_router.include_router(documents_router, prefix="/documents", tags=["documents"])
