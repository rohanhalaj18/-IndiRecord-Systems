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
    """Grayscale + adaptive CLAHE tuned for faded land records."""
    gray = _to_grayscale(image)
    if not settings.preprocess_clahe_enabled:
        return _from_grayscale(gray, to_bgr=True)

    # Adaptive CLAHE: faded (low contrast / low dynamic range) needs stronger local contrast
    # Detect faded via image stats (no external quality dict to keep variant pure)
    try:
        mean = float(np.mean(gray))
        std = float(np.std(gray))
        p5, p95 = np.percentile(gray, [5, 95])
        dr = float(p95 - p5)
        is_faded = std < 30 or dr < 80 or mean > 200 or mean < 70
        if is_faded:
            # Faded: stronger CLAHE 3.0, smaller tiles 4x4 for local boost, plus gamma correction
            clip = 3.0
            tile = 4
            clahe = cv2.createCLAHE(clipLimit=clip, tileGridSize=(tile, tile))
            enhanced = clahe.apply(gray)
            # Gamma correction for faded (brighten midtones if mean high, darken if low)
            # Simple gamma 1.2 for faded bright, 0.9 for dark
            if mean > 180:
                # Overexposed faded: stretch
                enhanced = cv2.normalize(enhanced, None, alpha=0, beta=255, norm_type=cv2.NORM_MINMAX)
            elif mean < 90 and std < 25:
                # Underexposed faded: mild gamma
                lut = np.array([((i / 255.0) ** 0.9) * 255 for i in range(256)]).astype(np.uint8)
                enhanced = cv2.LUT(enhanced, lut)
            return _from_grayscale(enhanced, to_bgr=True)
        # Normal: respect config
        clahe = cv2.createCLAHE(clipLimit=settings.preprocess_clahe_clip_limit, tileGridSize=(settings.preprocess_clahe_tile_grid, settings.preprocess_clahe_tile_grid))
        enhanced = clahe.apply(gray)
        return _from_grayscale(enhanced, to_bgr=True)
    except Exception as e:
        logger.warning("variant_contrast CLAHE failed: %s", e)
        return _from_grayscale(gray, to_bgr=True)


def variant_faded_enhance(image: np.ndarray) -> np.ndarray:
    """Strong enhancement for faded land records: CLAHE 3.5 + unsharp + brightness normalize."""
    gray = _to_grayscale(image)
    try:
        # Strong CLAHE for faded
        clahe = cv2.createCLAHE(clipLimit=3.5, tileGridSize=(4, 4))
        enhanced = clahe.apply(gray)
        # Unsharp mask to boost faded strokes
        blurred = cv2.GaussianBlur(enhanced, (0, 0), 1.0)
        # Blend: enhanced *1.5 - blurred*0.5
        sharpened = cv2.addWeighted(enhanced, 1.5, blurred, -0.5, 0)
        # Normalize to full range
        normalized = cv2.normalize(sharpened, None, alpha=0, beta=255, norm_type=cv2.NORM_MINMAX)
        return _from_grayscale(normalized, to_bgr=True)
    except Exception as e:
        logger.warning("variant_faded_enhance failed: %s", e)
        return _from_grayscale(gray, to_bgr=True)


