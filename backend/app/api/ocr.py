import logging

from fastapi import APIRouter, HTTPException, Query

from app.schemas.ocr import OcrResponse
from app.services.ocr.service import get_ocr_result, run_ocr

logger = logging.getLogger("land_record.api.ocr")

router = APIRouter()


@router.post(
    "/{document_id}/ocr",
    response_model=OcrResponse,
    summary="Run OCR (routed by triage)",
    description="Routes to PaddleOCR / Regional / Handwriting (TrOCR placeholder) / Tesseract fallback based on triage. Stores result, returns boxes with bbox, confidence, engine.",
)
async def ocr_document(
    document_id: str,
    force: bool = Query(default=False, description="Re-run even if cached"),
    language: str = Query(default=None, description="Override language, e.g. kn, hi, en"),
):
    logger.info("OCR request for %s force=%s lang=%s", document_id, force, language)
    try:
        result = await run_ocr(document_id, force=force, language_override=language)
        return OcrResponse(**result)
    except HTTPException:
        raise
    except Exception as e:
        logger.exception("OCR failed for %s", document_id)
        raise HTTPException(status_code=500, detail=f"OCR failed: {e}")


@router.get(
    "/{document_id}/ocr",
    response_model=OcrResponse,
    summary="Get OCR result",
)
async def get_ocr(document_id: str):
    try:
        result = await get_ocr_result(document_id, raise_if_missing=True)
        return OcrResponse(**result)
    except HTTPException:
        raise
    except Exception as e:
        logger.exception("get OCR failed for %s", document_id)
        raise HTTPException(status_code=500, detail=str(e))
