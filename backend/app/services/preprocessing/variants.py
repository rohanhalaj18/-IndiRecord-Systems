"""Variant Generator — creates multiple candidate images for OCR suitability.

Generates:
  original, grayscale, contrast, light_denoise, adaptive_threshold

Each is conservative, no destructive global threshold by default.
"""

import logging
from typing import Dict

import cv2
import numpy as np

from app.core.config import settings

logger = logging.getLogger("land_record.preprocessing.variants")


def _to_grayscale(image: np.ndarray) -> np.ndarray:
    if len(image.shape) == 3:
        return cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    return image.copy()


def _from_grayscale(gray: np.ndarray, to_bgr: bool = True) -> np.ndarray:
    if to_bgr:
        return cv2.cvtColor(gray, cv2.COLOR_GRAY2BGR)
    return gray


def variant_original(image: np.ndarray) -> np.ndarray:
    return image.copy()


def variant_grayscale(image: np.ndarray) -> np.ndarray:
    """Grayscale only, preserve original tones."""
    gray = _to_grayscale(image)
    # Keep as BGR for consistent pipeline (or grayscale? Keep BGR for scorer consistency)
    # For OCR, grayscale as BGR is fine
    return _from_grayscale(gray, to_bgr=True)


def variant_contrast(image: np.ndarray) -> np.ndarray:
    """Grayscale + conservative CLAHE (and mild illumination correction if needed)."""
    gray = _to_grayscale(image)
    # Check if CLAHE needed: use settings but conservatively
    if not settings.preprocess_clahe_enabled:
        return _from_grayscale(gray, to_bgr=True)

    # Conservative CLAHE: default clip 2.0 tile 8, but use milder for handwriting
    # We respect config
    try:
        clahe = cv2.createCLAHE(clipLimit=settings.preprocess_clahe_clip_limit, tileGridSize=(settings.preprocess_clahe_tile_grid, settings.preprocess_clahe_tile_grid))
        enhanced = clahe.apply(gray)
        return _from_grayscale(enhanced, to_bgr=True)
    except Exception as e:
        logger.warning("variant_contrast CLAHE failed: %s", e)
        return _from_grayscale(gray, to_bgr=True)


def variant_light_denoise(image: np.ndarray) -> np.ndarray:
    """Light denoise: median 3 + CLAHE, not heavy NLM.

    Preserves handwriting strokes, thin Kannada matras.
    Only applied if image is noisy, but we generate variant regardless for scoring.
    """
    gray = _to_grayscale(image)
    # Light median filtering (3) - removes salt-pepper without destroying strokes
    # Avoid heavy Gaussian blur
    try:
        # Use median 3 for light denoise, not fastNlMeans h=10
        denoised = cv2.medianBlur(gray, 3)
        # Then mild contrast
        if settings.preprocess_clahe_enabled:
            clahe = cv2.createCLAHE(clipLimit=1.5, tileGridSize=(8, 8))  # milder than default
            denoised = clahe.apply(denoised)
        return _from_grayscale(denoised, to_bgr=True)
    except Exception as e:
        logger.warning("variant_light_denoise failed: %s", e)
        return _from_grayscale(gray, to_bgr=True)


def variant_adaptive_threshold(image: np.ndarray) -> np.ndarray:
    """Adaptive threshold only when appropriate — conservative.

    Uses Gaussian adaptive with block 11 C2, but only if image is not too noisy/faded.
    Returns BGR binary (0/255) for consistency.
    """
    gray = _to_grayscale(image)
    try:
        # Use settings
        block = settings.preprocess_binarization_block_size
        if block % 2 == 0:
            block += 1
        if block < 3:
            block = 11
        c = settings.preprocess_binarization_c
        method = settings.preprocess_binarization_method

        if method == "otsu":
            _, binary = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
        else:
            binary = cv2.adaptiveThreshold(gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, block, c)

        # Return as BGR for scorer consistency (binary as BGR)
        return _from_grayscale(binary, to_bgr=True)
    except Exception as e:
        logger.warning("variant_adaptive_threshold failed: %s", e)
        return _from_grayscale(gray, to_bgr=True)


def variant_illumination_correction(image: np.ndarray) -> np.ndarray:
    """Optional background normalization for uneven lighting.

    Uses large median blur to estimate background, then normalize.
    Conservative - only for debug variant, not selected by default unless scorer likes it.
    """
    try:
        gray = _to_grayscale(image)
        # Estimate background via large median blur (51)
        bg = cv2.medianBlur(gray, 51)
        # Avoid division by zero
        # Normalize: gray * (mean(bg) / bg)
        # Use float
        gray_f = gray.astype(np.float32)
        bg_f = bg.astype(np.float32) + 1.0
        mean_bg = float(np.mean(bg_f))
        # Normalized
        norm = gray_f * (mean_bg / bg_f)
        norm = np.clip(norm, 0, 255).astype(np.uint8)
        # Mild contrast after
        if settings.preprocess_clahe_enabled:
            clahe = cv2.createCLAHE(clipLimit=1.2, tileGridSize=(8, 8))
            norm = clahe.apply(norm)
        return _from_grayscale(norm, to_bgr=True)
    except Exception as e:
        logger.warning("illumination correction failed: %s", e)
        return _from_grayscale(_to_grayscale(image), to_bgr=True)


def generate_variants(image: np.ndarray, include_illumination: bool = False) -> Dict[str, np.ndarray]:
    """Generate all candidate variants for scoring.

    Always includes: original, grayscale, contrast, light_denoise, adaptive_threshold
    Optionally includes illumination if background variation high (decided by caller).
    """
    variants = {}
    try:
        variants["original"] = variant_original(image)
    except Exception as e:
        logger.warning("variant original failed: %s", e)
        variants["original"] = image.copy()

    try:
        variants["grayscale"] = variant_grayscale(image)
    except Exception as e:
        logger.warning("variant grayscale failed: %s", e)

    try:
        variants["contrast"] = variant_contrast(image)
    except Exception as e:
        logger.warning("variant contrast failed: %s", e)

    try:
        variants["light_denoise"] = variant_light_denoise(image)
    except Exception as e:
        logger.warning("variant light_denoise failed: %s", e)

    try:
        variants["adaptive_threshold"] = variant_adaptive_threshold(image)
    except Exception as e:
        logger.warning("variant adaptive_threshold failed: %s", e)

    if include_illumination:
        try:
            variants["illumination"] = variant_illumination_correction(image)
        except Exception as e:
            logger.warning("variant illumination failed: %s", e)

    logger.info("generated %d variants: %s", len(variants), list(variants.keys()))
    return variants
