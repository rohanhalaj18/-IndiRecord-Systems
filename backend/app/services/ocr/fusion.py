"""OCR Fusion Service — compare Paddle, Tesseract, TrOCR, Regional and fuse.

Transparent confidence: not blind avg, weighted + agreement bonus + disagreement penalty.
Stores raw, fused, disagreement.

IoU grouping to align boxes across engines.
"""

import logging
import hashlib
from collections import Counter, defaultdict
from typing import List, Dict, Tuple

import numpy as np

logger = logging.getLogger("land_record.ocr.fusion")

# Engine reliability weights (tune after validation)
ENGINE_WEIGHTS = {
    "paddleocr": 1.0,
    "tesseract": 0.9,
    "handwritten": 1.1,  # TrOCR for handwriting
    "regional": 1.0,
    "fallback": 0.7,
}

# Confidence thresholds for status
HIGH_CONF = 0.80
MED_CONF = 0.55


def _iou(b1: List[int], b2: List[int]) -> float:
    x1, y1, x2, y2 = b1
    xx1, yy1, xx2, yy2 = b2
    ix1, iy1 = max(x1, xx1), max(y1, yy1)
    ix2, iy2 = min(x2, xx2), min(y2, yy2)
    if ix2 <= ix1 or iy2 <= iy1:
        return 0.0
    inter = (ix2 - ix1) * (iy2 - iy1)
    a1 = (x2 - x1) * (y2 - y1)
    a2 = (xx2 - xx1) * (yy2 - yy1)
    union = a1 + a2 - inter
    return inter / union if union > 0 else 0.0


def _normalize_text(t: str) -> str:
    # For agreement, normalize case/space/punct
    return " ".join(t.strip().lower().split())


def _fused_confidence(
    confidences: List[float],
    engines: List[str],
    agreement: int,
    distinct_texts: int,
    text_variation: bool,
) -> Tuple[float, str]:
    """Transparent confidence, not blind avg.

    Steps:
      1. Weighted mean by ENGINE_WEIGHTS
      2. Agreement bonus +0.05 per extra agreeing engine (max +0.15)
      3. Disagreement penalty -0.10 per distinct text beyond 1
      4. Variation penalty if texts are similar but not identical (e.g., "Ramesh" vs "Ramesh Kumar")? For now distinct count.

    Returns (confidence, reason).
    """
    if not confidences:
        return 0.0, "no confidences"

    weights = [ENGINE_WEIGHTS.get(e, 0.8) for e in engines]
    w_mean = float(np.average(confidences, weights=weights)) if sum(weights) > 0 else float(np.mean(confidences))

    bonus = 0.0
    if agreement >= 2:
        bonus += min(0.15, (agreement - 1) * 0.05)
        reason_bonus = f"agreement+{bonus:.2f}"
    else:
        reason_bonus = "single"

    penalty = 0.0
    if distinct_texts > 1:
        penalty = (distinct_texts - 1) * 0.10
        # If variation is minor (e.g., case), smaller penalty
        if text_variation:
            penalty *= 0.5
        reason_pen = f"disagreement-{penalty:.2f} ({distinct_texts} texts)"
    else:
        reason_pen = "no disagreement"

    fused = w_mean + bonus - penalty
    fused = float(np.clip(fused, 0.05, 0.98))
    reason = f"wmean {w_mean:.2f} + {reason_bonus} {reason_pen} → {fused:.2f}"
    return round(fused, 2), reason


def _fused_bbox(boxes: List[Dict]) -> List[int]:
    # Mean of bboxes
    xs1 = [b["bbox"][0] for b in boxes]
    ys1 = [b["bbox"][1] for b in boxes]
    xs2 = [b["bbox"][2] for b in boxes]
    ys2 = [b["bbox"][3] for b in boxes]
    return [int(np.mean(xs1)), int(np.mean(ys1)), int(np.mean(xs2)), int(np.mean(ys2))]


def _status_for_box(confidence: float, agreement: int, distinct: int, n_engines: int) -> str:
    if distinct > 1 and agreement >= 2:
        # Check if confidences close -> conflict
        # For now, if distinct>1 and confidence not high -> CONFLICT
        if confidence < 0.75:
            return "CONFLICT"
    if agreement >= 3 and confidence >= HIGH_CONF and distinct == 1:
        return "HIGH_CONFIDENCE"
    if agreement >= 2 and confidence >= HIGH_CONF and distinct == 1:
        return "HIGH_CONFIDENCE"
    if agreement >= 2 and confidence >= MED_CONF:
        return "MEDIUM"
    if agreement >= 2 and distinct == 1 and confidence >= 0.65:
        return "MEDIUM"
    if distinct > 1:
        return "CONFLICT"
    if confidence >= MED_CONF:
        return "MEDIUM"
    return "LOW"


