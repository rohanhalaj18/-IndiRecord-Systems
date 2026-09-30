import logging

from fastapi import APIRouter, File, UploadFile, HTTPException, Query

from app.services.ocr.handwriting_service import handwriting_service
from app.core.config import settings

logger = logging.getLogger("land_record.api.handwriting")

router = APIRouter()


@router.post(
    "/handwriting",
    summary="Handwriting OCR inference (TrOCR)",
    description="Accepts a text-line image crop (png/jpg/tiff), runs TrOCR and returns text + confidence. Model replaceable via TROCR_MODEL_NAME.",
)
async def handwriting_ocr(
    file: UploadFile = File(..., description="Handwritten line crop image"),
    language: str = Query(default="en", description="Language hint, e.g. en, hi, kn"),
):
    # Validate file
    if not file.filename:
        raise HTTPException(status_code=400, detail="Filename required")
    ext = file.filename.lower().split(".")[-1] if "." in file.filename else ""
    if ext not in ("png", "jpg", "jpeg", "tiff", "tif", "bmp", "webp"):
        # Allow any image, but warn
        logger.warning("handwriting upload with unusual ext %s", ext)

    data = await file.read()
    if not data or len(data) == 0:
        raise HTTPException(status_code=400, detail="Empty file")
    if len(data) > settings.upload_max_size_mb * 1024 * 1024:
        raise HTTPException(status_code=413, detail="File too large")

    # Decode image
    import cv2
    import numpy as np

    nparr = np.frombuffer(data, np.uint8)
    img = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
    if img is None:
        # Try PIL fallback
        try:
            from PIL import Image
            import io

            pil = Image.open(io.BytesIO(data))
            if pil.mode != "RGB":
                pil = pil.convert("RGB")
            rgb = np.array(pil)
            img = cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)
        except Exception as e:
            raise HTTPException(status_code=422, detail=f"Failed to decode image: {e}")
    if img is None:
        raise HTTPException(status_code=422, detail="Failed to decode image")

    # Run TrOCR single line
    try:
        # If image is larger than line (maybe full page), detect lines first?
        # For this endpoint, treat upload as single line crop directly
        result = handwriting_service.recognize_line(img, language=language)
        return {
            "text": result["text"],
            "confidence": result["confidence"],
            "model": result.get("model", "trocr"),
            "engine": "handwritten",
            "language": language,
        }
    except Exception as e:
        logger.exception("handwriting OCR failed")
        raise HTTPException(status_code=500, detail=f"Handwriting OCR failed: {e}")


@router.get(
    "/handwriting/info",
    summary="Handwriting model info",
)
async def handwriting_info():
    from app.services.ocr.handwriting_service import _load_trocr, _get_device

    try:
        proc, model, device = _load_trocr()
        available = proc is not None
        error = None
    except Exception as e:
        available = False
        error = str(e)
        device = _get_device()

    return {
        "model_name": settings.trocr_model_name,
        "device": device,
        "available": available,
        "fallback": not available,
        "error": error,
        "max_length": settings.trocr_max_length,
    }
