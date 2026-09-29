"""OCR package — Sarvam only (stage spec). Other engines removed."""

from app.services.ocr.sarvam_pipeline import get_sarvam_ocr_result as get_ocr_result
from app.services.ocr.sarvam_pipeline import run_sarvam_ocr as run_ocr

__all__ = ["run_ocr", "get_ocr_result"]
