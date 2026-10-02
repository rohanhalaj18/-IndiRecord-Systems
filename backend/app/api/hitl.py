"""Human-in-the-Loop (HITL) Review & Verification API.

Enables revenue officers, sub-registrars, and data verification operators to:
1. Review automated Gemini extractions against Sarvam OCR bounding boxes.
2. Verify or correct low-confidence, uncertain, or ambiguous fields.
3. Flag discrepancies for ground re-survey or physical document inspection.
4. Officially certify and approve land records into the permanent registry.
"""

import datetime
import logging
from typing import Any, Dict, List, Optional
from fastapi import APIRouter, HTTPException, Path
from pydantic import BaseModel, Field

from app.services import document_service
from app.services.document_service import _IN_MEMORY_STORE, _mongo_available
from app.core.database import get_mongo_db

logger = logging.getLogger("land_record.api.hitl")

router = APIRouter()

# In-memory store for HITL reviews
_HITL_IN_MEMORY: Dict[str, Dict[str, Any]] = {}


def _now_iso() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


class FieldReviewAction(BaseModel):
    field_name: str
    action: str = Field(..., description="VERIFIED | CORRECTED | FLAGGED | REJECTED")
    original_value: Optional[Any] = None
    corrected_value: Optional[Any] = None
    comment: Optional[str] = None


class HITLReviewSubmission(BaseModel):
    decision: str = Field(default="APPROVED", description="APPROVED | FLAGGED_FOR_REINSPECTION | REJECTED | IN_PROGRESS")
    reviewer_name: str = Field(default="Revenue Officer")
    reviewer_designation: Optional[str] = Field(default="Sub-Registrar / Revenue Inspector")
    review_notes: Optional[str] = None
    field_actions: List[FieldReviewAction] = []


@router.get(
    "/{document_id}/hitl",
    summary="Get Human-in-the-Loop review status and audit history",
    response_model=Dict[str, Any],
)
async def get_hitl_status(
    document_id: str = Path(..., description="Document ID"),
):
    """Retrieve existing HITL review or initialize pending status."""
    # Ensure document exists
    await document_service.get_document(document_id)

    # 1. Check in-memory store
    if document_id in _HITL_IN_MEMORY:
        return _HITL_IN_MEMORY[document_id]

    # 2. Check MongoDB
    if await _mongo_available():
        try:
            db = get_mongo_db()
            record = await db["hitl_reviews"].find_one({"document_id": document_id})
            if record:
                if "_id" in record:
                    record.pop("_id")
                _HITL_IN_MEMORY[document_id] = record
                return record
        except Exception as e:
            logger.warning("Mongo fetch HITL review failed: %s", e)

    # 3. Default pending state
    default_state = {
        "document_id": document_id,
        "status": "PENDING_REVIEW",
        "reviewer_name": None,
        "reviewer_designation": None,
        "reviewed_at": None,
        "review_notes": None,
        "verified_fields": {},
        "corrected_fields": {},
        "flagged_fields": [],
        "audit_trail": [
            {
                "event": "PIPELINE_EXTRACTION_COMPLETED",
                "timestamp": _now_iso(),
                "details": "Automated Gemini extraction ready for officer verification",
            }
        ],
        "created_at": _now_iso(),
        "updated_at": _now_iso(),
    }
    _HITL_IN_MEMORY[document_id] = default_state
    return default_state


