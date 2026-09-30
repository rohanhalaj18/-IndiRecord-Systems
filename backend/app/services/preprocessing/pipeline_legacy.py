"""Preprocessing pipeline orchestrator.

Implements: PDF → images → orientation → deskew → denoise → CLAHE → binarize
Preserves original, saves processed separately, logs per step, handles errors.
"""

import logging
import time
from pathlib import Path
from typing import List, Tuple

import cv2
import numpy as np

from app.core.config import settings
from app.services.preprocessing.pdf_renderer import pdf_bytes_to_images, is_pdf_bytes
from app.services.preprocessing.transforms import (
    binarize,
    correct_orientation,
    denoise,
    deskew,
    enhance_contrast,
    resize_if_large,
)
from app.utils.storage import get_storage

logger = logging.getLogger("land_record.preprocessing.pipeline")


def _load_image_from_bytes(data: bytes) -> np.ndarray:
    """Decode image bytes (jpg/png/tiff) to BGR."""
    nparr = np.frombuffer(data, np.uint8)
    img = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
    if img is None:
        # Try via Pillow fallback for tiff variants
        try:
            from PIL import Image
            import io

            pil = Image.open(io.BytesIO(data))
            # Convert to RGB then BGR
            if pil.mode == "RGBA":
                pil = pil.convert("RGB")
            elif pil.mode == "L":
                pil = pil.convert("RGB")
            elif pil.mode != "RGB":
                pil = pil.convert("RGB")
            rgb = np.array(pil)
            img = cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)
        except Exception as e:
            raise ValueError(f"Failed to decode image: {e}") from e
    if img is None:
        raise ValueError("Failed to decode image bytes")
    return img


def _save_processed_image(img: np.ndarray, relative_path: str) -> str:
    """Encode img as PNG and save via storage. Returns absolute path."""
    # Ensure PNG encoding
    success, buf = cv2.imencode(".png", img)
    if not success:
        raise ValueError("Failed to encode processed image as PNG")
    storage = get_storage()
    # Save bytes
    return storage.save(buf.tobytes(), relative_path)


def preprocess_single_image(
    img: np.ndarray, page_idx: int
) -> Tuple[np.ndarray, List[str]]:
    """Apply pipeline to single BGR image. Returns (processed, logs)."""
    logs: List[str] = []
    # Keep original untouched; work on copy
    current = img.copy()
    # Resize if too large for performance
    try:
        h, w = current.shape[:2]
        if max(h, w) > 3000:
            current = resize_if_large(current, 3000)
            logs.append(f"resize: {w}x{h} -> {current.shape[1]}x{current.shape[0]}")
    except Exception as e:
        logs.append(f"resize: error {e}")

    # 1. Orientation
    try:
        current, msg = correct_orientation(
            current, enabled=settings.preprocess_orientation_enabled
        )
        logs.append(msg)
        logger.debug("page %d %s", page_idx, msg)
    except Exception as e:
        logs.append(f"orientation: error {e}")
        logger.warning("page %d orientation failed: %s", page_idx, e)

    # 2. Deskew
    try:
        current, msg = deskew(current, enabled=settings.preprocess_deskew_enabled)
        logs.append(msg)
        logger.debug("page %d %s", page_idx, msg)
    except Exception as e:
        logs.append(f"deskew: error {e}")

    # 3. Denoise
    try:
        current, msg = denoise(
            current,
            enabled=settings.preprocess_denoise_enabled,
            h=settings.preprocess_denoise_h,
        )
        logs.append(msg)
    except Exception as e:
        logs.append(f"denoise: error {e}")

    # 4. Contrast (CLAHE)
    try:
        current, msg = enhance_contrast(
            current,
            enabled=settings.preprocess_clahe_enabled,
            clip_limit=settings.preprocess_clahe_clip_limit,
            tile_grid=settings.preprocess_clahe_tile_grid,
        )
        logs.append(msg)
    except Exception as e:
        logs.append(f"clahe: error {e}")

    # 5. Binarization
    try:
        current, msg = binarize(
            current,
            enabled=settings.preprocess_binarization_enabled,
            method=settings.preprocess_binarization_method,
            block_size=settings.preprocess_binarization_block_size,
            c=settings.preprocess_binarization_c,
        )
        logs.append(msg)
    except Exception as e:
        logs.append(f"binarize: error {e}")

    return current, logs


