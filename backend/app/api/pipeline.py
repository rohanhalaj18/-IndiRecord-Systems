"""Pipeline API — auto chain PREPROCESS → SARVAM OCR → GEMINI EXTRACTION.

POST /api/documents/{id}/pipeline  -> 202 Accepted + background task
GET  /api/documents/{id}/pipeline/status -> current progress
GET  /api/documents/{id}/pipeline -> alias for status (debug)
"""

import logging
from fastapi import APIRouter, BackgroundTasks, HTTPException, Query

from app.services.pipeline.orchestrator import get_pipeline_status, run_full_pipeline
from app.services import document_service

logger = logging.getLogger("land_record.api.pipeline")

router = APIRouter()


@router.post(
    "/{document_id}/pipeline",
    summary="Run full auto pipeline (preprocess → ocr → extract)",
    description="Enqueues background chain. Returns 202 immediately. Poll GET /pipeline/status for progress. Opt-out via auto_pipeline=false at upload or force re-run via ?force=true. Default auto_pipeline config is true.",
    status_code=202,
)
async def start_pipeline(
    document_id: str,
    background_tasks: BackgroundTasks,
    profile: str = Query(default="UNKNOWN", description="Preprocess profile: PRINTED/HANDWRITTEN/MIXED/MAP/UNKNOWN"),
    force: bool = Query(default=False, description="Re-run even if cached extraction exists"),
    auto: bool = Query(default=True, description="internal flag for tracking"),
):
    # Validate document exists
    try:
        await document_service.get_document(document_id)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=404, detail=str(e))

    # Validate profile
    profile = profile.upper()
    if profile not in ("PRINTED", "HANDWRITTEN", "MIXED", "MAP", "UNKNOWN"):
        raise HTTPException(status_code=400, detail="profile must be PRINTED/HANDWRITTEN/MIXED/MAP/UNKNOWN")

    # Idempotency: if not force and already completed, return current status with 200 semantics (but we return 202 with status)
    existing = await get_pipeline_status(document_id)
    if existing and not force and existing.get("overall_status") == "completed":
        return existing

    # If already running and not force, return current (avoid duplicate jobs)
    if existing and not force and existing.get("overall_status") in ("running", "queued"):
        logger.info("pipeline already %s for %s, returning existing", existing.get("overall_status"), document_id)
        return existing

    logger.info("pipeline enqueue %s profile=%s force=%s", document_id, profile, force)
    # Initialize queued status immediately so poll sees it
    from app.services.pipeline.orchestrator import _persist_status, _new_pipeline_status

    # Create queued entry if not exists or force
    queued = _new_pipeline_status(document_id)
    queued.update({"overall_status": "queued", "stage": "queued", "auto": auto})
    await _persist_status(document_id, queued)

    # Enqueue background
    background_tasks.add_task(run_full_pipeline, document_id, profile, force, auto)

    # Return queued status
    cur = await get_pipeline_status(document_id)
    return cur


@router.get(
    "/{document_id}/pipeline/status",
    summary="Get pipeline progress",
)
async def get_status(document_id: str):
    # Also validate doc exists to give 404 early
    try:
        await document_service.get_document(document_id)
    except HTTPException:
        raise
    cur = await get_pipeline_status(document_id, raise_if_missing=False)
    if cur is None:
        # Return synthetic pending if never started
        from app.services.pipeline.orchestrator import _new_pipeline_status

        cur = _new_pipeline_status(document_id)
        cur.update({"overall_status": "not_started", "stage": "not_started"})
        return cur
    return cur


@router.get(
    "/{document_id}/pipeline",
    summary="Get pipeline status (alias)",
)
async def get_pipeline_alias(document_id: str):
    return await get_status(document_id)