@router.post(
    "/{document_id}/hitl/review",
    summary="Submit Human-in-the-Loop field verification, corrections, and final decision",
    response_model=Dict[str, Any],
)
async def submit_hitl_review(
    document_id: str = Path(..., description="Document ID"),
    payload: HITLReviewSubmission = ...,
):
    """Save human review actions, apply field corrections, and update record certification."""
    doc = await document_service.get_document(document_id)
    now = _now_iso()

    existing = await get_hitl_status(document_id)
    verified_fields = dict(existing.get("verified_fields", {}))
    corrected_fields = dict(existing.get("corrected_fields", {}))
    flagged_fields = list(existing.get("flagged_fields", []))
    audit_trail = list(existing.get("audit_trail", []))

    # Process field actions
    corrections_for_extraction = {}
    for action in payload.field_actions:
        fname = action.field_name
        if action.action == "VERIFIED":
            verified_fields[fname] = {
                "verified": True,
                "verified_by": payload.reviewer_name,
                "timestamp": now,
                "comment": action.comment,
            }
            audit_trail.append({
                "event": "FIELD_VERIFIED",
                "field": fname,
                "by": payload.reviewer_name,
                "timestamp": now,
            })
        elif action.action == "CORRECTED":
            corrected_fields[fname] = {
                "original": action.original_value,
                "corrected": action.corrected_value,
                "corrected_by": payload.reviewer_name,
                "timestamp": now,
                "comment": action.comment,
            }
            corrections_for_extraction[fname] = action.corrected_value
            audit_trail.append({
                "event": "FIELD_CORRECTED",
                "field": fname,
                "original": action.original_value,
                "corrected": action.corrected_value,
                "by": payload.reviewer_name,
                "timestamp": now,
            })
        elif action.action == "FLAGGED":
            if fname not in flagged_fields:
                flagged_fields.append(fname)
            audit_trail.append({
                "event": "FIELD_FLAGGED",
                "field": fname,
                "reason": action.comment or "Flagged for manual re-inspection",
                "by": payload.reviewer_name,
                "timestamp": now,
            })

    # Add final decision audit
    audit_trail.append({
        "event": f"DECISION_{payload.decision}",
        "decision": payload.decision,
        "by": payload.reviewer_name,
        "designation": payload.reviewer_designation,
        "notes": payload.review_notes,
        "timestamp": now,
    })

    review_record = {
        "document_id": document_id,
        "status": payload.decision,
        "reviewer_name": payload.reviewer_name,
        "reviewer_designation": payload.reviewer_designation,
        "reviewed_at": now,
        "review_notes": payload.review_notes,
        "verified_fields": verified_fields,
        "corrected_fields": corrected_fields,
        "flagged_fields": flagged_fields,
        "audit_trail": audit_trail,
        "updated_at": now,
    }
    _HITL_IN_MEMORY[document_id] = review_record

    # Update extraction_result if fields were corrected
    if corrections_for_extraction:
        try:
            from app.services.gemini.extraction_service import get_extraction_result
            ext = await get_extraction_result(document_id, raise_if_missing=False)
            if ext and "fields" in ext:
                for f in ext["fields"]:
                    fn = f.get("name")
                    if fn in corrections_for_extraction:
                        f["original_value"] = f.get("value")
                        f["value"] = corrections_for_extraction[fn]
                        f["status"] = "CORRECTED_BY_OFFICER"
                        f["confidence"] = 1.0
                        f["verified_by"] = payload.reviewer_name

                # Persist updated extraction
                if document_id in _IN_MEMORY_STORE:
                    _IN_MEMORY_STORE[document_id]["extraction_result"] = ext

                if await _mongo_available():
                    db = get_mongo_db()
                    await db["extracted_land_records"].update_one(
                        {"document_id": document_id},
                        {"$set": {"fields": ext["fields"], "updated_at": now}},
                    )
                    await db["documents"].update_one(
                        {"id": document_id},
                        {"$set": {"extraction_result": ext}},
                    )
        except Exception as e:
            logger.warning("Error propagating HITL corrections to extraction: %s", e)

    # Update document status in storage
    doc_status = "CERTIFIED" if payload.decision == "APPROVED" else ("REJECTED" if payload.decision == "REJECTED" else "UNDER_REVIEW")
    if document_id in _IN_MEMORY_STORE:
        _IN_MEMORY_STORE[document_id]["status"] = doc_status
        _IN_MEMORY_STORE[document_id]["hitl_status"] = review_record

    # Persist review to Mongo
    if await _mongo_available():
        try:
            db = get_mongo_db()
            await db["hitl_reviews"].update_one(
                {"document_id": document_id},
                {"$set": review_record},
                upsert=True,
            )
            await db["documents"].update_one(
                {"id": document_id},
                {"$set": {"status": doc_status, "hitl_review": review_record}},
            )
        except Exception as e:
            logger.warning("Mongo persist HITL review failed: %s", e)

    logger.info("HITL review submitted for %s: decision=%s by %s", document_id, payload.decision, payload.reviewer_name)
    return review_record