class OCRFusionService:
    """Fuses multiple OCR engine outputs per page."""

    def __init__(self, iou_threshold: float = 0.4):
        self.iou_threshold = iou_threshold

    def _group_boxes(self, all_boxes: List[Dict]) -> List[List[Dict]]:
        """Cluster boxes by IoU across engines. Each cluster = one text region."""
        # Sort by confidence descending so high-conf anchors first
        sorted_boxes = sorted(all_boxes, key=lambda b: b["confidence"], reverse=True)
        clusters: List[List[Dict]] = []

        for box in sorted_boxes:
            placed = False
            for cluster in clusters:
                # Check IoU with any box in cluster
                if any(_iou(box["bbox"], other["bbox"]) > self.iou_threshold for other in cluster):
                    cluster.append(box)
                    placed = True
                    break
            if not placed:
                clusters.append([box])

        # Sort clusters top-to-bottom, left-to-right for reading order
        def cluster_key(c):
            # Mean y, then mean x
            ys = [b["bbox"][1] for b in c]
            xs = [b["bbox"][0] for b in c]
            return (int(np.mean(ys)) // 10, int(np.mean(xs)))

        clusters.sort(key=cluster_key)
        return clusters

    def fuse_page(
        self, engine_boxes: Dict[str, List[Dict]], page: int, language: str
    ) -> Tuple[List[Dict], List[Dict]]:
        """Fuse one page across engines.

        Args:
            engine_boxes: engine -> list of boxes for this page
            page: page number
            language: language hint

        Returns:
            (fused_boxes, all_raw_boxes_flat)
        """
        # Flatten with engine tag
        all_boxes = []
        for engine, boxes in engine_boxes.items():
            for b in boxes:
                # Ensure engine field matches key for raw preservation
                nb = dict(b)
                nb["engine"] = engine
                all_boxes.append(nb)

        if not all_boxes:
            return [], []

        clusters = self._group_boxes(all_boxes)
        fused = []

        for cluster in clusters:
            # Group by normalized text
            texts = [b["text"] for b in cluster]
            norm_texts = [_normalize_text(t) for t in texts]
            counter = Counter(norm_texts)
            most_common_norm, cnt = counter.most_common(1)[0]
            # Find original text that corresponds to most common norm (first occurrence with that norm)
            # Use highest confidence among those with that norm as representative
            candidates = [b for b in cluster if _normalize_text(b["text"]) == most_common_norm]
            # Pick highest confidence candidate as text source
            best = max(candidates, key=lambda b: b["confidence"])
            fused_text = best["text"]

            agreement = cnt  # number agreeing on this norm
            distinct = len(counter)
            disagreement = distinct > 1
            engines = sorted(list(set(b["engine"] for b in cluster)))
            confs = [b["confidence"] for b in cluster]
            # For fused confidence, consider only agreeing boxes? Transparent: use all in cluster weighted
            # Use agreeing subset for confidence to reward agreement
            agreeing_confs = [b["confidence"] for b in cluster if _normalize_text(b["text"]) == most_common_norm]
            # If disagreement, use agreeing confs plus penalty via distinct count
            fused_conf, reason = _fused_confidence(
                agreeing_confs if disagreement else confs,
                [b["engine"] for b in cluster if _normalize_text(b["text"]) == most_common_norm] if disagreement else [b["engine"] for b in cluster],
                agreement,
                distinct,
                text_variation=distinct > 1,
            )

            status = _status_for_box(fused_conf, agreement, distinct, len(engine_boxes))

            fused_bbox = _fused_bbox(cluster) if len(cluster) > 1 else cluster[0]["bbox"]

            raw_texts = {b["engine"]: b["text"] for b in cluster}
            raw_confs = {b["engine"]: b["confidence"] for b in cluster}

            fused.append({
                "text": fused_text,
                "confidence": fused_conf,
                "agreement": agreement,
                "engines": engines,
                "status": status,
                "bbox": fused_bbox,
                "page": page,
                "language": language,
                "raw_texts": raw_texts,
                "raw_confidences": raw_confs,
                "disagreement": disagreement,
                "reason": reason,
            })

        # Sort fused by y,x for reading order (already clustered sorted)
        return fused, all_boxes

    async def fuse_document(
        self,
        document_id: str,
        engine_results: Dict[str, List[Dict]],  # engine -> flat list of boxes across pages
        language: str,
        pages: int,
    ) -> Dict:
        """Fuse whole document across pages.

        engine_results: each engine's list of boxes (with page field)
        """
        # Group by page
        per_page_engine = defaultdict(lambda: defaultdict(list))  # type: ignore
        for engine, boxes in engine_results.items():
            for b in boxes:
                per_page_engine[b["page"]][engine].append(b)

        fused_pages = []
        all_fused = []
        raw_all = []
        for page in range(1, pages + 1):
            engine_boxes = per_page_engine[page]
            # Ensure all engines present even if empty
            fused, raw = self.fuse_page(engine_boxes, page, language)
            # Page-level fused text and confidence
            page_text = " ".join([f["text"] for f in fused if f["text"] and f["text"] != "(no text detected)"])
            page_conf = float(np.mean([f["confidence"] for f in fused])) if fused else 0.0
            # Page status: worst of boxes? Or mean
            if any(f["status"] == "CONFLICT" for f in fused):
                page_status = "CONFLICT"
            elif all(f["status"] == "HIGH_CONFIDENCE" for f in fused) and fused:
                page_status = "HIGH_CONFIDENCE"
            elif any(f["status"] == "LOW" for f in fused):
                page_status = "LOW"
            else:
                page_status = "MEDIUM"

            fused_pages.append({
                "page": page,
                "fused_text": page_text,
                "boxes": fused,
                "confidence": round(page_conf, 2),
                "status": page_status,
            })
            all_fused.extend(fused)
            raw_all.extend(raw)

        overall_conf = float(np.mean([f["confidence"] for f in all_fused])) if all_fused else 0.0
        # Overall status
        if any(p["status"] == "CONFLICT" for p in fused_pages):
            overall_status = "CONFLICT"
        elif all(p["status"] == "HIGH_CONFIDENCE" for p in fused_pages) and fused_pages:
            overall_status = "HIGH_CONFIDENCE"
        elif overall_conf >= HIGH_CONF:
            overall_status = "HIGH_CONFIDENCE"
        elif overall_conf >= MED_CONF:
            overall_status = "MEDIUM"
        elif overall_conf > 0:
            overall_status = "LOW"
        else:
            overall_status = "LOW"

        # Build raw_results flat per engine (preserve)
        raw_results = {engine: boxes for engine, boxes in engine_results.items()}

        return {
            "document_id": document_id,
            "pages": pages,
            "language": language,
            "raw_results": raw_results,
            "fused": fused_pages,
            "overall_confidence": round(overall_conf, 2),
            "overall_status": overall_status,
        }


# ---- Document-level fusion orchestration ----

async def run_fusion(document_id: str, force: bool = False, language_override: str | None = None) -> dict:
    """Run OCR via all engines and fuse. Persists to Mongo + memory.

    Steps:
      1. Load document, determine language (triage or override)
      2. Load pages (prefer processed)
      3. For each page, run Paddle, Tesseract, Handwritten (TrOCR), Regional
      4. Fuse via OCRFusionService (IoU, agreement, weighted confidence)
      5. Store raw + fused
    """
    import time
    import logging
    from fastapi import HTTPException
    from app.services import document_service
    from app.services.ocr.adapters import PaddleOcrAdapter, TesseractAdapter, HandwritingOcrAdapter, RegionalOcrAdapter, FallbackOcrAdapter
    from app.services.ocr.service import _load_pages_for_ocr  # reuse
    from app.core.config import settings
    from app.utils.storage import get_storage

    logger = logging.getLogger("land_record.ocr.fusion")
    start = time.time()

    # Check cache if not force
    if not force:
        existing = await get_fusion_result(document_id, raise_if_missing=False)
        if existing:
            logger.info("Fusion cached for %s", document_id)
            return existing

    # Fetch document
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

    # Language Determination (triage or override)
    language = language_override or settings.default_language
    try:
        from app.services.document_service import _IN_MEMORY_STORE, _mongo_available
        from app.core.database import get_mongo_db

        triage_result = None
        meta = _IN_MEMORY_STORE.get(document_id, {})
        if "triage_result" in meta:
            triage_result = meta["triage_result"]
        elif await _mongo_available():
            try:
                db = get_mongo_db()
                d = await db["documents"].find_one({"id": document_id}, {"triage_result": 1})
                if d and "triage_result" in d:
                    triage_result = d["triage_result"]
            except Exception:
                pass
        if triage_result:
            language = language_override or triage_result.get("language", language)
        else:
            # Quick hint from filename
            from app.services.triage.detectors import LanguageDetector
            try:
                ld = LanguageDetector()
                first_img = _load_pages_for_ocr(doc, raw, use_processed=False)[0]
                lang, _, _ = ld.detect(first_img, doc.id, doc.original_filename, doc.file_type)
                language = language_override or lang
            except Exception:
                pass
    except Exception as e:
        logger.debug("triage language for fusion failed: %s", e)

    # Load pages
    try:
        pages = _load_pages_for_ocr(doc, raw, use_processed=True)
    except Exception as e:
        raise HTTPException(status_code=422, detail=f"Failed to load pages for fusion: {e}")

    num_pages = len(pages)
    logger.info("Fusion for %s: %d pages, language=%s", document_id, num_pages, language)

    # Prepare adapters (all 4 + fallback)
    adapters = {
        "paddleocr": PaddleOcrAdapter(),
        "tesseract": TesseractAdapter(),
        "handwritten": HandwritingOcrAdapter(),
        "regional": RegionalOcrAdapter(),
    }

    # Collect per-engine results across pages
    engine_results: dict[str, list] = {name: [] for name in adapters}
    # Also include fallback as separate for completeness? Use same as paddle fallback already

    for idx, img in enumerate(pages):
        page_num = idx + 1
        for name, adapter in adapters.items():
            try:
                # Check availability; if not available, fallback will be used inside adapter (it already does)
                boxes = await adapter.recognize(img, language, page_num)
                # Ensure page field correct
                for b in boxes:
                    b["page"] = page_num
                    b["engine"] = name
                    b["language"] = language
                engine_results[name].extend(boxes)
                logger.debug("Fusion page %d engine %s: %d boxes", page_num, name, len(boxes))
            except Exception as e:
                logger.warning("Fusion engine %s page %d failed: %s", name, page_num, e)
                # Provide empty list for that engine/page
                continue

    # If no boxes from any engine, ensure at least fallback
    total_boxes = sum(len(v) for v in engine_results.values())
    if total_boxes == 0:
        # Use fallback mock
        fb = FallbackOcrAdapter()
        for idx, img in enumerate(pages):
            boxes = await fb.recognize(img, language, idx + 1)
            engine_results["fallback"] = engine_results.get("fallback", []) + boxes
        # Remove empty fallback if not needed

    # Fuse
    service = OCRFusionService(iou_threshold=0.4)
    fused = await service.fuse_document(document_id, engine_results, language, num_pages)
    fused["elapsed_seconds"] = round(time.time() - start, 2)
    # Add raw_results already in fused; ensure all engines present
    # Persist
    try:
        from app.services.document_service import _IN_MEMORY_STORE, _mongo_available
        from app.core.database import get_mongo_db
        import datetime

        update_fields = {
            "fusion_result": fused,
            "fusion_at": datetime.datetime.now(datetime.timezone.utc),
        }
        if document_id in _IN_MEMORY_STORE:
            _IN_MEMORY_STORE[document_id].update(update_fields)
            _IN_MEMORY_STORE[document_id]["fusion_result"] = fused
        if await _mongo_available():
            try:
                db = get_mongo_db()
                await db["documents"].update_one({"id": document_id}, {"$set": update_fields})
                await db["documents"].update_one({"id": document_id}, {"$set": {"fusion_result": fused}})
            except Exception as e:
                logger.debug("mongo fusion update failed: %s", e)
    except Exception as e:
        logger.warning("persist fusion failed: %s", e)

    logger.info("Fusion done %s: %d pages overall_conf=%.2f status=%s %.2fs", document_id, num_pages, fused["overall_confidence"], fused["overall_status"], fused["elapsed_seconds"])
    return fused


async def get_fusion_result(document_id: str, raise_if_missing: bool = True):
    from fastapi import HTTPException
    from app.services.document_service import _IN_MEMORY_STORE, _mongo_available
    from app.core.database import get_mongo_db

    meta = _IN_MEMORY_STORE.get(document_id)
    if meta and "fusion_result" in meta:
        return meta["fusion_result"]
    if await _mongo_available():
        try:
            db = get_mongo_db()
            doc = await db["documents"].find_one({"id": document_id}, {"fusion_result": 1})
            if doc and "fusion_result" in doc:
                if document_id in _IN_MEMORY_STORE:
                    _IN_MEMORY_STORE[document_id]["fusion_result"] = doc["fusion_result"]
                else:
                    _IN_MEMORY_STORE[document_id] = {"fusion_result": doc["fusion_result"]}
                return doc["fusion_result"]
        except Exception as e:
            import logging
            logging.getLogger("land_record.ocr.fusion").debug("mongo get fusion failed: %s", e)
    if raise_if_missing:
        raise HTTPException(status_code=404, detail=f"Fusion result not found for {document_id}. Run POST /api/documents/{document_id}/ocr/fuse first.")
    return None
