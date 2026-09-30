"""Preprocessing Scorer — OCR-suitability scoring.

Scores each variant 0-1 based on evidence, not visual cleanliness.
Optimizes for OCR, not aesthetics. Selects best candidate.

Factors:
- text visibility (contrast, dynamic range)
- sharpness
- preserved strokes (connected components, excessive black/white)
- excessive black/white regions
- readability
- OCR confidence sample (lightweight)
"""

import logging
from typing import Dict, List, Tuple

import cv2
import numpy as np

logger = logging.getLogger("land_record.preprocessing.scorer")


def _score_contrast(gray: np.ndarray) -> float:
    std = float(np.std(gray))
    # 20 low, 60 good, 80 high
    # Score 0-1: <20 → 0.3, 40-60 → 0.8-1.0
    if std < 15:
        return 0.3 + std / 50
    if std < 50:
        return 0.5 + (std - 15) / 70
    return min(1.0, 0.85 + (std - 50) / 200)


def _score_sharpness(gray: np.ndarray) -> float:
    var = float(cv2.Laplacian(gray, cv2.CV_64F).var())
    # <30 very blurry, 100 ok, 500 sharp
    if var < 20:
        return 0.2
    if var < 100:
        return 0.2 + (var - 20) / 160
    if var < 500:
        return 0.7 + (var - 100) / 800
    return min(1.0, 0.95 + (var - 500) / 5000)


def _score_black_white_balance(gray: np.ndarray, is_binary: bool = False) -> float:
    """Penalize excessive black/white (destroyed information)."""
    # Guard degenerate inputs (0-d / empty) — calcHist shape varies and
    # hist[0][0] raises "invalid index to scalar variable" on 1D hists.
    if gray is None or not isinstance(gray, np.ndarray) or gray.size == 0 or gray.ndim < 2:
        return 0.5
    gray = np.ascontiguousarray(gray)
    hist = cv2.calcHist([gray], [0], None, [256], [0, 256]).ravel()
    total = gray.size
    # For binary, check extremes
    if is_binary:
        black = float(hist[0]) / total  # 0
        white = float(hist[255]) / total
        # Ideal: 5-30% black, rest white, not 90% white or 50% black
        if black < 0.02 or black > 0.4:
            return 0.4
        if white < 0.5 or white > 0.95:
            return 0.5
        return 0.9
    else:
        # Grayscale: check histogram spread
        # Count extremes
        dark = float(np.sum(hist[0:30])) / total  # very dark
        bright = float(np.sum(hist[220:256])) / total
        # Too much dark or bright is bad (e.g., over-thresholded)
        # But some dark is expected for text
        score = 1.0
        if dark > 0.3:
            score -= 0.3
        if bright > 0.9:
            score -= 0.2
        # Dynamic range check
        p5, p95 = np.percentile(gray, [5, 95])
        dr = float(p95 - p5)
        if dr < 50:
            score -= 0.3
        elif dr < 100:
            score -= 0.1
        return max(0.2, min(1.0, score))


def _score_connected_components(gray: np.ndarray, is_binary: bool = False) -> float:
    """Score based on connected component characteristics (preserved strokes)."""
    try:
        # Binarize via Otsu for analysis (even if variant is grayscale, we analyze)
        if not is_binary:
            _, binary = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
        else:
            _, binary = cv2.threshold(gray, 127, 255, cv2.THRESH_BINARY_INV)

        num_labels, labels, stats, centroids = cv2.connectedComponentsWithStats(binary, connectivity=8)
        # stats: [label, left, top, width, height, area]
        if num_labels < 10:
            # Too few components → maybe blank or over-cleaned
            return 0.4
        areas = stats[1:, cv2.CC_STAT_AREA]  # skip background
        widths = stats[1:, cv2.CC_STAT_WIDTH]
        heights = stats[1:, cv2.CC_STAT_HEIGHT]

        # Filter reasonable text components: area 20-5000, aspect 0.1-10
        text_like = 0
        for i in range(len(areas)):
            a = areas[i]
            w, h = widths[i], heights[i]
            if 20 < a < 5000 and 0.1 < w / max(h, 1) < 10 and h > 5:
                text_like += 1

        ratio = text_like / max(num_labels - 1, 1)
        # Good: ratio 0.6-0.9
        if ratio < 0.3:
            return 0.5
        if ratio < 0.5:
            return 0.7
        if ratio > 0.95 and num_labels > 200:
            # Too many tiny components → noise
            return 0.6
        return 0.85 + min(0.1, (ratio - 0.5) / 2)
    except Exception as e:
        logger.debug("CC scoring failed: %s", e)
        return 0.6


def _score_excessive_regions(gray: np.ndarray) -> float:
    """Penalize images that are almost all white or all black (destroyed)."""
    mean = float(np.mean(gray))
    std = float(np.std(gray))
    # Mean near 255 → washed out, near 0 → too dark
    if mean > 240:
        return 0.3
    if mean < 20:
        return 0.3
    if std < 10:
        return 0.4  # flat
    return 0.9