def variant_light_denoise(image: np.ndarray) -> np.ndarray:
    """Adaptive denoise: light for faded (preserve strokes), stronger for noisy.

    Preserves handwriting strokes, thin Kannada matras.
    """
    gray = _to_grayscale(image)
    try:
        std = float(np.std(gray))
        mean = float(np.mean(gray))
        p5, p95 = np.percentile(gray, [5, 95])
        dr = float(p95 - p5)
        is_faded = std < 30 or dr < 80
        is_noisy = std > 55 and dr > 120

        if is_faded:
            # Faded: minimal denoise, just median 3 to avoid destroying faint strokes
            denoised = cv2.medianBlur(gray, 3)
            if settings.preprocess_clahe_enabled:
                clahe = cv2.createCLAHE(clipLimit=1.8, tileGridSize=(8, 8))
                denoised = clahe.apply(denoised)
            return _from_grayscale(denoised, to_bgr=True)
        elif is_noisy:
            # Noisy: stronger denoise via Non-Local Means (if available) + median
            try:
                # Try fastNlMeansDenoising if available (heavier but better for salt-pepper)
                denoised = cv2.fastNlMeansDenoising(gray, None, h=7, templateWindowSize=7, searchWindowSize=21)
                denoised = cv2.medianBlur(denoised, 3)
            except Exception:
                denoised = cv2.medianBlur(gray, 5)
            if settings.preprocess_clahe_enabled:
                clahe = cv2.createCLAHE(clipLimit=1.5, tileGridSize=(8, 8))
                denoised = clahe.apply(denoised)
            return _from_grayscale(denoised, to_bgr=True)
        else:
            # Normal: light median 3
            denoised = cv2.medianBlur(gray, 3)
            if settings.preprocess_clahe_enabled:
                clahe = cv2.createCLAHE(clipLimit=1.5, tileGridSize=(8, 8))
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


def variant_sauvola(image: np.ndarray) -> np.ndarray:
    """Sauvola binarization — gold standard for degraded documents.

    Better than adaptive Gaussian for yellowed, stained, and unevenly-lit
    land records. Adapts threshold locally based on mean AND standard deviation.
    """
    gray = _to_grayscale(image)
    try:
        from skimage.filters import threshold_sauvola

        # Window size 25 is good for 200-300 DPI documents
        window_size = 25
        k = 0.2  # Sauvola parameter (standard for degraded docs)

        thresh = threshold_sauvola(gray, window_size=window_size, k=k)
        binary = ((gray > thresh) * 255).astype(np.uint8)

        return _from_grayscale(binary, to_bgr=True)
    except ImportError:
        logger.warning("variant_sauvola: skimage not available, falling back to adaptive")
        binary = cv2.adaptiveThreshold(
            gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 25, 8
        )
        return _from_grayscale(binary, to_bgr=True)
    except Exception as e:
        logger.warning("variant_sauvola failed: %s", e)
        return _from_grayscale(gray, to_bgr=True)


def variant_shadow_removed(image: np.ndarray) -> np.ndarray:
    """Shadow removal via morphological background estimation.

    Uses large morphological dilation to estimate background illumination,
    then divides the original by the background to normalize lighting.
    Handles finger shadows and uneven ambient light from phone captures.
    """
    gray = _to_grayscale(image)
    try:
        h, w = gray.shape[:2]

        # Large kernel for background estimation (fills in text, keeps background)
        kernel_size = max(h, w) // 15
        kernel_size = max(kernel_size, 51)
        kernel_size = min(kernel_size, 201)
        if kernel_size % 2 == 0:
            kernel_size += 1

        kernel = cv2.getStructuringElement(
            cv2.MORPH_ELLIPSE, (kernel_size, kernel_size)
        )

        # Dilation expands bright areas — fills in dark text, approximates background
        background = cv2.dilate(gray, kernel)

        # Smooth to remove texture artifacts from dilation
        smooth_size = kernel_size // 2
        if smooth_size % 2 == 0:
            smooth_size += 1
        smooth_size = max(smooth_size, 3)
        background = cv2.GaussianBlur(background, (smooth_size, smooth_size), 0)

        # Normalize: original / background * mean_background
        mean_bg = float(np.mean(background))
        bg_f = background.astype(np.float32) + 1.0
        gray_f = gray.astype(np.float32)
        normalized = gray_f * (mean_bg / bg_f)
        normalized = np.clip(normalized, 0, 255).astype(np.uint8)

        # Mild CLAHE after shadow removal
        if settings.preprocess_clahe_enabled:
            clahe = cv2.createCLAHE(clipLimit=1.5, tileGridSize=(8, 8))
            normalized = clahe.apply(normalized)

        return _from_grayscale(normalized, to_bgr=True)
    except Exception as e:
        logger.warning("variant_shadow_removed failed: %s", e)
        return _from_grayscale(gray, to_bgr=True)


