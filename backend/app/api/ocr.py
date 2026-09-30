"""Sarvam OCR routes — sole OCR provider per Stage spec.

POST /api/documents/{document_id}/ocr  → Sarvam OCR (raw preserved)
GET  /api/documents/{document_id}/ocr  → stored Sarvam result
GET  /api/documents/{document_id}/ocr/raw → complete raw Sarvam response (debug)
"""

import logging

from fastapi import APIRouter, HTTPException, Query

from app.schemas.sarvam import SarvamOcrResponse
from app.services.ocr.sarvam_pipeline import get_sarvam_ocr_result, run_sarvam_ocr

logger = logging.getLogger("land_record.api.ocr")

router = APIRouter()


@router.post(
    "/{document_id}/ocr",
    response_model=SarvamOcrResponse,
    summary="Run Sarvam OCR (sole OCR provider)",
    description="DOCUMENT → PREPROCESSING → SARVAM OCR → RAW OCR OUTPUT. "
    "Preserves complete raw Sarvam response, bounding boxes, confidence, language. "
    "Never discards raw output. OCR does NOT extract semantic fields — that is Gemini's job. "
    "Stored in ocr_results + documents collections.",
)
async def ocr_document(
    document_id: str,
    force: bool = Query(default=False, description="Re-run even if cached"),
):
    logger.info("Sarvam OCR request for %s force=%s", document_id, force)
    try:
        result = await run_sarvam_ocr(document_id, force=force)
        return SarvamOcrResponse(**result)
    except HTTPException:
        raise
    except Exception as e:
        logger.exception("Sarvam OCR failed for %s", document_id)
        raise HTTPException(status_code=500, detail=f"Sarvam OCR failed: {e}")


@router.get(
    "/{document_id}/ocr",
    response_model=SarvamOcrResponse,
    summary="Get Sarvam OCR result",
)
async def get_ocr(document_id: str):
    try:
        result = await get_sarvam_ocr_result(document_id, raise_if_missing=True)
        return SarvamOcrResponse(**result)
    except HTTPException:
        raise
    except Exception as e:
        logger.exception("get Sarvam OCR failed for %s", document_id)
        raise HTTPException(status_code=500, detail=str(e))


@router.get(
    "/{document_id}/ocr/raw",
    summary="Get complete raw Sarvam response (debug)",
)
async def get_ocr_raw(document_id: str):
    """Return ONLY the complete raw Sarvam API response (never discarded)."""
    try:
        result = await get_sarvam_ocr_result(document_id, raise_if_missing=True)
        return {"document_id": document_id, "raw_response": result.get("raw_response"), "provider": "sarvam"}
    except HTTPException:
        raise
    except Exception as e:
        logger.exception("get raw OCR failed for %s", document_id)
        raise HTTPException(status_code=500, detail=str(e))
