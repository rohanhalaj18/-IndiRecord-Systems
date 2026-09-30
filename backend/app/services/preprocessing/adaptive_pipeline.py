"""Adaptive Preprocessing Pipeline — Stage 2 Rework

Flow: ORIGINAL → QUALITY ANALYSIS → ADAPTIVE PREPROCESSING → VARIANTS → SCORING → BEST → OCR

Never destroys information by default. Generates multiple conservative candidates and picks best via OCR-suitability.
"""

import logging
import time
from typing import Dict, List, Tuple

import cv2
import numpy as np

from app.core.config import settings
from app.services.preprocessing.analyzer import (
    analyze_image_quality,
    should_binarize,
    should_denoise,
    should_deskew,
    should_enhance_contrast,
    detect_background_uneven,
)
from app.services.preprocessing.scorer import score_variant, select_best_variant
from app.services.preprocessing.variants import generate_variants
from app.services.preprocessing.transforms import correct_orientation, deskew, remove_borders, remove_speckle, docunet_unwarp, remove_stamps
from app.utils.storage import get_storage

logger = logging.getLogger("land_record.preprocessing.adaptive")

# Preprocessing profiles
PROFILE_HANDWRITTEN = "HANDWRITTEN"
PROFILE_PRINTED = "PRINTED"
PROFILE_MIXED = "MIXED"
PROFILE_MAP = "MAP"
PROFILE_UNKNOWN = "UNKNOWN"


