"""OCR service - orchestrates router, stores results, handles multi-page."""

import logging
import time
from typing import Dict, List

import cv2
import numpy as np

from app.core.config import settings
from app.services.ocr.adapters import OcrRouter
from app.services.preprocessing.pdf_renderer import pdf_bytes_to_images, is_pdf_bytes
from app.utils.storage import get_storage

logger = logging.getLogger("land_record.ocr.service")

router = OcrRouter()


def _detect_language_from_text(text: str) -> str | None:
    """Lightweight script detection from OCR text unicode ranges."""
    if not text or not text.strip():
        return None
    # Count characters per script
    counts = {"kn": 0, "hi": 0, "ta": 0, "te": 0, "gu": 0, "bn": 0, "ml": 0, "pa": 0}
    for ch in text:
        o = ord(ch)
        if 0x0C80 <= o <= 0x0CFF:
            counts["kn"] += 1
        elif 0x0900 <= o <= 0x097F:
            # Devanagari covers hi, mr
            counts["hi"] += 1
        elif 0x0B80 <= o <= 0x0BFF:
            counts["ta"] += 1
        elif 0x0C00 <= o <= 0x0C7F:
            counts["te"] += 1
        elif 0x0A80 <= o <= 0x0AFF:
            counts["gu"] += 1
        elif 0x0980 <= o <= 0x09FF:
            counts["bn"] += 1
        elif 0x0D00 <= o <= 0x0D7F:
            counts["ml"] += 1
        elif 0x0A00 <= o <= 0x0A7F:
            counts["pa"] += 1
    # Find max
    max_lang = max(counts, key=lambda k: counts[k])
    if counts[max_lang] > 5:  # need at least 5 chars of that script to be confident
        return max_lang
    return None


def _load_pages_for_ocr(doc, raw: bytes, use_processed: bool = True) -> List[np.ndarray]:
    """Load pages for OCR: prefer processed images if available, else raw.

    Returns list of BGR images (one per page).
    """
    storage = get_storage()
    # Try to load processed images if they exist (from Stage 2)
    processed_dir = storage._full(f"processed/{doc.id}")  # type: ignore
    if use_processed and processed_dir.exists():
        # Look for page_*_processed.png
        processed_files = sorted(processed_dir.glob("page_*_processed.png"))
        if processed_files:
            images = []
            for p in processed_files:
                # Respect OCR_MAX_PAGES
                if len(images) >= settings.ocr_max_pages:
                    break
                nparr = np.frombuffer(p.read_bytes(), np.uint8)
                img = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
                if img is not None:
                    images.append(img)
            if images:
                logger.info("OCR using %d processed pages for %s", len(images), doc.id)
                return images

    # Fallback: render from original
    is_pdf = doc.file_type == ".pdf" or is_pdf_bytes(raw)
    if is_pdf:
        images = pdf_bytes_to_images(raw, dpi=settings.preprocess_dpi)
        # Limit pages
        if len(images) > settings.ocr_max_pages:
            images = images[: settings.ocr_max_pages]
        logger.info("OCR rendering PDF %s: %d pages", doc.id, len(images))
        return images
    else:
        # Single image
        nparr = np.frombuffer(raw, np.uint8)
        img = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
        if img is None:
            from PIL import Image
            import io
            pil = Image.open(io.BytesIO(raw))
            if pil.mode != "RGB":
                pil = pil.convert("RGB")
            rgb = np.array(pil)
            img = cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)
        if img is None:
            raise ValueError("Failed to decode image for OCR")
        return [img]


