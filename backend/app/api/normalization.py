import logging

from fastapi import APIRouter, HTTPException, Query

from app.schemas.normalization import NormalizationResponse
from app.services.normalization.service import normalize_land_record

logger = logging.getLogger("land_record.api.normalization")

router = APIRouter()


@router.post(
    "/{document_id}/normalize",
    response_model=NormalizationResponse,
    summary="Normalize extracted land-record fields",
    description="Normalizes owner (TitleCase), survey/khata (upper, slash), area (2.5 AC → 2.5 acre), village/district/taluk (TitleCase, abbr expand), mutation (upper, date DD/MM/YYYY). Preserves original, stores normalized + rule.",
)
async def normalize(
    document_id: str,
    force: bool = Query(default=False, description="Re-run even if cached"),
):
    logger.info("Normalization request for %s force=%s", document_id, force)
    if not force:
        from app.services.document_service import _IN_MEMORY_STORE, _mongo_available
        from app.core.database import get_mongo_db

        meta = _IN_MEMORY_STORE.get(document_id, {})
        if "normalization_result" in meta and not force:
            try:
                return NormalizationResponse(**meta["normalization_result"])
            except Exception:
                pass
        if await _mongo_available():
            try:
                db = get_mongo_db()
                doc = await db["documents"].find_one({"id": document_id}, {"normalization_result": 1})
                if doc and "normalization_result" in doc and not force:
                    return NormalizationResponse(**doc["normalization_result"])
            except Exception:
                pass

    try:
        result = await normalize_land_record(document_id)
        return NormalizationResponse(**result)
    except HTTPException:
        raise
    except Exception as e:
        logger.exception("Normalization failed for %s", document_id)
        raise HTTPException(status_code=500, detail=f"Normalization failed: {e}")


@router.get(
    "/{document_id}/normalize",
    response_model=NormalizationResponse,
    summary="Get normalization result",
)
async def get_normalization(document_id: str):
    from app.services.document_service import _IN_MEMORY_STORE, _mongo_available
    from app.core.database import get_mongo_db

    meta = _IN_MEMORY_STORE.get(document_id, {})
    if "normalization_result" in meta:
        return NormalizationResponse(**meta["normalization_result"])
    if await _mongo_available():
        try:
            db = get_mongo_db()
            doc = await db["documents"].find_one({"id": document_id}, {"normalization_result": 1})
            if doc and "normalization_result" in doc:
                return NormalizationResponse(**doc["normalization_result"])
        except Exception:
            pass
    raise HTTPException(status_code=404, detail=f"Normalization not found for {document_id}. Run POST /api/documents/{document_id}/normalize first.")
