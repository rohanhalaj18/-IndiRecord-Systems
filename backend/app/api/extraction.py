import logging

from fastapi import APIRouter, HTTPException, Query

from app.schemas.extraction import ExtractionResponse
from app.services.extraction.service import extract_land_record

logger = logging.getLogger("land_record.api.extraction")

router = APIRouter()


@router.post(
    "/{document_id}/extract",
    response_model=ExtractionResponse,
    summary="Extract structured land-record fields",
    description="Hybrid regex + rules + dictionary + light NLP on fused OCR text. Returns per-field value + confidence (and unit for area). Configurable dictionaries for Indian terminology.",
)
async def extract(
    document_id: str,
    force: bool = Query(default=False, description="Re-run even if cached"),
):
    logger.info("Extraction request for %s force=%s", document_id, force)
    # Check cache if not force
    if not force:
        from app.services.document_service import _IN_MEMORY_STORE, _mongo_available
        from app.core.database import get_mongo_db

        # Try memory
        meta = _IN_MEMORY_STORE.get(document_id, {})
        if "extraction_result" in meta and not force:
            try:
                return ExtractionResponse(**meta["extraction_result"])
            except Exception:
                pass
        if await _mongo_available():
            try:
                db = get_mongo_db()
                doc = await db["documents"].find_one({"id": document_id}, {"extraction_result": 1})
                if doc and "extraction_result" in doc and not force:
                    return ExtractionResponse(**doc["extraction_result"])
            except Exception:
                pass

    try:
        result = await extract_land_record(document_id)
        return ExtractionResponse(**result)
    except HTTPException:
        raise
    except Exception as e:
        logger.exception("Extraction failed for %s", document_id)
        raise HTTPException(status_code=500, detail=f"Extraction failed: {e}")


@router.get(
    "/{document_id}/extract",
    response_model=ExtractionResponse,
    summary="Get last extraction result",
)
async def get_extraction(document_id: str):
    from app.services.document_service import _IN_MEMORY_STORE, _mongo_available
    from app.core.database import get_mongo_db

    meta = _IN_MEMORY_STORE.get(document_id, {})
    if "extraction_result" in meta:
        return ExtractionResponse(**meta["extraction_result"])
    if await _mongo_available():
        try:
            db = get_mongo_db()
            doc = await db["documents"].find_one({"id": document_id}, {"extraction_result": 1})
            if doc and "extraction_result" in doc:
                return ExtractionResponse(**doc["extraction_result"])
        except Exception:
            pass
    raise HTTPException(status_code=404, detail=f"Extraction not found for {document_id}. Run POST /api/documents/{document_id}/extract first.")
