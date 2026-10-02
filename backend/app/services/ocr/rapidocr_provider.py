"""Local RapidOCR provider — High-performance, offline ONNX-based OCR.

Provides zero-cost, offline OCR fallback when Sarvam API is unavailable,
exhausts quotas (HTTP 402/429), or when working in local air-gapped environments.
"""

import io
import logging
from typing import Any, Dict, List, Optional
import cv2
import numpy as np

logger = logging.getLogger("land_record.ocr.rapidocr")

_RAPID_OCR_INSTANCE = None


def is_rapidocr_available() -> bool:
    try:
        from rapidocr_onnxruntime import RapidOCR
        return True
    except ImportError:
        return False


def get_rapidocr_instance():
    global _RAPID_OCR_INSTANCE
    if _RAPID_OCR_INSTANCE is None:
        try:
            from rapidocr_onnxruntime import RapidOCR
            _RAPID_OCR_INSTANCE = RapidOCR()
            logger.info("Initialized local RapidOCR engine")
        except Exception as e:
            logger.error("Failed to initialize RapidOCR: %s", e)
            return None
    return _RAPID_OCR_INSTANCE


def run_rapidocr_on_image(
    image_input: Any,
    page_number: int = 1,
    language: str = "en",
) -> List[Dict[str, Any]]:
    """Run RapidOCR on numpy image array or raw image bytes.

    Returns normalized block list:
    [{block_id, text, bbox: [x1, y1, x2, y2], confidence, language, page}]
    """
    engine = get_rapidocr_instance()
    if engine is None:
        return []

    # If bytes, decode to cv2 mat
    if isinstance(image_input, (bytes, bytearray)):
        nparr = np.frombuffer(image_input, np.uint8)
        img = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
    else:
        img = image_input

    if img is None:
        return []

    try:
        results, _ = engine(img)
    except Exception as e:
        logger.error("RapidOCR inference failed on page %d: %s", page_number, e)
        return []

    if not results:
        return []

    blocks = []
    for idx, item in enumerate(results):
        try:
            box, text, score = item
            text = str(text).strip()
            if not text:
                continue

            xs = [pt[0] for pt in box]
            ys = [pt[1] for pt in box]
            bbox = [int(min(xs)), int(min(ys)), int(max(xs)), int(max(ys))]
            conf = float(score)

            blocks.append({
                "block_id": f"rapid_p{page_number}_b{idx}",
                "text": text,
                "bbox": bbox,
                "confidence": round(min(max(conf, 0.0), 1.0), 3),
                "language": language,
                "page": page_number,
            })
        except Exception as err:
            logger.debug("Error parsing RapidOCR item: %s", err)
            continue

    return blocks


def run_rapidocr_on_pdf_bytes(
    pdf_bytes: bytes,
    max_pages: int = 30,
) -> Dict[str, Any]:
    """Parse multi-page PDF using PyMuPDF + RapidOCR.

    Returns dict compatible with Sarvam raw response:
    {
      "status": "success",
      "provider": "rapidocr",
      "pages": [
         {"page_number": p, "blocks": [...], "page_confidence": ...}
      ]
    }
    """
    import fitz  # PyMuPDF

    doc = fitz.open(stream=pdf_bytes, filetype="pdf")
    total_pages = len(doc)
    logger.info("RapidOCR processing PDF with %d pages (limit %d)", total_pages, max_pages)

    # Smart page selection for long documents:
    # If total_pages > max_pages, sample preamble (first 10) + schedule/conclusion (last 10) + middle
    if total_pages <= max_pages:
        page_indices = list(range(total_pages))
    else:
        half = max_pages // 2
        first_part = list(range(half))
        last_part = list(range(total_pages - half, total_pages))
        page_indices = sorted(list(set(first_part + last_part)))
        logger.info("Sampling %d representative pages from %d-page PDF", len(page_indices), total_pages)

    pages_out = []
    all_blocks_flat = []

    for idx, p_idx in enumerate(page_indices):
        page = doc[p_idx]
        pix = page.get_pixmap(dpi=150)
        img_bytes = pix.tobytes("png")
        p_num = p_idx + 1

        blocks = run_rapidocr_on_image(img_bytes, page_number=p_num)
        avg_conf = (
            round(sum(b["confidence"] for b in blocks) / len(blocks), 3)
            if blocks
            else 0.0
        )
        pages_out.append({
            "page_number": p_num,
            "blocks": blocks,
            "block_count": len(blocks),
            "page_confidence": avg_conf,
        })
        all_blocks_flat.extend(blocks)

    return {
        "status": "success",
        "provider": "rapidocr",
        "page_count": len(pages_out),
        "total_blocks": len(all_blocks_flat),
        "pages": pages_out,
    }
