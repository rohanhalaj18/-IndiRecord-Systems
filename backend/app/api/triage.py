import logging

from fastapi import APIRouter, HTTPException

from app.schemas.triage import TriageResponse
from app.services.triage.service import triage_document

logger = logging.getLogger("land_record.api.triage")

router = APIRouter()


@router.post(
    "/{document_id}/triage",
    response_model=TriageResponse,
    summary="Triage document before OCR",
    description="Determines document_type, language/script, handwriting probability, quality, orientation and recommended OCR. Heuristic, replaceable detectors.",
)
async def triage(document_id: str):
    logger.info("triage request for %s", document_id)
    try:
        result = await triage_document(document_id)
        return TriageResponse(**result)
    except HTTPException:
        raise
    except Exception as e:
        logger.exception("triage failed for %s", document_id)
        raise HTTPException(status_code=500, detail=f"Triage failed: {e}")


@router.get(
    "/{document_id}/triage",
    response_model=TriageResponse,
    summary="Get last triage result",
    description="Returns last stored triage if available, else triggers triage.",
)
async def get_triage(document_id: str):
    # Try to return stored result if exists
    from app.services import document_service
    from app.core.database import get_mongo_db

    # Check in-memory first
    from app.services.document_service import _IN_MEMORY_STORE, _mongo_available

    # Try Mongo/in-memory stored triage_result
    meta = _IN_MEMORY_STORE.get(document_id)
    if meta and "triage_result" in meta:
        return TriageResponse(**meta["triage_result"])

    if await _mongo_available():
        try:
            db = get_mongo_db()
            doc = await db["documents"].find_one({"id": document_id}, {"triage_result": 1})
            if doc and "triage_result" in doc:
                # Remove _id
                return TriageResponse(**doc["triage_result"])
        except Exception:
            pass

    # No stored result, run triage
    return await triage(document_id)