async def run_ocr(document_id: str, force: bool = False, language_override: str = None) -> Dict:
    """Run OCR for document, store and return result.

    Uses triage to determine language/recommended engine if available.
    """
    from fastapi import HTTPException
    from app.services import document_service

    start = time.time()
    logger.info("OCR start for %s force=%s lang_override=%s", document_id, force, language_override)

    # Check if already has OCR result and not force
    if not force:
        existing = await get_ocr_result(document_id, raise_if_missing=False)
        if existing:
            logger.info("OCR cached for %s, returning existing", document_id)
            return existing

    # Fetch document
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

    # Determine language and recommended OCR from triage if available
    language = language_override or settings.default_language
    recommended = "printed"
    script = None
    # Try to get triage result
    try:
        from app.services.triage.service import triage_document  # avoid circular
        from app.services.document_service import _IN_MEMORY_STORE, _mongo_available
        from app.core.database import get_mongo_db

        triage_result = None
        # Check memory
        meta = _IN_MEMORY_STORE.get(document_id, {})
        if "triage_result" in meta:
            triage_result = meta["triage_result"]
        elif await _mongo_available():
            try:
                db = get_mongo_db()
                d = await db["documents"].find_one({"id": document_id}, {"triage_result": 1})
                if d and "triage_result" in d:
                    triage_result = d["triage_result"]
            except Exception:
                pass

        if triage_result:
            language = language_override or triage_result.get("language", language)
            recommended = triage_result.get("recommended_ocr", recommended)
            script = triage_result.get("script")
            logger.info("OCR using triage: lang=%s rec=%s", language, recommended)
        else:
            # No triage yet - do quick language hint from filename
            from app.services.triage.detectors import LanguageDetector

            # Load first page for quick language guess (reuse detectors)
            try:
                ld = LanguageDetector()
                # Need image for lang detect - load first page
                first_img = _load_pages_for_ocr(doc, raw, use_processed=False)[0]
                lang, scr, _ = ld.detect(first_img, doc.id, doc.original_filename, doc.file_type)
                language = language_override or lang
                script = scr
                # Determine recommended from handwriting prob (quick) — threshold 0.75 after Stage 5 fix
                from app.services.triage.detectors import HandwritingDetector

                hw = HandwritingDetector()
                prob, _ = hw.detect(first_img)
                recommended = "handwritten" if prob > 0.75 else ("regional" if language in ("hi", "kn", "ta", "te", "gu", "bn", "ml", "mr", "pa") else "printed")
            except Exception as e:
                logger.debug("triage quick detect failed: %s", e)

    except Exception as e:
        logger.warning("Failed to get triage for OCR routing: %s", e)

    # Load pages
    try:
        pages = _load_pages_for_ocr(doc, raw, use_processed=True)
    except Exception as e:
        logger.error("OCR load pages failed for %s: %s", document_id, e, exc_info=True)
        raise HTTPException(status_code=422, detail=f"Failed to load pages for OCR: {e}")

    # Run OCR per page via router
    all_boxes = []
    page_results = []
    fallback_used = False
    engine_used = None

    for idx, img in enumerate(pages):
        page_num = idx + 1
        try:
            boxes, engine, fb = await router.recognize_with_router(img, language, recommended, page_num)
            all_boxes.extend(boxes)
            # Concatenate text for page
            page_text = " ".join([b["text"] for b in boxes if b["text"] and b["text"] != "(no text detected)"])
            # Mean confidence
            confs = [b["confidence"] for b in boxes if b["confidence"] > 0]
            mean_conf = float(sum(confs) / len(confs)) if confs else 0.0
            page_results.append({
                "page": page_num,
                "text": page_text,
                "boxes": boxes,
                "confidence": round(mean_conf, 2),
                "engine": engine,
                "language": language,
            })
            if engine_used is None:
                engine_used = engine
            if fb:
                fallback_used = True
            logger.info("OCR page %d: %d boxes engine=%s conf=%.2f", page_num, len(boxes), engine, mean_conf)
        except Exception as e:
            logger.error("OCR page %d failed: %s", page_num, e, exc_info=True)
            page_results.append({
                "page": page_num,
                "text": "",
                "boxes": [],
                "confidence": 0.0,
                "engine": "fallback",
                "language": language,
            })
            fallback_used = True

    # Post-OCR language correction from recognized text (script via unicode)
    # Only if no explicit override and triage was fallback (en low conf) — allows printed English to stay en
    if not language_override:
        try:
            combined_text = " ".join([r["text"] for r in page_results])
            detected = _detect_language_from_text(combined_text)
            if detected and detected != language:
                # Trust detected if it has strong script evidence (≥5 chars) and original was low-conf fallback
                # Our triage now defaults to en 0.52, so any detected regional should override
                logger.info("Post-OCR language correction %s -> %s", language, detected)
                language = detected
                from app.services.triage.detectors import LANGUAGE_SCRIPT_MAP

                script = LANGUAGE_SCRIPT_MAP.get(language, script)
                # Update per-page and box language to keep consistency
                for r in page_results:
                    r["language"] = language
                for b in all_boxes:
                    b["language"] = language
        except Exception as e:
            logger.debug("post-OCR lang detect failed: %s", e)

    elapsed = time.time() - start
    result = {
        "document_id": document_id,
        "pages": len(pages),
        "engine_used": engine_used or "fallback",
        "language": language,
        "script": script,
        "recommended_ocr": recommended,
        "results": page_results,
        "raw_boxes": all_boxes,
        "elapsed_seconds": round(elapsed, 2),
        "fallback_used": fallback_used,
    }

    # Persist
    try:
        from app.services.document_service import _IN_MEMORY_STORE, _mongo_available
        from app.core.database import get_mongo_db
        import datetime

        update_fields = {
            "ocr_result": result,
            "ocr_at": datetime.datetime.now(datetime.timezone.utc),
            "status": "COMPLETED" if not fallback_used else "COMPLETED",
        }
        if document_id in _IN_MEMORY_STORE:
            _IN_MEMORY_STORE[document_id].update(update_fields)
            _IN_MEMORY_STORE[document_id]["ocr_result"] = result

        if await _mongo_available():
            try:
                db = get_mongo_db()
                await db["documents"].update_one({"id": document_id}, {"$set": update_fields})
                await db["documents"].update_one({"id": document_id}, {"$set": {"ocr_result": result}})
            except Exception as e:
                logger.debug("mongo ocr update failed: %s", e)
    except Exception as e:
        logger.warning("persist OCR result failed: %s", e)

    logger.info("OCR done for %s: %d pages, %d boxes, engine=%s fallback=%s %.2fs", document_id, len(pages), len(all_boxes), engine_used, fallback_used, elapsed)
    return result


async def get_ocr_result(document_id: str, raise_if_missing: bool = True):
    from fastapi import HTTPException
    from app.services.document_service import _IN_MEMORY_STORE, _mongo_available
    from app.core.database import get_mongo_db

    # Check memory
    meta = _IN_MEMORY_STORE.get(document_id)
    if meta and "ocr_result" in meta:
        return meta["ocr_result"]

    if await _mongo_available():
        try:
            db = get_mongo_db()
            doc = await db["documents"].find_one({"id": document_id}, {"ocr_result": 1})
            if doc and "ocr_result" in doc:
                # Also cache in memory for next call
                if document_id in _IN_MEMORY_STORE:
                    _IN_MEMORY_STORE[document_id]["ocr_result"] = doc["ocr_result"]
                else:
                    # Store minimal
                    _IN_MEMORY_STORE[document_id] = {"ocr_result": doc["ocr_result"]}
                return doc["ocr_result"]
        except Exception as e:
            logger.debug("mongo get ocr failed: %s", e)

    if raise_if_missing:
        raise HTTPException(status_code=404, detail=f"OCR result not found for {document_id}. Run POST /api/documents/{document_id}/ocr first.")
    return None
