from fastapi import APIRouter

from app.api.documents import router as documents_router
from app.api.extraction import router as extraction_router
from app.api.hitl import router as hitl_router
from app.api.fusion import router as fusion_router
from app.api.gis import router as gis_router
from app.api.handwriting import router as handwriting_router
from app.api.health import router as health_router
from app.api.normalization import router as normalization_router
from app.api.ocr import router as ocr_router
from app.api.parcels import router as parcels_router
from app.api.pipeline import router as pipeline_router
from app.api.preprocessing import router as preprocessing_router
from app.api.triage import router as triage_router

api_router = APIRouter()

# Health is mounted directly under /api
api_router.include_router(health_router, prefix="")

# Pipeline orchestrator — must be before generic {id} routes to avoid shadowing /pipeline
api_router.include_router(pipeline_router, prefix="/documents", tags=["pipeline"])
# Extraction (Gemini) must be before generic OCR (/documents/{id}/extract vs /documents/{id}/ocr)
api_router.include_router(extraction_router, prefix="/documents", tags=["extraction"])
# Human-in-the-Loop Review & Verification
api_router.include_router(hitl_router, prefix="/documents", tags=["human-in-the-loop"])
# Sarvam OCR — sole provider
api_router.include_router(ocr_router, prefix="/documents", tags=["sarvam-ocr"])
api_router.include_router(triage_router, prefix="/documents", tags=["triage"])
api_router.include_router(preprocessing_router, prefix="/documents", tags=["preprocessing"])
# Fusion & Normalization
api_router.include_router(fusion_router, prefix="/documents", tags=["fusion"])
api_router.include_router(normalization_router, prefix="/documents", tags=["normalization"])
# Handwriting TrOCR (standalone, not per-document)
api_router.include_router(handwriting_router, prefix="/ocr", tags=["handwriting"])
# Stage 10: GIS / Cadastral
api_router.include_router(parcels_router, prefix="/parcels", tags=["cadastral-parcels"])
api_router.include_router(gis_router, prefix="/gis", tags=["gis-validation"])
# Documents
api_router.include_router(documents_router, prefix="/documents", tags=["documents"])
