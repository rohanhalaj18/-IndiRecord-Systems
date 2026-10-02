"""Sarvam OCR pipeline — orchestrates preprocessing → Sarvam API, stores raw output.

Single entry: run_sarvam_ocr(document_id) -> ocr_result dict (with raw_response preserved).
Never discards raw Sarvam output.
"""

import logging
import time
from typing import Dict

import cv2
import numpy as np

from app.core.config import settings
from app.services.ocr.sarvam_service import sarvam_provider
from app.services.preprocessing.pdf_renderer import is_pdf_bytes, pdf_bytes_to_images
from app.utils.storage import get_storage

logger = logging.getLogger("land_record.ocr.sarvam_pipeline")


def _load_pages_for_sarvam(doc, raw: bytes):
    """Load document bytes for Sarvam.

    If PDF, we send PDF bytes directly (Sarvam can handle PDF).
    If image, send image bytes. For multi-page images we send as PNG(s) via pipeline.
    Approach: if PDF, call Sarvam with PDF bytes once (multi-page handled by Sarvam).
    If image, encode as PNG and call Sarvam.
    For fallback rendering path, we also support per-page preprocessing.
    """
    is_pdf = doc.file_type == ".pdf" or is_pdf_bytes(raw)
    if is_pdf:
        return [("application/pdf", raw)]
    # Check if we have processed image available (use it if exists)
    try:
        storage = get_storage()
        processed_dir = storage._full(f"processed/{doc.id}")  # type: ignore
        if processed_dir.exists():
            files = sorted(processed_dir.glob("page_*_processed.png"))
            if files:
                items = []
                for p in files[: settings.ocr_max_pages]:
                    data = p.read_bytes()
                    items.append(("image/png", data))
                if items:
                    logger.info("Sarvam using %d processed images for %s", len(items), doc.id)
                    return items
    except Exception as e:
        logger.debug("check processed for Sarvam failed: %s", e)

    # Default: original raw image bytes, infer mime
    ext = (doc.file_type or ".png").lower()
    mime = {
        ".png": "image/png",
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".tiff": "image/tiff",
        ".tif": "image/tiff",
        ".pdf": "application/pdf",
    }.get(ext, "image/png")
    return [(mime, raw)]