async def preprocess_document(document_id: str) -> dict:
    """Main service: preprocess document by id.

    Returns dict with document_id, pages_processed, status, processed_images, logs.
    Raises HTTPException for not found / unsupported.
    """
    from fastapi import HTTPException

    from app.services import document_service
    from app.utils.storage import get_storage

    start = time.time()
    logger.info("preprocessing document %s", document_id)

    # Fetch metadata
    try:
        doc = await document_service.get_document(document_id)
    except HTTPException:
        raise
    except Exception as e:
        logger.error("get_document failed for %s: %s", document_id, e)
        raise HTTPException(status_code=404, detail=f"Document {document_id} not found")

    storage = get_storage()
    # Load original bytes
    try:
        raw = storage.get(doc.storage_path)
    except Exception as e:
        logger.error("failed to read original file %s: %s", doc.storage_path, e)
        raise HTTPException(status_code=500, detail=f"Failed to read original file: {e}")

    # Determine if PDF or image, convert to list of BGR images
    images: List[np.ndarray] = []
    original_saves: List[str] = []
    is_pdf = doc.file_type == ".pdf" or is_pdf_bytes(raw)

    try:
        if is_pdf:
            images = pdf_bytes_to_images(raw, dpi=settings.preprocess_dpi)
            logger.info("PDF document %s: %d pages at %d dpi", document_id, len(images), settings.preprocess_dpi)
        else:
            img = _load_image_from_bytes(raw)
            images = [img]
            logger.info("Image document %s: %dx%d", document_id, img.shape[1], img.shape[0])
    except Exception as e:
        logger.error("failed to decode document %s: %s", document_id, e, exc_info=True)
        raise HTTPException(status_code=422, detail=f"Failed to decode document: {e}")

    # Process each page
    processed_paths: List[str] = []
    original_paths: List[str] = []
    all_logs: List[str] = []
    status = "completed"
    errors: List[str] = []

    for idx, img in enumerate(images):
        page_num = idx + 1
        # Save original rendered page as PNG for comparison (preserve original)
        try:
            # For PDF, we have rendered original; for image, original is the image itself
            # Save original page under processed folder as original
            rel_original = f"processed/{document_id}/page_{page_num:03d}_original.png"
            # Encode original img as PNG
            ok, buf = cv2.imencode(".png", img)
            if ok:
                storage.save(buf.tobytes(), rel_original)
                original_paths.append(rel_original)
            else:
                logger.warning("failed to encode original page %d", page_num)
        except Exception as e:
            logger.warning("failed to save original page %d: %s", page_num, e)
            errors.append(f"page {page_num} original save: {e}")

        # Process
        try:
            processed, logs = preprocess_single_image(img, page_idx=page_num)
            all_logs.extend([f"page {page_num}: {m}" for m in logs])

            # Save processed
            rel_processed = f"processed/{document_id}/page_{page_num:03d}_processed.png"
            _save_processed_image(processed, rel_processed)
            processed_paths.append(rel_processed)
            logger.info("page %d processed: %s", page_num, "; ".join(logs))
        except Exception as e:
            logger.error("page %d preprocessing failed: %s", page_num, e, exc_info=True)
            errors.append(f"page {page_num}: {e}")
            status = "completed_with_errors"

    elapsed = time.time() - start
    logger.info(
        "preprocessing document %s done: %d pages, status=%s, %.2fs, logs=%d",
        document_id,
        len(images),
        status,
        elapsed,
        len(all_logs),
    )

    # Update document metadata in Mongo/in-memory with preprocessing info
    # We store preprocessing result in same document via update
    try:
        # Try to update Mongo doc with preprocessing fields
        from app.services.document_service import _IN_MEMORY_STORE
        from app.core.database import get_mongo_db

        update_fields = {
            "preprocess_status": status,
            "pages_processed": len(images),
            "processed_images": processed_paths,
            "original_images": original_paths,
            "preprocess_logs": all_logs,
            "preprocess_errors": errors,
            "status": "PROCESSING" if status == "completed" else "REVIEW_REQUIRED",
        }

        # Update in-memory (always)
        if document_id in _IN_MEMORY_STORE:
            _IN_MEMORY_STORE[document_id].update(update_fields)

        # Update Mongo if available
        try:
            from app.services.document_service import _mongo_available

            if await _mongo_available():
                db = get_mongo_db()
                await db["documents"].update_one(
                    {"id": document_id}, {"$set": update_fields}
                )
        except Exception as e:
            logger.debug("mongo update for preprocess failed: %s", e)

    except Exception as e:
        logger.warning("failed to update document metadata after preprocess: %s", e)

    return {
        "document_id": document_id,
        "pages_processed": len(images),
        "status": status,
        "processed_images": processed_paths,
        "original_images": original_paths,
        "logs": all_logs,
        "errors": errors,
        "elapsed_seconds": round(elapsed, 2),
    }