def _estimate_ocr_confidence(gray: np.ndarray) -> Tuple[float, str]:
    """Lightweight OCR sample: try Tesseract if available, else heuristic.

    Returns (score 0-1, reason).
    """
    # Try Tesseract for real confidence if available
    try:
        import pytesseract
        # Quick check version
        pytesseract.get_tesseract_version()
        # Use get data
        data = pytesseract.image_to_data(gray, output_type=pytesseract.Output.DICT)
        confs = []
        texts = []
        for i in range(len(data["text"])):
            t = data["text"][i].strip()
            if not t:
                continue
            try:
                c = float(data["conf"][i])
                if c >= 0:
                    confs.append(c)
                    texts.append(t)
            except:
                pass
        if confs:
            mean_conf = float(np.mean(confs)) / 100.0
            # Also consider amount of text
            # More text with high conf is better
            score = float(np.clip(mean_conf * (0.7 + min(len(texts), 20) / 40), 0, 1))
            return round(score, 3), f"tesseract {len(texts)} words conf {mean_conf:.2f}"
    except Exception as e:
        logger.debug("tesseract ocr sample failed: %s", e)

    # Fallback heuristic: estimate based on contrast + text-like CCs
    # Already scored elsewhere, so return neutral
    return 0.5, "heuristic (no tesseract)"


def score_variant(image: np.ndarray, variant_name: str) -> Dict:
    """Score a single variant image 0-1.

    Returns dict with score, breakdown, is_binary flag.
    """
    # Reject degenerate inputs early (0-d / empty) instead of crashing deep
    # in histogram / Laplacian calls with cryptic scalar-index errors.
    if image is None or not isinstance(image, np.ndarray) or image.size == 0 or image.ndim < 2:
        raise ValueError(f"invalid image shape {getattr(image, 'shape', None)}")
    is_binary = False
    # Detect if binary: unique values <=2 and extremes
    try:
        uniq = np.unique(image)
        if len(uniq) <= 2 and set(uniq.tolist()).issubset({0, 255, 0.0, 255.0}):
            is_binary = True
        # Also check if grayscale but binary-like (mostly 0/255)
        if len(image.shape) == 2:
            hist = cv2.calcHist([image], [0], None, [256], [0, 256]).ravel()
            total = image.size
            extreme = (hist[0] + hist[255]) / total
            if extreme > 0.85 and len(uniq) < 30:
                is_binary = True
    except Exception:
        pass

    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY) if len(image.shape) == 3 else image

    contrast_s = _score_contrast(gray)
    sharpness_s = _score_sharpness(gray)
    bw_s = _score_black_white_balance(gray, is_binary)
    cc_s = _score_connected_components(gray, is_binary)
    region_s = _score_excessive_regions(gray)
    ocr_s, ocr_reason = _estimate_ocr_confidence(gray)

    # Weighted scoring - OCR suitability focused
    # Avoid giving too much weight to visual cleanliness alone
    # For handwriting, we penalize binary more (preserve strokes)
    # We don't know if handwritten here, so we apply general

    # If variant is adaptive_threshold and is_binary, slightly penalize vs grayscale
    # Unless contrast is very high, grayscale may be better for OCR
    weights = {
        "contrast": 0.25,
        "sharpness": 0.25,
        "bw_balance": 0.15,
        "cc": 0.15,
        "region": 0.10,
        "ocr": 0.10,
    }

    # Adjust for binary: reduce weight of thresholded images for OCR suitability
    # Research shows grayscale often better for modern OCR (Tesseract 5, Paddle)
    if is_binary and variant_name == "adaptive_threshold":
        # Penalize unless OCR sample was very good
        if ocr_s < 0.6:
            # Reduce overall score by 10%
            penalty = 0.9
        else:
            penalty = 1.0
    else:
        penalty = 1.0

    score = (
        contrast_s * weights["contrast"]
        + sharpness_s * weights["sharpness"]
        + bw_s * weights["bw_balance"]
        + cc_s * weights["cc"]
        + region_s * weights["region"]
        + ocr_s * weights["ocr"]
    ) * penalty

    # Clamp and round
    score = float(np.clip(score, 0.05, 0.98))
    breakdown = {
        "contrast": round(contrast_s, 3),
        "sharpness": round(sharpness_s, 3),
        "bw_balance": round(bw_s, 3),
        "cc": round(cc_s, 3),
        "region": round(region_s, 3),
        "ocr": round(ocr_s, 3),
        "is_binary": is_binary,
        "ocr_reason": ocr_reason,
    }

    logger.debug("variant %s score %.3f breakdown %s", variant_name, score, breakdown)
    return {"score": round(score, 3), "breakdown": breakdown, "is_binary": is_binary}


def select_best_variant(variants: Dict[str, np.ndarray]) -> str:
    """Score all variants and return best name."""
    best_name = "original"
    best_score = -1
    scores = {}
    for name, img in variants.items():
        try:
            result = score_variant(img, name)
            scores[name] = result["score"]
            if result["score"] > best_score:
                best_score = result["score"]
                best_name = name
        except Exception as e:
            logger.warning("scoring failed for %s: %s", name, e)
            scores[name] = 0.0

    logger.info("variant scores: %s -> best %s (%.3f)", scores, best_name, best_score)
    return best_name
