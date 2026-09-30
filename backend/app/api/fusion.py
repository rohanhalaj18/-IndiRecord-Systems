import logging

from fastapi import APIRouter, HTTPException, Query

from app.schemas.fusion import FusionResponse
from app.services.ocr.fusion import get_fusion_result, run_fusion

logger = logging.getLogger("land_record.api.fusion")

router = APIRouter()


@router.post(
    "/{document_id}/ocr/fuse",
    response_model=FusionResponse,
    summary="Fuse OCR results from multiple engines",
    description="Runs PaddleOCR, Tesseract, TrOCR (handwritten), Regional via triage language, compares via IoU, calculates transparent confidence (weighted + agreement bonus - disagreement penalty), returns HIGH/MEDIUM/LOW/CONFLICT.",
)
async def fuse_ocr(
    document_id: str,
    force: bool = Query(default=False, description="Re-run even if cached"),
    language: str = Query(default=None, description="Override language, e.g. kn"),
):
    logger.info("Fusion request for %s force=%s lang=%s", document_id, force, language)
    try:
        result = await run_fusion(document_id, force=force, language_override=language)
        return FusionResponse(**result)
    except HTTPException:
        raise
    except Exception as e:
        logger.exception("Fusion failed for %s", document_id)
        raise HTTPException(status_code=500, detail=f"Fusion failed: {e}")


@router.get(
    "/{document_id}/ocr/fuse",
    response_model=FusionResponse,
    summary="Get fused OCR result",
)
async def get_fusion(document_id: str):
    try:
        result = await get_fusion_result(document_id, raise_if_missing=True)
        return FusionResponse(**result)
    except HTTPException:
        raise
    except Exception as e:
        logger.exception("get fusion failed for %s", document_id)
        raise HTTPException(status_code=500, detail=str(e))
