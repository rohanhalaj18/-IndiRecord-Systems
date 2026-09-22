"""OpenCV transforms for preprocessing pipeline.

Each function preserves input and returns new image, logs status, handles errors.
All operate on numpy arrays (BGR or grayscale) and are configurable via settings.
"""

import logging
from typing import Tuple

import cv2
import numpy as np
from PIL import Image, ExifTags
import io

logger = logging.getLogger("land_record.preprocessing.transforms")


def _ensure_gray(img: np.ndarray) -> np.ndarray:
    if len(img.shape) == 3:
        return cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    return img


def _ensure_bgr(img: np.ndarray) -> np.ndarray:
    if len(img.shape) == 2:
        return cv2.cvtColor(img, cv2.COLOR_GRAY2BGR)
    return img


def correct_orientation(img: np.ndarray, enabled: bool = True) -> Tuple[np.ndarray, str]:
    """Detect orientation via EXIF or aspect heuristic, correct if needed.

    Returns (image, log_message).
    """
    if not enabled:
        return img, "orientation: skipped (disabled)"

    try:
        # Try EXIF via Pillow for JPEGs (common for phone scans)
        # Convert BGR to RGB for PIL
        rgb = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
        pil = Image.fromarray(rgb)
        exif = pil._getexif()
        if exif:
            for tag, value in exif.items():
                decoded = ExifTags.TAGS.get(tag, tag)
                if decoded == "Orientation":
                    # 1=normal, 3=180, 6=90 CW, 8=270 CW
                    if value == 3:
                        img = cv2.rotate(img, cv2.ROTATE_180)
                        return img, "orientation: EXIF 180° corrected"
                    elif value == 6:
                        img = cv2.rotate(img, cv2.ROTATE_90_CLOCKWISE)
                        return img, "orientation: EXIF 90° CW corrected"
                    elif value == 8:
                        img = cv2.rotate(img, cv2.ROTATE_90_COUNTERCLOCKWISE)
                        return img, "orientation: EXIF 270° CW corrected"
                    break
    except Exception as e:
        logger.debug("EXIF orientation check failed: %s", e)

    # Simple aspect heuristic for scanned PDFs that are landscape but should be portrait
    # Land records are typically portrait; if width >> height, rotate 90
    h, w = img.shape[:2]
    if w > h * 1.4:
        # Likely landscape scan that should be portrait — rotate 90 CW
        # But be conservative: only if confidence high and not already correct
        # For prototype, log but don't auto-rotate unless very wide
        if w > h * 1.8:
            img = cv2.rotate(img, cv2.ROTATE_90_CLOCKWISE)
            return img, f"orientation: landscape {w}x{h} → rotated 90° CW"

    return img, "orientation: 0° (no correction)"


