"""Preprocessing pipeline orchestrator — now adaptive (see adaptive_pipeline.py).

Legacy single-variant pipeline preserved in pipeline_legacy.py for history.
Current: delegates to adaptive_preprocess_document which generates multiple
candidates and picks best via OCR-suitability scoring.

Original pipeline: PDF → images → orientation → deskew → denoise → CLAHE → binarize (always)
New: ANALYSIS → VARIANTS (original/grayscale/contrast/light_denoise/adaptive_threshold) → SCORING → BEST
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


async def preprocess_document(document_id: str, profile: str = "UNKNOWN") -> dict:
    """Adaptive entry point — delegates to adaptive pipeline.

    Keeps backwards compatible return (pages_processed, processed_images, etc.)
    plus new adaptive fields: pages with variants/scores, debug_images, profile.
    Legacy pipeline preserved in pipeline_legacy.py.
    """
    from app.services.preprocessing.adaptive_pipeline import adaptive_preprocess_document

    return await adaptive_preprocess_document(document_id, profile=profile)