async def run_sarvam_ocr(document_id: str, force: bool = False) -> Dict:
    """Run Sarvam OCR for document, store and return result (raw preserved).

    Steps:
      1. If cached and not force, return existing ocr_result (which includes raw_response)
      2. Load document bytes (PDF preferred as single call, images as PNG)
      3. Call Sarvam per payload, merge raw responses into unified raw_response
      4. Build normalized pages/blocks + concatenated_text (but keep raw_response intact)
      5. Persist to `ocr_results` collection + documents.ocr_result
    """
    from fastapi import HTTPException
    from app.services import document_service

    start = time.time()
    logger.info("Sarvam OCR start %s force=%s", document_id, force)

    if not force:
        cached = await get_sarvam_ocr_result(document_id, raise_if_missing=False)
        if cached:
            logger.info("Sarvam OCR cached for %s", document_id)
            return cached

    try:
        doc = await document_service.get_document(document_id)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=404, detail=str(e))

    storage = get_storage()
    try:
        raw = storage.get(doc.storage_path)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to read file: {e}")

    payloads = _load_pages_for_sarvam(doc, raw)
    # If multiple payloads (processed pages), call Sarvam per page and merge
    raw_responses = []
    elapsed_total = 0.0
    for idx, (mime, data) in enumerate(payloads):
        t0 = time.time()
        try:
            raw_resp = await sarvam_provider.parse_document(data, mime)
        except Exception as e:
            logger.exception("Sarvam parse failed payload %d: %s", idx, e)
            raw_resp = {
                "status": "error",
                "error": str(e),
                "pages": [{"page_number": idx + 1, "blocks": [{"text": "", "bbox": [0, 0, 100, 20], "confidence": 0.0, "block_id": f"block_{idx+1}_0"}]}],
            }
        elapsed_total += time.time() - t0
        raw_responses.append(raw_resp)

    # Merge raw responses if multiple pages were sent separately
    if len(raw_responses) == 1:
        merged_raw = raw_responses[0]
    else:
        # Merge pages arrays
        merged_pages = []
        for resp in raw_responses:
            pages = resp.get("pages") or resp.get("data", {}).get("pages") or []
            for pg in pages:
                # Re-number sequentially if needed
                if "page_number" not in pg:
                    pg["page_number"] = len(merged_pages) + 1
                merged_pages.append(pg)
        merged_raw = {
            "request_id": raw_responses[0].get("request_id", "merged"),
            "status": "success",
            "pages": merged_pages,
            "_merged": True,
            "_parts": raw_responses,
        }

    elapsed = time.time() - start
    ocr_result = sarvam_provider.build_ocr_result(document_id, merged_raw, elapsed_seconds=elapsed)

    # Add extra metadata
    ocr_result["provider"] = merged_raw.get("provider", "sarvam")
    ocr_result["language_hint"] = doc.file_type  # placeholder
    ocr_result["mime_type"] = payloads[0][0] if payloads else "unknown"

    # Persist: both in `ocr_results` collection and `documents` for backwards compat
    try:
        from app.services.document_service import _IN_MEMORY_STORE, _mongo_available
        from app.core.database import get_mongo_db
        import datetime

        ts = datetime.datetime.now(datetime.timezone.utc)

        # In-memory
        if document_id in _IN_MEMORY_STORE:
            _IN_MEMORY_STORE[document_id]["ocr_result"] = ocr_result
            _IN_MEMORY_STORE[document_id]["ocr_at"] = ts
            _IN_MEMORY_STORE[document_id]["status"] = "COMPLETED"
        else:
            # minimal
            _IN_MEMORY_STORE[document_id] = {"ocr_result": ocr_result, "ocr_at": ts}

        if await _mongo_available():
            try:
                db = get_mongo_db()
                # Upsert into ocr_results collection (new spec)
                await db["ocr_results"].update_one(
                    {"document_id": document_id},
                    {"$set": {**ocr_result, "updated_at": ts}},
                    upsert=True,
                )
                # Also update documents collection for join convenience
                await db["documents"].update_one(
                    {"id": document_id},
                    {"$set": {"ocr_result": ocr_result, "ocr_at": ts, "status": "COMPLETED"}},
                )
                logger.info("Sarvam OCR persisted to mongo ocr_results + documents for %s", document_id)
            except Exception as e:
                logger.debug("mongo sarvam persist failed: %s", e)
    except Exception as e:
        logger.warning("persist Sarvam OCR failed: %s", e)

    logger.info("Sarvam OCR done %s: %d pages %d blocks %.2fs", document_id, ocr_result.get("page_count", 0), ocr_result.get("total_blocks", 0), elapsed)
    return ocr_result


async def get_sarvam_ocr_result(document_id: str, raise_if_missing: bool = True):
    """Retrieve stored Sarvam OCR result (checks ocr_results collection + documents)."""
    from fastapi import HTTPException
    from app.services.document_service import _IN_MEMORY_STORE, _mongo_available
    from app.core.database import get_mongo_db

    meta = _IN_MEMORY_STORE.get(document_id, {})
    if meta and "ocr_result" in meta:
        return meta["ocr_result"]

    if await _mongo_available():
        try:
            db = get_mongo_db()
            # Prefer ocr_results collection
            doc = await db["ocr_results"].find_one({"document_id": document_id})
            if doc:
                if "_id" in doc:
                    doc.pop("_id")
                # cache in memory
                _IN_MEMORY_STORE.setdefault(document_id, {})["ocr_result"] = doc
                return doc
            # Fallback to documents collection
            d = await db["documents"].find_one({"id": document_id}, {"ocr_result": 1})
            if d and "ocr_result" in d:
                _IN_MEMORY_STORE.setdefault(document_id, {})["ocr_result"] = d["ocr_result"]
                return d["ocr_result"]
        except Exception as e:
            logger.debug("mongo get sarvam failed: %s", e)

    if raise_if_missing:
        raise HTTPException(status_code=404, detail=f"Sarvam OCR result not found for {document_id}. Run POST /api/documents/{document_id}/ocr first.")
    return None
