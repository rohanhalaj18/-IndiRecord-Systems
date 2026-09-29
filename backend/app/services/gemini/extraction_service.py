"""Gemini Semantic Field Extraction — orchestrates OCR → Gemini → confidence.

Pipeline:
  SARVAM OCR (raw) → GEMINI (document understanding) → field extraction → normalization → confidence → validation (not yet)

Per spec:
- Document type: RTC | MUTATION | SURVEY_SKETCH | UNKNOWN with confidence
- Fields depend on document type, never hallucinate
- Evidence per field (evidence substring + page + source_block_ids)
- final confidence = weighted OCR + Gemini (transparent, labeled system_confidence)
- Store: documents, ocr_results, extracted_land_records, validation_results (separate collections)

If Gemini fails, raw OCR result MUST remain available.
"""

import logging
import time
import datetime
from typing import Any, Dict, List, Optional

from app.core.config import settings
from app.services.gemini.gemini_client import call_gemini

logger = logging.getLogger("land_record.gemini.extraction")


def _compute_confidences(ocr_result: Dict[str, Any], gemini_result: Dict[str, Any]) -> Dict[str, Any]:
    """Compute ocr_confidence, gemini_confidence, final system_confidence.

    ocr_confidence: mean of OCR block confidences (0-1)
    gemini_confidence: mean of extracted field confidences where value not null, or doc_type confidence if no fields
    final_confidence (system_confidence): weighted combination, transparent, configurable via settings
    Keep all underlying values.
    """
    # OCR confidence
    blocks = ocr_result.get("all_boxes") or []
    if not blocks:
        # fallback to pages
        for pg in ocr_result.get("pages", []):
            blocks.extend(pg.get("blocks", []))
    ocr_confs = [b.get("confidence", 0) for b in blocks if isinstance(b.get("confidence"), (int, float))]
    ocr_conf = round(sum(ocr_confs) / len(ocr_confs), 3) if ocr_confs else 0.0

    # Gemini confidence: mean of fields where value not null + doc_type confidence
    fields = gemini_result.get("fields", [])
    gem_confs = [f.get("confidence", 0) for f in fields if f.get("value") is not None and isinstance(f.get("confidence"), (int, float))]
    if gem_confs:
        gem_conf = round(sum(gem_confs) / len(gem_confs), 3)
    else:
        # Use document_type confidence if no fields extracted
        dt = gemini_result.get("document_type", {})
        gem_conf = round(float(dt.get("confidence", 0.0)), 3) if isinstance(dt.get("confidence"), (int, float)) else 0.0

    # Weighted final (transparent, not calibrated)
    w_ocr = float(settings.extraction_ocr_weight)
    w_gem = float(settings.extraction_gemini_weight)
    # Normalize weights if not 1.0
    total = w_ocr + w_gem
    if total > 0:
        w_ocr, w_gem = w_ocr / total, w_gem / total
    final = round(w_ocr * ocr_conf + w_gem * gem_conf, 3)

    return {
        "ocr_confidence": ocr_conf,
        "gemini_confidence": gem_conf,
        "system_confidence": final,
        "weights": {"ocr": w_ocr, "gemini": w_gem},
        "label": "system_confidence",
        "note": "Weighted OCR + Gemini, not calibrated. Later: db + GIS + cross-doc validation.",
    }


def _normalize_gemini_result(gemini_raw: Dict[str, Any], ocr_result: Dict[str, Any]) -> Dict[str, Any]:
    """Normalize Gemini raw into canonical schema for storage.

    Ensures fields have normalized keys: name, value, confidence, status, page, evidence, source_block_ids, unit
    Also ensures document_type shape {value, confidence}
    """
    dt = gemini_raw.get("document_type", {})
    if isinstance(dt, str):
        dt = {"value": dt, "confidence": 0.85}
    if "value" not in dt:
        dt["value"] = "UNKNOWN"
    if "confidence" not in dt:
        dt["confidence"] = 0.5

    fields = gemini_raw.get("fields", [])
    # Ensure each field has all keys
    normalized_fields: List[Dict[str, Any]] = []
    for f in fields:
        if not isinstance(f, dict):
            continue
        nf = {
            "name": f.get("name") or f.get("field") or "unknown",
            "value": f.get("value"),
            "confidence": round(float(f.get("confidence", 0.0)), 3) if f.get("confidence") is not None else 0.0,
            "status": f.get("status", "MISSING" if f.get("value") is None else "EXTRACTED"),
            "page": f.get("page"),
            "evidence": f.get("evidence"),
            "source_block_ids": f.get("source_block_ids", []),
        }
        if "unit" in f and f["unit"] is not None:
            nf["unit"] = f["unit"]
        normalized_fields.append(nf)

    additional = gemini_raw.get("additional_fields", [])
    warnings = gemini_raw.get("warnings", [])

    return {
        "document_type": {"value": dt["value"], "confidence": round(float(dt["confidence"]), 3)},
        "fields": normalized_fields,
        "additional_fields": additional if isinstance(additional, list) else [],
        "warnings": warnings if isinstance(warnings, list) else [],
    }


