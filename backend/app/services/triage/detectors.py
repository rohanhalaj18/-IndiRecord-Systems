"""Heuristic detectors for triage - replaceable interfaces.

Each detector is a class with a single method, designed to be swapped with ML models later.
Implementations use OpenCV + heuristics for prototype on developer laptop (no GPU needed).
"""

import hashlib
import logging
import re
from typing import Tuple

import cv2
import numpy as np

logger = logging.getLogger("land_record.triage.detectors")

# Language -> script mapping for Indian languages
LANGUAGE_SCRIPT_MAP = {
    "en": "Latin",
    "hi": "Devanagari",
    "mr": "Devanagari",
    "kn": "Kannada",
    "ta": "Tamil",
    "te": "Telugu",
    "gu": "Gujarati",
    "bn": "Bengali",
    "ml": "Malayalam",
    "pa": "Gurmukhi",
}

# Human-readable script display
SCRIPT_DISPLAY = {
    "Latin": "Latin",
    "Devanagari": "Devanagari",
    "Kannada": "Kannada",
    "Tamil": "Tamil",
    "Telugu": "Telugu",
    "Gujarati": "Gujarati",
    "Bengali": "Bengali",
    "Malayalam": "Malayalam",
    "Gurmukhi": "Gurmukhi",
}


class LanguageDetector:
    """Detect language/script from image and filename hint.

    Prototype heuristic: filename hint > hash-based deterministic fallback.
    Later replaceable with fastText / Indic script classifier.
    """

    def detect(self, image: np.ndarray, document_id: str, filename: str, file_type: str) -> Tuple[str, str, float]:
        fname = filename.lower()
        # Check for explicit language hint in filename like _kn, -hi, etc.
        # Supported codes from LANGUAGE_SCRIPT_MAP
        for code in LANGUAGE_SCRIPT_MAP:
            # look for patterns like _kn, -kn, .kn., kn_ etc.
            if re.search(rf"[_\-.\s]{code}(?:[_\-.\s\.]|$)", fname):
                script = LANGUAGE_SCRIPT_MAP[code]
                return code, script, 0.85
            # also check if filename contains script name
            if LANGUAGE_SCRIPT_MAP[code].lower() in fname:
                return code, LANGUAGE_SCRIPT_MAP[code], 0.80

        # No hint - conservative fallback: default to en with low confidence
        # Previous hash fallback caused random kn/hi for printed English (confusing).
        # Now: always en unless post-OCR text detection corrects later.
        # This reduces false Kannada for printed English uploads.
        # Keep deterministic but heavily biased to en (90% en, 10% split among others only if strong hint)
        # For prototype, return en; OCR-stage langdetect will override if needed.
        code = "en"
        script = LANGUAGE_SCRIPT_MAP[code]
        confidence = 0.52  # low to signal fallback → allow override via ?language= or post-OCR
        return code, script, confidence


class HandwritingDetector:
    """Estimate handwriting probability via contour irregularity heuristic."""

    def detect(self, image: np.ndarray) -> Tuple[float, str]:
        try:
            gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY) if len(image.shape) == 3 else image
            # Resize for speed
            if max(gray.shape) > 1000:
                scale = 1000 / max(gray.shape)
                gray = cv2.resize(gray, (int(gray.shape[1] * scale), int(gray.shape[0] * scale)))

            # Binarize via Otsu
            _, binary = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)

            # Find contours (external)
            contours, _ = cv2.findContours(binary, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            # Filter small contours
            large = [c for c in contours if cv2.contourArea(c) > 50]
            n = len(large)
            if n < 5:
                return 0.08, "printed (few contours)"

            # Features
            areas = [cv2.contourArea(c) for c in large]
            perims = [cv2.arcLength(c, True) for c in large]
            # Aspect ratio variance
            rects = [cv2.boundingRect(c) for c in large]
            aspects = [w / h if h > 0 else 1 for (_, _, w, h) in rects]
            # Solidity (area / convex hull area)
            solidities = []
            for c in large:
                hull = cv2.convexHull(c)
                hull_area = cv2.contourArea(hull)
                if hull_area > 0:
                    solidities.append(cv2.contourArea(c) / hull_area)

            var_aspect = float(np.var(aspects)) if aspects else 0
            mean_solidity = float(np.mean(solidities)) if solidities else 1.0
            # Handwritten has higher aspect variance, lower solidity
            # Printed has more uniform aspects, higher solidity (rectangular blocks)
            # Heuristic:
            # For printed text, aspects ~ 0.5-2 with low variance, solidity ~0.8-0.95
            # For handwritten, aspects vary wildly, solidity lower 0.4-0.8
            # Compute score 0-1
            score = 0.0
            # Aspect variance contribution (0-0.5)
            score += min(0.5, var_aspect * 1.2)
            # Solidity contribution: lower solidity -> higher handwriting
            # solidity 0.9 -> 0, 0.5 -> 0.4
            score += (0.9 - mean_solidity) * 0.8
            # Contour count contribution (handwritten often has many small strokes)
            score += min(0.2, n / 800)

            # Add randomness via image std? Not needed
            prob = float(np.clip(score + 0.15, 0.05, 0.95))
            # Calibrated thresholds (Stage 5 fix: less sensitive for clean printed)
            # Printed: high solidity (>0.80), low var (<0.9) → cap prob low
            # Handwritten: high var (>1.8) or very low solidity (<0.50) → push high
            if mean_solidity > 0.80 and var_aspect < 0.9:
                prob = min(prob, 0.40)  # likely printed — was 0.35, now 0.40 to reduce false handwritten
                reason = f"printed (solidity {mean_solidity:.2f}, var {var_aspect:.2f})"
            elif var_aspect > 1.8 or mean_solidity < 0.50:
                prob = max(prob, 0.70)  # was 1.2/0.60 → now 1.8/0.50 for higher bar
                reason = f"handwritten (var {var_aspect:.2f}, solidity {mean_solidity:.2f})"
            else:
                # Mixed: moderate variance, clamp to 0.35-0.60 to avoid borderline 0.6 mis-route
                prob = float(np.clip(prob, 0.30, 0.60))
                reason = f"mixed (var {var_aspect:.2f}, solidity {mean_solidity:.2f})"

            return round(prob, 2), reason

        except Exception as e:
            logger.warning("handwriting detect failed: %s", e)
            return 0.5, f"error {e}"


class QualityAnalyzer:
    """Compute image quality score 0-1 via blur, contrast, brightness."""

    def analyze(self, image: np.ndarray) -> Tuple[float, str]:
        try:
            gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY) if len(image.shape) == 3 else image
            # Blur: Laplacian variance
            lap_var = cv2.Laplacian(gray, cv2.CV_64F).var()
            blur_score = min(1.0, lap_var / 500.0)  # 500 is sharp threshold
            # Contrast: std dev normalized (0-64 typical)
            contrast = float(gray.std())
            contrast_score = min(1.0, contrast / 64.0)
            # Brightness: mean distance from 0.5
            mean = float(gray.mean()) / 255.0
            brightness_score = 1.0 - abs(mean - 0.5) * 1.8
            brightness_score = max(0, min(1.0, brightness_score))
            # Noise: estimate via difference after median blur? Simplified
            # Quality weighted sum
            quality = 0.45 * blur_score + 0.30 * contrast_score + 0.20 * brightness_score + 0.05
            quality = float(np.clip(quality, 0.05, 0.98))
            reason = f"blur {lap_var:.0f}→{blur_score:.2f}, contrast {contrast:.0f}→{contrast_score:.2f}, bright {mean:.2f}→{brightness_score:.2f}"
            return round(quality, 2), reason
        except Exception as e:
            logger.warning("quality analyze failed: %s", e)
            return 0.6, f"error {e}"