def deskew(img: np.ndarray, enabled: bool = True) -> Tuple[np.ndarray, str]:
    """Deskew via minAreaRect angle detection.

    Works best on binarized text. Returns (deskewed, log).
    """
    if not enabled:
        return img, "deskew: skipped (disabled)"

    try:
        gray = _ensure_gray(img)
        # Blur and threshold to find text region
        blurred = cv2.GaussianBlur(gray, (9, 9), 0)
        _, thresh = cv2.threshold(blurred, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)

        # Dilate to connect text lines
        kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (30, 5))
        dilated = cv2.dilate(thresh, kernel, iterations=1)

        # Find coordinates of non-zero
        coords = np.column_stack(np.where(dilated > 0))
        if len(coords) < 100:
            return img, "deskew: too few foreground pixels, skipped"

        rect = cv2.minAreaRect(coords)
        angle = rect[-1]
        # minAreaRect returns angle in [-90,0)
        # Adjust to [-45,45]
        if angle < -45:
            angle = 90 + angle

        # Only correct small skews (avoid 90° mis-detect)
        if abs(angle) < 0.5 or abs(angle) > 45:
            return img, f"deskew: angle {angle:.2f}° too small/large, skipped"

        (h, w) = img.shape[:2]
        center = (w // 2, h // 2)
        M = cv2.getRotationMatrix2D(center, angle, 1.0)
        # Use border replicate to avoid black corners
        deskewed = cv2.warpAffine(
            img, M, (w, h), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE
        )
        return deskewed, f"deskew: corrected {angle:.2f}°"

    except Exception as e:
        logger.warning("deskew failed: %s", e, exc_info=True)
        return img, f"deskew: error {e}, skipped"


def denoise(img: np.ndarray, enabled: bool = True, h: int = 10) -> Tuple[np.ndarray, str]:
    """Denoise via fastNlMeansDenoising."""
    if not enabled:
        return img, "denoise: skipped (disabled)"
    try:
        # Work on grayscale then convert back if needed
        is_color = len(img.shape) == 3
        gray = _ensure_gray(img)
        # fastNlMeansDenoising expects uint8 gray
        denoised_gray = cv2.fastNlMeansDenoising(gray, None, h, 7, 21)
        if is_color:
            # Merge back to BGR for next steps (or keep color denoise)
            # Use colored denoise if original was color and we want to preserve
            # But grayscale path is fine for land records; convert back
            denoised = cv2.cvtColor(denoised_gray, cv2.COLOR_GRAY2BGR)
        else:
            denoised = denoised_gray
        return denoised, f"denoise: h={h} applied"
    except Exception as e:
        logger.warning("denoise failed: %s", e)
        return img, f"denoise: error {e}, skipped"


def enhance_contrast(
    img: np.ndarray, enabled: bool = True, clip_limit: float = 2.0, tile_grid: int = 8
) -> Tuple[np.ndarray, str]:
    """CLAHE contrast enhancement on grayscale."""
    if not enabled:
        return img, "clahe: skipped (disabled)"
    try:
        gray = _ensure_gray(img)
        clahe = cv2.createCLAHE(clipLimit=clip_limit, tileGridSize=(tile_grid, tile_grid))
        enhanced = clahe.apply(gray)
        # Return as BGR for consistency if input was BGR, else gray
        if len(img.shape) == 3:
            enhanced = cv2.cvtColor(enhanced, cv2.COLOR_GRAY2BGR)
        return enhanced, f"clahe: clip={clip_limit} tile={tile_grid} applied"
    except Exception as e:
        logger.warning("clahe failed: %s", e)
        return img, f"clahe: error {e}, skipped"


def binarize(
    img: np.ndarray,
    enabled: bool = True,
    method: str = "adaptive",
    block_size: int = 11,
    c: int = 2,
) -> Tuple[np.ndarray, str]:
    """Binarization: adaptive Gaussian or Otsu."""
    if not enabled:
        return img, "binarize: skipped (disabled)"
    try:
        gray = _ensure_gray(img)
        # Ensure block_size is odd and >=3
        if block_size % 2 == 0:
            block_size += 1
        if block_size < 3:
            block_size = 3

        if method == "otsu":
            _, binary = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
            return binary, "binarize: Otsu"
        else:
            # Adaptive Gaussian
            binary = cv2.adaptiveThreshold(
                gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, block_size, c
            )
            return binary, f"binarize: adaptive block={block_size} C={c}"
    except Exception as e:
        logger.warning("binarize failed: %s", e)
        return img, f"binarize: error {e}, skipped"


def resize_if_large(img: np.ndarray, max_dim: int = 3000) -> np.ndarray:
    """Downscale if any dimension exceeds max_dim to keep processing fast."""
    h, w = img.shape[:2]
    if max(h, w) <= max_dim:
        return img
    scale = max_dim / max(h, w)
    new_w, new_h = int(w * scale), int(h * scale)
    return cv2.resize(img, (new_w, new_h), interpolation=cv2.INTER_AREA)
