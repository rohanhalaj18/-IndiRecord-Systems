"""Gemini Semantic Extraction — stage: Sarvam OCR → Gemini → field extraction → confidence.

POST /api/documents/{document_id}/extract   → send stored Sarvam OCR to Gemini, extract structured fields
GET  /api/documents/{document_id}/extraction → returns structured extraction (per spec: /extraction)
GET  /api/documents/{document_id}/extract   → alias for backwards compat
"""

import logging

from fastapi import APIRouter, HTTPException, Query

from app.schemas.sarvam import GeminiExtractionResponse
from app.services.gemini.extraction_service import extract_with_gemini, get_extraction_result

logger = logging.getLogger("land_record.api.extraction")

router = APIRouter()


@router.post(
    "/{document_id}/extract",
    response_model=GeminiExtractionResponse,
    summary="Gemini semantic field extraction (from Sarvam OCR)",
    description="Sends stored Sarvam OCR result to Gemini for document understanding. "
    "Classifies document_type (RTC/MUTATION/SURVEY_SKETCH/UNKNOWN), extracts fields "
    "depending on type (never hallucinates), returns evidence + source_block_ids for bbox highlighting, "
    "confidence (ocr/gemini/system) weighted. Stores in extracted_land_records.",
)
async def extract(
    document_id: str,
    force: bool = Query(default=False, description="Re-run even if cached"),
):
    logger.info("Gemini extraction request for %s force=%s", document_id, force)
    try:
        result = await extract_with_gemini(document_id, force=force)
        return GeminiExtractionResponse(**result)
    except HTTPException:
        raise
    except Exception as e:
        logger.exception("Gemini extraction failed for %s", document_id)
        raise HTTPException(status_code=500, detail=f"Extraction failed: {e}")


@router.get(
    "/{document_id}/extraction",
    response_model=GeminiExtractionResponse,
    summary="Get structured Gemini extraction (spec endpoint)",
)
async def get_extraction_spec(document_id: str):
    """GET /api/documents/{document_id}/extraction — spec endpoint."""
    try:
        result = await get_extraction_result(document_id, raise_if_missing=True)
        return GeminiExtractionResponse(**result)
    except HTTPException:
        raise
    except Exception as e:
        logger.exception("get extraction failed for %s", document_id)
        raise HTTPException(status_code=500, detail=str(e))


@router.get(
    "/{document_id}/extract",
    response_model=GeminiExtractionResponse,
    summary="Get last extraction result (alias)",
)
async def get_extraction(document_id: str):
    """Alias for GET /extraction for backwards compat."""
    try:
        result = await get_extraction_result(document_id, raise_if_missing=True)
        return GeminiExtractionResponse(**result)
    except HTTPException:
        raise
    except Exception as e:
        logger.exception("get extraction failed for %s", document_id)
        raise HTTPException(status_code=500, detail=str(e))