async def extract_with_gemini(document_id: str, force: bool = False) -> Dict[str, Any]:
    """Main entry: Sarvam OCR (cached) → Gemini document understanding → structured extraction.

    Stores result in `extracted_land_records` + `documents.extraction_result`.
    Never loses raw OCR if Gemini fails (raw OCR stays in ocr_results).
    """
    from fastapi import HTTPException
    from app.services import document_service
    from app.services.ocr.sarvam_pipeline import get_sarvam_ocr_result

    start = time.time()

    if not force:
        cached = await get_extraction_result(document_id, raise_if_missing=False)
        if cached:
            logger.info("Gemini extraction cached for %s", document_id)
            return cached

    # Ensure OCR exists
    try:
        ocr_result = await get_sarvam_ocr_result(document_id, raise_if_missing=True)
    except HTTPException as e:
        # If OCR not found, raise 422 with hint (don't auto-run OCR per spec — separate endpoints)
        if e.status_code == 404:
            raise HTTPException(status_code=422, detail=f"Sarvam OCR not found for {document_id}. Run POST /api/documents/{document_id}/ocr first.")
        raise

    # Call Gemini (with mock fallback, preserves anti-hallucination)
    t_gem_start = time.time()
    try:
        gemini_raw = await call_gemini(ocr_result)
        gemini_elapsed = time.time() - t_gem_start
    except Exception as e:
        logger.exception("Gemini call failed for %s: %s", document_id, e)
        # Preserve OCR, return error but don't lose OCR
        raise HTTPException(status_code=502, detail=f"Gemini extraction failed: {e}. Sarvam OCR result is still available at GET /api/documents/{document_id}/ocr")

    # Handle Gemini returning invalid JSON already handled in call_gemini (falls back to mock)
    normalized = _normalize_gemini_result(gemini_raw, ocr_result)

    # Compute confidences
    conf_meta = _compute_confidences(ocr_result, normalized)

    elapsed = time.time() - start
    result = {
        "document_id": document_id,
        "document_type": normalized["document_type"],
        "fields": normalized["fields"],
        "additional_fields": normalized["additional_fields"],
        "warnings": normalized["warnings"],
        "confidence": conf_meta,  # contains ocr/gemini/system
        "system_confidence": conf_meta["system_confidence"],
        "ocr_confidence": conf_meta["ocr_confidence"],
        "gemini_confidence": conf_meta["gemini_confidence"],
        "providers": {"ocr": "sarvam", "extraction": "gemini", "gemini_model": settings.gemini_model},
        "elapsed_seconds": round(elapsed, 2),
        "gemini_elapsed_seconds": round(gemini_elapsed, 2),
        "timestamp": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "raw_gemini": gemini_raw,  # preserve full Gemini raw for audit
    }

    # Persist
    try:
        from app.services.document_service import _IN_MEMORY_STORE, _mongo_available
        from app.core.database import get_mongo_db

        ts = datetime.datetime.now(datetime.timezone.utc)

        if document_id in _IN_MEMORY_STORE:
            _IN_MEMORY_STORE[document_id]["extraction_result"] = result
            _IN_MEMORY_STORE[document_id]["extraction_at"] = ts
            _IN_MEMORY_STORE[document_id]["document_type"] = normalized["document_type"]["value"]

        if await _mongo_available():
            try:
                db = get_mongo_db()
                # New collection per spec: extracted_land_records
                await db["extracted_land_records"].update_one(
                    {"document_id": document_id},
                    {"$set": {**result, "updated_at": ts}},
                    upsert=True,
                )
                # Also update documents for join convenience
                await db["documents"].update_one(
                    {"id": document_id},
                    {"$set": {"extraction_result": result, "extraction_at": ts, "document_type": normalized["document_type"]["value"]}},
                )
                # validation_results placeholder (empty for now, but collection created)
                # We ensure validation_results collection exists by inserting baseline if missing?
                # For now, ensure at least no error
                logger.info("Gemini extraction persisted to extracted_land_records + documents for %s", document_id)
            except Exception as e:
                logger.debug("mongo extraction persist failed: %s", e)
    except Exception as e:
        logger.warning("persist extraction failed: %s", e)

    logger.info("Gemini extraction done %s type=%s fields=%d system_conf=%.2f %.2fs", document_id, normalized["document_type"]["value"], len(normalized["fields"]), conf_meta["system_confidence"], elapsed)
    return result


async def get_extraction_result(document_id: str, raise_if_missing: bool = True):
    """Retrieve structured extraction (checks extracted_land_records + documents)."""
    from fastapi import HTTPException
    from app.services.document_service import _IN_MEMORY_STORE, _mongo_available
    from app.core.database import get_mongo_db

    meta = _IN_MEMORY_STORE.get(document_id, {})
    if meta and "extraction_result" in meta:
        return meta["extraction_result"]

    if await _mongo_available():
        try:
            db = get_mongo_db()
            doc = await db["extracted_land_records"].find_one({"document_id": document_id})
            if doc:
                if "_id" in doc:
                    doc.pop("_id")
                _IN_MEMORY_STORE.setdefault(document_id, {})["extraction_result"] = doc
                return doc
            # Fallback to documents collection
            d = await db["documents"].find_one({"id": document_id}, {"extraction_result": 1})
            if d and "extraction_result" in d:
                _IN_MEMORY_STORE.setdefault(document_id, {})["extraction_result"] = d["extraction_result"]
                return d["extraction_result"]
        except Exception as e:
            logger.debug("mongo get extraction failed: %s", e)

    if raise_if_missing:
        raise HTTPException(status_code=404, detail=f"Extraction not found for {document_id}. Run POST /api/documents/{document_id}/extract first.")
    return None