def variant_histogram_stretch(image: np.ndarray) -> np.ndarray:
    """Percentile-based linear histogram stretch + mild CLAHE.

    Stretches intensity from 5th to 95th percentile to full 0-255,
    then applies mild CLAHE. Better than CLAHE alone for globally
    washed-out or low dynamic range scans.
    """
    gray = _to_grayscale(image)
    try:
        p5, p95 = np.percentile(gray, [5, 95])
        spread = float(p95 - p5)

        if spread < 10:
            # Almost flat — use full range
            p5 = float(np.min(gray))
            p95 = float(np.max(gray))
            spread = max(p95 - p5, 1)

        # Linear stretch to 0-255
        stretched = np.clip(
            (gray.astype(np.float32) - p5) / spread * 255.0, 0, 255
        ).astype(np.uint8)

        # Mild CLAHE on top
        if settings.preprocess_clahe_enabled:
            clahe = cv2.createCLAHE(clipLimit=1.5, tileGridSize=(8, 8))
            stretched = clahe.apply(stretched)

        return _from_grayscale(stretched, to_bgr=True)
    except Exception as e:
        logger.warning("variant_histogram_stretch failed: %s", e)
        return _from_grayscale(gray, to_bgr=True)


def generate_variants(image: np.ndarray, include_illumination: bool = False, profile: str = "UNKNOWN") -> Dict[str, np.ndarray]:
    """Generate all candidate variants for scoring.

    Always includes: original, grayscale, contrast, light_denoise, adaptive_threshold, sauvola
    Conditionally includes: shadow_removed, histogram_stretch, faded_enhance, illumination
    based on image quality analysis, background variation, and profile.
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

    # Sauvola binarization — superior to adaptive Gaussian for degraded documents
    try:
        variants["sauvola"] = variant_sauvola(image)
    except Exception as e:
        logger.warning("variant sauvola failed: %s", e)

    # Faded enhancement: always generate for scoring, but scorer will pick if needed
    # Detect faded via quick stats (std<30 or dr<80) — cheap check
    try:
        gray = _to_grayscale(image)
        std = float(np.std(gray))
        p5, p95 = np.percentile(gray, [5, 95])
        dr = float(p95 - p5)
        is_faded = std < 35 or dr < 90
        if is_faded:
            variants["faded_enhance"] = variant_faded_enhance(image)
    except Exception as e:
        logger.debug("faded_enhance check failed: %s", e)

    # Shadow removal — for phone captures with finger shadows and uneven ambient light
    should_shadow = include_illumination or profile in ("MIXED", "UNKNOWN")
    if should_shadow:
        try:
            variants["shadow_removed"] = variant_shadow_removed(image)
        except Exception as e:
            logger.warning("variant shadow_removed failed: %s", e)

    # Histogram stretch — for globally washed-out or low dynamic range scans
    try:
        gray_check = _to_grayscale(image)
        check_dr = float(np.percentile(gray_check, 95) - np.percentile(gray_check, 5))
        if check_dr < 120:
            variants["histogram_stretch"] = variant_histogram_stretch(image)
    except Exception as e:
        logger.debug("histogram_stretch check failed: %s", e)

    # Illumination: include if caller requested (background uneven) OR profile MIXED (mixed needs it)
    should_illum = include_illumination or profile == "MIXED"
    if should_illum:
        try:
            variants["illumination"] = variant_illumination_correction(image)
        except Exception as e:
            logger.warning("variant illumination failed: %s", e)

    logger.info("generated %d variants: %s", len(variants), list(variants.keys()))
    return variants
