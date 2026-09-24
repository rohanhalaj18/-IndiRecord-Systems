from fastapi import APIRouter

from app.api.documents import router as documents_router
from app.api.extraction import router as extraction_router
from app.api.health import router as health_router
from app.api.ocr import router as ocr_router
from app.api.preprocessing import router as preprocessing_router
from app.api.triage import router as triage_router

api_router = APIRouter()

# Health is mounted directly under /api
api_router.include_router(health_router, prefix="")

# Extraction (Gemini) must be before generic OCR (/documents/{id}/extract vs /documents/{id}/ocr)
api_router.include_router(extraction_router, prefix="/documents", tags=["extraction"])
# Sarvam OCR — sole provider
api_router.include_router(ocr_router, prefix="/documents", tags=["sarvam-ocr"])
api_router.include_router(triage_router, prefix="/documents", tags=["triage"])
api_router.include_router(preprocessing_router, prefix="/documents", tags=["preprocessing"])
# Documents
api_router.include_router(documents_router, prefix="/documents", tags=["documents"])