def _apply_conservative_deskew(image: np.ndarray, quality: Dict) -> Tuple[np.ndarray, str]:
    """Conservative deskew: only if skew exceeds threshold, preserve dimensions."""
    threshold = 0.5  # degrees, configurable
    # Allow override via settings if exists
    try:
        threshold = float(getattr(settings, "preprocess_deskew_threshold", 0.5))
    except Exception:
        pass

    skew = quality.get("skew_angle", 0)
    if abs(skew) < threshold:
        return image, f"deskew: skipped | skew {skew:.2f}° < {threshold}° threshold"

    # Only deskew once, preserve dimensions via BORDER_REPLICATE
    try:
        # Use same logic as transforms.deskew but with conservative check already done
        # We re-run deskew transform which will compute angle again, but we already know skew
        # Instead, directly rotate by -skew
        h, w = image.shape[:2]
        center = (w // 2, h // 2)
        M = cv2.getRotationMatrix2D(center, skew, 1.0)
        # Preserve dimensions, use replicate border
        deskewed = cv2.warpAffine(image, M, (w, h), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
        return deskewed, f"deskew: corrected {skew:.2f}° (threshold {threshold}°)"
    except Exception as e:
        logger.warning("conservative deskew failed: %s", e)
        return image, f"deskew: error {e}"


def _apply_orientation_if_needed(image: np.ndarray) -> Tuple[np.ndarray, str]:
    """Orientation correction only if EXIF/likely."""
    if not settings.preprocess_orientation_enabled:
        return image, "orientation: skipped (disabled)"
    try:
        corrected, msg = correct_orientation(image, enabled=True)
        return corrected, msg
    except Exception as e:
        return image, f"orientation: error {e}"


def adaptive_preprocess_single_image(
    image: np.ndarray, page_idx: int = 1, profile: str = PROFILE_UNKNOWN
) -> Dict:
    """Adaptive preprocessing for single page.

    Returns dict with:
      original, quality, base_image (after conservative deskew/orientation),
      variants: {name: image}, scores: {name: score}, best_variant, best_image, logs
    """
    logs: List[str] = []
    start = time.time()

    # 1. Preserve original untouched
    original = image.copy()
    logs.append(f"original: {image.shape[1]}x{image.shape[0]} preserved")

    # 2. Analyze quality first
    try:
        quality = analyze_image_quality(original, dpi=settings.preprocess_dpi)
        logs.append(
            f"analysis: brightness {quality['brightness']} contrast {quality['contrast']} "
            f"sharpness {quality['sharpness']} noise {quality['noise']} skew {quality['skew_angle']}° "
            f"bg_var {quality['background_variation']} dr {quality['dynamic_range']}"
        )
    except Exception as e:
        logger.warning("quality analysis failed page %d: %s", page_idx, e)
        quality = {"skew_angle": 0, "noise": 0, "contrast": 50, "brightness": 127, "sharpness": 100, "background_variation": 5, "dynamic_range": 150}
        logs.append(f"analysis: failed {e}, using defaults")

    # 3. Adaptive base corrections (conservative deskew + orientation) - applied once to base
    base = original.copy()
    # Orientation
    try:
        base, msg = _apply_orientation_if_needed(base)
        logs.append(msg)
    except Exception as e:
        logs.append(f"orientation: error {e}")

    # DocUNet Unwarp
    try:
        base, msg = docunet_unwarp(base)
        logs.append(msg)
    except Exception as e:
        logs.append(f"docunet_unwarp: error {e}")

    # Stamp Removal
    try:
        base, msg = remove_stamps(base)
        logs.append(msg)
    except Exception as e:
        logs.append(f"remove_stamps: error {e}")


    # Deskew - conservative
    try:
        base, msg = _apply_conservative_deskew(base, quality)
        logs.append(msg)
    except Exception as e:
        logs.append(f"deskew: error {e}")

    # Border removal — crop away scanner borders and stray marks
    try:
        base, msg = remove_borders(base)
        logs.append(msg)
    except Exception as e:
        logs.append(f"border_removal: error {e}")

    # Speckle removal — remove tiny isolated noise components
    noise_level = quality.get("noise", 0)
    if noise_level > 0.05:
        try:
            # Higher noise → larger min_area threshold to catch more speckle
            min_area = 12 if noise_level < 0.1 else 20
            base, msg = remove_speckle(base, min_area=min_area)
            logs.append(msg)
        except Exception as e:
            logs.append(f"speckle_removal: error {e}")
    else:
        logs.append(f"speckle_removal: skipped (noise {noise_level:.3f} < 0.05)")

    # 4. Profile-aware decisions
    # For HANDWRITTEN: minimal, avoid binarization
    # For MAP: almost none
    # For PRINTED/MIXED/UNKNOWN: moderate
    is_handwritten = profile == PROFILE_HANDWRITTEN
    is_map = profile == PROFILE_MAP

    if is_map:
        # For maps, don't apply text preprocessing blindly; just return original and grayscale
        logger.info("page %d profile MAP: minimal variants", page_idx)
        # Generate only original and grayscale
        variants = {
            "original": original.copy(),
            "grayscale": _to_grayscale_bgr(original),
        }
        # Score and pick best (likely original)
        scores = {}
        for name, img in variants.items():
            try:
                scores[name] = score_variant(img, name)["score"]
            except Exception:
                scores[name] = 0.0
        best = max(scores, key=lambda k: scores[k])
        return {
            "original": original,
            "quality": quality,
            "base_image": base,
            "variants": variants,
            "scores": scores,
            "best_variant": best,
            "best_image": variants[best],
            "logs": logs,
            "profile": profile,
        }

    # 5. Generate multiple candidate variants from base
    # Decide whether to include illumination variant: background uneven OR profile MIXED (mixed needs illumination)
    include_illum = detect_background_uneven(quality)
    # For MIXED (handwritten+printed), illumination helps normalize uneven legacy scans
    if profile == PROFILE_MIXED:
        include_illum = True
        logs.append(f"MIXED profile → force illumination (bg var {quality['background_variation']})")
    elif include_illum:
        logs.append(f"background uneven detected var {quality['background_variation']} → including illumination variant")
    else:
        logs.append(f"background even var {quality['background_variation']} → skip illumination (profile {profile})")

    # Check adaptive decisions for logging (tuned for faded)
    denoise_needed = should_denoise(quality)
    contrast_needed = should_enhance_contrast(quality)
    binarize_needed = should_binarize(quality, is_handwritten=is_handwritten)

    logs.append(f"adaptive decisions: denoise_needed={denoise_needed} contrast_needed={contrast_needed} binarize_needed={binarize_needed} (profile {profile})")

    # Generate all variants (now 5-7: original, grayscale, contrast, light_denoise, adaptive_threshold, faded_enhance, illumination)
    # faded_enhance auto-included when std<35 or dr<90; illumination when include_illum or MIXED
    try:
        variants = generate_variants(base, include_illumination=include_illum, profile=profile)
        logs.append(f"generated {len(variants)} variants: {list(variants.keys())}")
    except Exception as e:
        logger.error("variant generation failed: %s", e)
        variants = {"original": original.copy()}

    # 6. Score each variant for OCR suitability
    scores = {}
    breakdowns = {}
    for name, img in variants.items():
        try:
            result = score_variant(img, name)
            scores[name] = result["score"]
            breakdowns[name] = result["breakdown"]
            logs.append(f"score {name}: {result['score']:.3f} {result['breakdown']}")
        except Exception as e:
            logger.warning("scoring failed %s: %s", name, e)
            scores[name] = 0.0
            logs.append(f"score {name}: error {e}")

    # For HANDWRITTEN, penalize binarized if scorer didn't already
    # And ensure grayscale/contrast preferred
    if is_handwritten and "adaptive_threshold" in scores:
        # If handwritten and quality indicates faded but not high contrast, don't pick threshold
        # Reduce threshold score by 0.15 to avoid destructive choice
        if scores["adaptive_threshold"] > 0:
            original_score = scores["adaptive_threshold"]
            scores["adaptive_threshold"] = max(0.05, original_score - 0.15)
            logs.append(f"handwritten penalize threshold {original_score:.3f} → {scores['adaptive_threshold']:.3f}")

    # Select best
    try:
        best_variant = select_best_variant(variants)  # internal scoring, but we already scored
        # Use our scores to override if needed
        # Actually select_best_variant recomputes; we can just use max of our scores
        best_variant = max(scores, key=lambda k: scores[k])
        best_image = variants[best_variant]
        logs.append(f"selected best {best_variant} score {scores[best_variant]:.3f}")
    except Exception as e:
        logger.error("best selection failed: %s", e)
        best_variant = "original"
        best_image = variants.get("original", original)

    elapsed = time.time() - start
    logs.append(f"total {elapsed:.2f}s profile {profile}")

    return {
        "original": original,
        "quality": quality,
        "base_image": base,
        "variants": variants,
        "scores": scores,
        "breakdowns": breakdowns,
        "best_variant": best_variant,
        "best_image": best_image,
        "logs": logs,
        "profile": profile,
        "elapsed": elapsed,
    }


def _to_grayscale_bgr(image: np.ndarray) -> np.ndarray:
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY) if len(image.shape) == 3 else image
    return cv2.cvtColor(gray, cv2.COLOR_GRAY2BGR)


async def adaptive_preprocess_document(document_id: str, profile: str = PROFILE_UNKNOWN) -> Dict:
    """Adaptive pipeline for whole document.

    Returns dict compatible with new API: pages with selected_variant and variants.
    Also preserves old fields for backwards compat: pages_processed, processed_images, etc.
    """
    from fastapi import HTTPException
    from app.services import document_service
    from app.services.preprocessing.pdf_renderer import pdf_bytes_to_images, is_pdf_bytes

    start = time.time()
    logger.info("adaptive preprocess document %s profile %s", document_id, profile)

    # Fetch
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

    # Load pages
    is_pdf = doc.file_type == ".pdf" or (raw[:4] == b"%PDF")
    images = []
    try:
        if is_pdf:
            images = pdf_bytes_to_images(raw, dpi=settings.preprocess_dpi)
        else:
            # Use helper from pipeline
            from app.services.preprocessing.pipeline import _load_image_from_bytes

            images = [_load_image_from_bytes(raw)]
    except Exception as e:
        raise HTTPException(status_code=422, detail=f"Failed to decode: {e}")

    pages = [None] * len(images)  # type: ignore
    all_original_paths = [None] * len(images)  # type: ignore
    all_best_paths = [None] * len(images)  # type: ignore
    all_debug_paths: list = []
    overall_logs: list = []
    overall_status = "completed"

    # Parallel processing: CPU-bound CV ops -> use threads (limited by preprocess_max_workers)
    import asyncio

    max_workers = max(1, int(getattr(settings, "preprocess_max_workers", 4)))
    sem = asyncio.Semaphore(max_workers)

    async def _process_page(idx: int, img):
        page_num = idx + 1
        async with sem:
            try:
                # adaptive_preprocess_single_image is CPU-bound -> run in thread
                result = await asyncio.to_thread(adaptive_preprocess_single_image, img, page_num, profile)
            except Exception as e:
                logger.error("adaptive single page %d failed: %s", page_num, e, exc_info=True)
                result = {
                    "original": img,
                    "quality": {},
                    "variants": {"original": img},
                    "scores": {"original": 0.5},
                    "best_variant": "original",
                    "best_image": img,
                    "logs": [f"error {e}"],
                    "profile": profile,
                }
            return page_num, result, img

    # Gather all pages in parallel
    if len(images) == 1:
        gathered = [await _process_page(0, images[0])]
    else:
        gathered = await asyncio.gather(*[_process_page(i, im) for i, im in enumerate(images)])

    # Now save sequentially (I/O) but with results ready — saves are fast vs CPU
    for page_num, result, _orig_img in sorted(gathered, key=lambda x: x[0]):
        idx = page_num - 1
        try:
            rel_original = f"processed/{document_id}/page_{page_num:03d}_original.png"
            rel_debug_original = f"debug/{document_id}/page_{page_num:03d}_original.png"
            for rel in [rel_original, rel_debug_original]:
                ok, buf = cv2.imencode(".png", result["original"])
                if ok:
                    storage.save(buf.tobytes(), rel)
            all_original_paths[idx] = rel_original

            rel_best = f"processed/{document_id}/page_{page_num:03d}_processed.png"
            all_best_paths[idx] = rel_best
            ok, buf = cv2.imencode(".png", result["best_image"])
            if ok:
                storage.save(buf.tobytes(), rel_best)
                rel_best_debug = f"debug/{document_id}/page_{page_num:03d}_{result['best_variant']}.png"
                storage.save(buf.tobytes(), rel_best_debug)

            for vname, vimg in result["variants"].items():
                rel_v = f"debug/{document_id}/page_{page_num:03d}_{vname}.png"
                try:
                    ok, buf = cv2.imencode(".png", vimg)
                    if ok:
                        storage.save(buf.tobytes(), rel_v)
                        all_debug_paths.append(rel_v)
                except Exception as e:
                    logger.warning("save variant %s page %d failed: %s", vname, page_num, e)

            variant_list = []
            for vname, score in result["scores"].items():
                variant_list.append({"name": vname, "score": round(float(score), 3)})

            pages[idx] = {
                "page": page_num,
                "selected_variant": result["best_variant"],
                "variants": sorted(variant_list, key=lambda x: x["score"], reverse=True),
                "quality": result["quality"],
                "profile": result.get("profile", profile),
                "logs": result["logs"][-6:],
            }
            overall_logs.extend([f"page {page_num}: {m}" for m in result["logs"]])

        except Exception as e:
            logger.error("save page %d failed: %s", page_num, e, exc_info=True)
            pages[idx] = {
                "page": page_num,
                "selected_variant": "original",
                "variants": [{"name": "original", "score": 0.5}],
                "quality": {},
                "profile": profile,
                "logs": [str(e)],
            }
            overall_status = "completed_with_errors"

    # Filter None placeholders (should not happen)
    all_original_paths = [p for p in all_original_paths if p is not None]
    all_best_paths = [p for p in all_best_paths if p is not None]
    pages = [p for p in pages if p is not None]

    elapsed = time.time() - start

    # Persist metadata (update document)
    try:
        from app.services.document_service import _IN_MEMORY_STORE, _mongo_available
        from app.core.database import get_mongo_db

        update_fields = {
            "preprocess_status": overall_status,
            "pages_processed": len(images),
            "processed_images": all_best_paths,
            "original_images": all_original_paths,
            "debug_images": all_debug_paths,
            "preprocess_pages": pages,
            "preprocess_logs": overall_logs,
            "status": "PROCESSING" if overall_status == "completed" else "REVIEW_REQUIRED",
        }

        if document_id in _IN_MEMORY_STORE:
            _IN_MEMORY_STORE[document_id].update(update_fields)

        if await _mongo_available():
            try:
                db = get_mongo_db()
                await db["documents"].update_one({"id": document_id}, {"$set": update_fields})
            except Exception as e:
                logger.debug("mongo update adaptive failed: %s", e)
    except Exception as e:
        logger.warning("persist adaptive failed: %s", e)

    # Return new structure + old for compat
    return {
        "document_id": document_id,
        "pages_processed": len(images),
        "status": overall_status,
        "processed_images": all_best_paths,
        "original_images": all_original_paths,
        "debug_images": all_debug_paths,
        "pages": pages,
        "logs": overall_logs,
        "errors": [],
        "elapsed_seconds": round(elapsed, 2),
        "profile": profile,
    }
