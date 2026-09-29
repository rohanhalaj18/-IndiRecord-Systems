"""Image Quality Analyzer — first step before any preprocessing.

Calculates metrics to decide which operations are appropriate.
Never modifies image, only analyzes.
"""

import logging
from typing import Dict

import cv2
import numpy as np

logger = logging.getLogger("land_record.preprocessing.analyzer")


def analyze_image_quality(image: np.ndarray, dpi: int = 200) -> Dict:
    """Analyze BGR image and return quality metrics.

    Returns dict with:
      width, height, brightness, contrast, sharpness, noise, skew_angle,
      dynamic_range, background_variation, resolution, grayscale_mean, grayscale_std
    """
    h, w = image.shape[:2]
    # Grayscale stats
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY) if len(image.shape) == 3 else image

    # Brightness = mean
    brightness = float(np.mean(gray))
    # Contrast = std dev
    contrast = float(np.std(gray))
    # Sharpness = Laplacian variance
    sharpness = float(cv2.Laplacian(gray, cv2.CV_64F).var())
    # Dynamic range = max - min
    dynamic_range = int(int(np.max(gray)) - int(np.min(gray)))
    # Grayscale stats
    gray_mean = float(np.mean(gray))
    gray_std = float(np.std(gray))

    # Noise estimate: via difference between original and median blurred
    # Low for clean, high for noisy
    try:
        median = cv2.medianBlur(gray, 3)
        noise = float(np.mean(np.abs(gray.astype(np.float32) - median.astype(np.float32))) / 255.0)
        noise = float(np.clip(noise, 0, 1))
    except Exception:
        noise = 0.0

    # Skew angle via minAreaRect (same as deskew but only analysis)
    skew_angle = 0.0
    try:
        # Use same method as deskew but without rotating
        blurred = cv2.GaussianBlur(gray, (9, 9), 0)
        _, thresh = cv2.threshold(blurred, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
        kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (30, 5))
        dilated = cv2.dilate(thresh, kernel, iterations=1)
        coords = np.column_stack(np.where(dilated > 0))
        if len(coords) > 100:
            rect = cv2.minAreaRect(coords)
            angle = rect[-1]
            if angle < -45:
                angle = 90 + angle
            # Only consider small angles as skew, large suggests orientation not skew
            if abs(angle) < 45:
                skew_angle = float(angle)
            else:
                skew_angle = 0.0
        else:
            skew_angle = 0.0
    except Exception as e:
        logger.debug("skew analysis failed: %s", e)
        skew_angle = 0.0

    # Background variation: divide image into 3x3 grid, compute mean per cell, std across cells
    try:
        gh, gw = gray.shape
        # 3x3 grid
        cell_h, cell_w = gh // 3, gw // 3
        means = []
        for i in range(3):
            for j in range(3):
                y1, y2 = i * cell_h, (i + 1) * cell_h if i < 2 else gh
                x1, x2 = j * cell_w, (j + 1) * cell_w if j < 2 else gw
                cell = gray[y1:y2, x1:x2]
                means.append(float(np.mean(cell)))
        background_variation = float(np.std(means))
    except Exception:
        background_variation = 0.0

    # Resolution estimate: based on DPI and dimensions, but we just return w*h and dpi
    resolution = dpi

    result = {
        "width": int(w),
        "height": int(h),
        "brightness": round(brightness, 1),
        "contrast": round(contrast, 1),
        "sharpness": round(sharpness, 1),
        "noise": round(noise, 3),
        "skew_angle": round(skew_angle, 2),
        "dynamic_range": int(dynamic_range),
        "background_variation": round(background_variation, 1),
        "resolution": int(resolution),
        "grayscale_mean": round(gray_mean, 1),
        "grayscale_std": round(gray_std, 1),
    }

    logger.debug("quality analysis: %s", result)
    return result


def should_deskew(quality: Dict, threshold: float = 0.5) -> bool:
    """Conservative: only deskew if skew exceeds threshold."""
    return abs(quality.get("skew_angle", 0)) >= threshold


def should_denoise(quality: Dict, noise_threshold: float = 0.08) -> bool:
    """Only denoise if noise is actually detected."""
    return quality.get("noise", 0) > noise_threshold


def should_enhance_contrast(quality: Dict, contrast_threshold: float = 40, brightness_low: float = 80, brightness_high: float = 200) -> bool:
    """Enhance contrast if low contrast or extreme brightness."""
    contrast = quality.get("contrast", 0)
    brightness = quality.get("brightness", 127)
    # Low contrast -> enhance
    if contrast < contrast_threshold:
        return True
    # Very dark or very bright -> enhance
    if brightness < brightness_low or brightness > brightness_high:
        return True
    # Low dynamic range -> enhance
    if quality.get("dynamic_range", 255) < 100:
        return True
    return False


def should_binarize(quality: Dict, is_handwritten: bool = False) -> bool:
    """Binarize only when appropriate. Never for handwriting by default."""
    if is_handwritten:
        # For handwriting, preserve grayscale unless contrast very low and not faded
        return False
    # For printed: binarize only if contrast is sufficient and quality is good
    # Avoid binarizing faded, low contrast, or noisy images (will destroy)
    contrast = quality.get("contrast", 0)
    noise = quality.get("noise", 0)
    brightness = quality.get("brightness", 127)
    # Prefer grayscale for faded (low contrast) and low brightness variation
    if contrast < 30:
        return False
    if noise > 0.15:
        return False
    if quality.get("sharpness", 0) < 30:
        return False
    # Only binarize if image is relatively clean and high contrast
    return contrast > 45 and quality.get("dynamic_range", 0) > 120


def detect_background_uneven(quality: Dict, var_threshold: float = 12) -> bool:
    """Detect uneven lighting via background variation."""
    return quality.get("background_variation", 0) > var_threshold