class DocumentTypeClassifier:
    """Classify document type via line detection heuristic."""

    def classify(self, image: np.ndarray, file_type: str) -> Tuple[str, float, str]:
        try:
            gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY) if len(image.shape) == 3 else image
            # Downscale for speed
            if max(gray.shape) > 1000:
                scale = 1000 / max(gray.shape)
                gray = cv2.resize(gray, (int(gray.shape[1] * scale), int(gray.shape[0] * scale)))
            # Binary for line detection
            _, binary = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
            # Horizontal lines: kernel wide x short
            horiz_kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (40, 1))
            horiz = cv2.morphologyEx(binary, cv2.MORPH_OPEN, horiz_kernel)
            # Vertical lines
            vert_kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (1, 40))
            vert = cv2.morphologyEx(binary, cv2.MORPH_OPEN, vert_kernel)

            # Count line pixels ratio
            h_sum = np.sum(horiz > 0) / horiz.size
            v_sum = np.sum(vert > 0) / vert.size

            # Land records typically have table grid → both h and v lines present
            if h_sum > 0.002 and v_sum > 0.001:
                conf = min(0.96, 0.65 + h_sum * 50 + v_sum * 50)
                return "land_record", round(conf, 2), f"table grid h:{h_sum:.3f} v:{v_sum:.3f}"
            elif h_sum > 0.003:
                return "land_record", 0.72, f"horizontal lines h:{h_sum:.3f}"
            elif file_type == ".pdf":
                # PDFs from land records likely
                return "land_record", 0.68, "pdf default"
            else:
                # Generic image
                return "land_record", 0.60, "default land_record"
        except Exception as e:
            logger.warning("doc type classify failed: %s", e)
            return "land_record", 0.55, f"error {e}"


class OrientationDetector:
    """Detect orientation angle 0/90/180/270 via EXIF + edge variance."""

    def detect(self, image: np.ndarray) -> Tuple[int, float, str]:
        # Reuse correct_orientation logic but return angle
        try:
            # Try EXIF first via PIL if available
            import io
            from PIL import Image, ExifTags

            rgb = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
            pil = Image.fromarray(rgb)
            exif = pil._getexif()
            if exif:
                for tag, val in exif.items():
                    if ExifTags.TAGS.get(tag) == "Orientation":
                        if val == 3:
                            return 180, 0.95, "EXIF 180"
                        elif val == 6:
                            return 90, 0.95, "EXIF 90"
                        elif val == 8:
                            return 270, 0.95, "EXIF 270"
                        elif val == 1:
                            return 0, 0.95, "EXIF 0"
        except Exception:
            pass

        # Aspect heuristic: if very wide, suggest 90
        h, w = image.shape[:2]
        if w > h * 1.8:
            return 90, 0.55, f"aspect {w}x{h} wide → 90"

        # Use deskew angle to infer small orientation; for now return 0 with confidence based on deskew
        try:
            gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY) if len(image.shape) == 3 else image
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
                # If angle near 0, orientation 0
                if abs(angle) < 3:
                    return 0, 0.85, f"deskew {angle:.1f}° → 0"
                elif abs(angle) > 45:
                    # Large angle suggests 90? But deskew already handles <45
                    return 0, 0.6, f"large deskew {angle:.1f} → 0"
                else:
                    # Small skew, still 0 base orientation
                    return 0, 0.70, f"small skew {angle:.1f} → 0"
        except Exception as e:
            logger.debug("orientation deskew check failed: %s", e)

        return 0, 0.65, "default 0"
