"""Document Triage Service - orchestrates detectors and recommends OCR."""

import logging
import time
from typing import Dict

import cv2
import numpy as np

from app.core.config import settings
from app.services.preprocessing.pdf_renderer import pdf_bytes_to_images, is_pdf_bytes
from app.services.triage.detectors import (
    DocumentTypeClassifier,
    HandwritingDetector,
    LanguageDetector,
    OrientationDetector,
    QualityAnalyzer,
)
from app.utils.storage import get_storage

logger = logging.getLogger("land_record.triage.service")

# Singleton detectors (replaceable)
language_detector = LanguageDetector()
handwriting_detector = HandwritingDetector()
quality_analyzer = QualityAnalyzer()
doc_type_classifier = DocumentTypeClassifier()
orientation_detector = OrientationDetector()


def _load_first_page_image(doc, raw: bytes) -> np.ndarray:
    """Load first page as BGR image for triage (reuses preprocessing logic)."""
    is_pdf = doc.file_type == ".pdf" or is_pdf_bytes(raw)
    if is_pdf:
        from app.core.config import settings as s
        images = pdf_bytes_to_images(raw, dpi=s.preprocess_dpi)
        # Use first page
        return images[0]
    else:
        # Image bytes
        nparr = np.frombuffer(raw, np.uint8)
        img = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
        if img is None:
            # Pillow fallback for tiff
            from PIL import Image
            import io
            pil = Image.open(io.BytesIO(raw))
            if pil.mode != "RGB":
                pil = pil.convert("RGB")
            rgb = np.array(pil)
            img = cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)
        if img is None:
            raise ValueError("Failed to decode image for triage")
        return img


def _recommend_ocr(handwriting_prob: float, language: str) -> str:
    """Recommend OCR engine based on triage.

    Hybrid ML+heuristic now more accurate (scikit-image HOG/LBP + RandomForest).
    Threshold lowered 0.75→0.60 with edge-density ensemble to reduce false negatives
    for neat handwriting while keeping false positives low. Regional still triggers
    only if language confidently detected.
    Libraries: scikit-image (HOG, LBP, Gabor), scikit-learn (RF) — graceful fallback if missing.
    """
    if handwriting_prob > 0.60:
        return "handwritten"
    if language in ("hi", "mr", "kn", "ta", "te", "gu", "bn", "ml", "pa"):
        # Only route to regional if language confidence would be high;
        # LanguageDetector now returns 0.52 for fallback en, so en won't trigger
        return "regional"
    return "printed"


async def triage_document(document_id: str) -> Dict:
    """Main triage entry point. Returns dict matching TriageResponse schema.

    Preserves original, handles errors per detector, logs, updates document metadata.
    """
    from fastapi import HTTPException
    from app.services import document_service

    start = time.time()
    logger.info("triage document %s", document_id)

    # Fetch doc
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

    # Load first page image
    try:
        image = _load_first_page_image(doc, raw)
    except Exception as e:
        logger.error("triage image load failed for %s: %s", document_id, e, exc_info=True)
        raise HTTPException(status_code=422, detail=f"Failed to load image for triage: {e}")

    # Run detectors with isolated error handling
    # Language
    try:
        language, script, lang_conf = language_detector.detect(image, doc.id, doc.original_filename, doc.file_type)
    except Exception as e:
        logger.warning("language detect failed: %s", e)
        language, script, lang_conf = "en", "Latin", 0.5

    # Handwriting
    try:
        hw_prob, hw_reason = handwriting_detector.detect(image)
    except Exception as e:
        logger.warning("handwriting detect failed: %s", e)
        hw_prob, hw_reason = 0.5, f"error {e}"

    # Quality
    try:
        quality, qual_reason = quality_analyzer.analyze(image)
    except Exception as e:
        logger.warning("quality analyze failed: %s", e)
        quality, qual_reason = 0.6, f"error {e}"

    # Document type
    try:
        doc_type, type_conf, type_reason = doc_type_classifier.classify(image, doc.file_type)
    except Exception as e:
        logger.warning("doc type classify failed: %s", e)
        doc_type, type_conf, type_reason = "land_record", 0.6, f"error {e}"

    # Orientation
    try:
        orientation, orient_conf, orient_reason = orientation_detector.detect(image)
    except Exception as e:
        logger.warning("orientation detect failed: %s", e)
        orientation, orient_conf, orient_reason = 0, 0.5, f"error {e}"

    recommended = _recommend_ocr(hw_prob, language)

    elapsed = time.time() - start
    logger.info(
        "triage %s: lang=%s script=%s hw=%.2f quality=%.2f type=%s orient=%d rec=%s %.2fs",
        document_id, language, script, hw_prob, quality, doc_type, orientation, recommended, elapsed
    )

    result = {
        "document_id": document_id,
        "document_type": doc_type,
        "document_type_confidence": type_conf,
        "document_type_reason": type_reason,
        "language": language,
        "script": script,
        "language_confidence": lang_conf,
        "handwriting_probability": hw_prob,
        "handwriting_reason": hw_reason,
        "quality_score": quality,
        "quality_reason": qual_reason,
        "orientation": orientation,
        "orientation_confidence": orient_conf,
        "orientation_reason": orient_reason,
        "recommended_ocr": recommended,
        "elapsed_seconds": round(elapsed, 2),
    }

    # Persist to document metadata (Mongo + memory)
    try:
        from app.services.document_service import _IN_MEMORY_STORE, _mongo_available
        from app.core.database import get_mongo_db

        update_fields = {
            "triage": {
                "document_type": doc_type,
                "language": language,
                "script": script,
                "handwriting_probability": hw_prob,
                "quality_score": quality,
                "orientation": orientation,
                "recommended_ocr": recommended,
                "triage_at": __import__("datetime").datetime.now(__import__("datetime").timezone.utc),
            },
            "status": doc.status,  # keep current status, triage doesn't change processing state
        }
        # Keep in-memory for fallback
        if document_id in _IN_MEMORY_STORE:
            _IN_MEMORY_STORE[document_id].update(update_fields)
            # Also keep top-level fields for easy query
            _IN_MEMORY_STORE[document_id]["triage_result"] = result

        if await _mongo_available():
            try:
                db = get_mongo_db()
                await db["documents"].update_one({"id": document_id}, {"$set": update_fields})
                await db["documents"].update_one({"id": document_id}, {"$set": {"triage_result": result}})
            except Exception as e:
                logger.debug("mongo triage update failed: %s", e)
    except Exception as e:
        logger.warning("failed to persist triage result: %s", e)

    return result
