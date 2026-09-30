"""PDF to image rendering via PyMuPDF (fitz)."""

import logging
from typing import List

import cv2
import fitz  # PyMuPDF
import numpy as np

logger = logging.getLogger("land_record.preprocessing.pdf")


def pdf_bytes_to_images(pdf_bytes: bytes, dpi: int = 200) -> List[np.ndarray]:
    """Render each PDF page to BGR numpy image at given DPI.

    Returns list of BGR images (cv2 format). Preserves page order.
    """
    zoom = dpi / 72.0
    mat = fitz.Matrix(zoom, zoom)
    images: List[np.ndarray] = []
    try:
        doc = fitz.open(stream=pdf_bytes, filetype="pdf")
        logger.info("PDF opened: %d pages, dpi=%d zoom=%.2f", len(doc), dpi, zoom)
        for i, page in enumerate(doc):
            try:
                pix = page.get_pixmap(matrix=mat, alpha=False)
                # pix.samples is RGB, convert to BGR for OpenCV
                img = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width, pix.n)
                if pix.n == 4:
                    # RGBA -> BGR
                    img = cv2.cvtColor(img, cv2.COLOR_RGBA2BGR)
                elif pix.n == 3:
                    img = cv2.cvtColor(img, cv2.COLOR_RGB2BGR)
                elif pix.n == 1:
                    img = cv2.cvtColor(img, cv2.COLOR_GRAY2BGR)
                images.append(img)
                logger.debug("rendered PDF page %d: %dx%d", i, pix.width, pix.height)
            except Exception as e:
                logger.error("failed to render PDF page %d: %s", i, e, exc_info=True)
                raise
        doc.close()
    except Exception as e:
        logger.error("pdf_bytes_to_images failed: %s", e, exc_info=True)
        raise ValueError(f"Failed to render PDF: {e}") from e

    if not images:
        raise ValueError("PDF contains no renderable pages")
    return images


def is_pdf_bytes(data: bytes) -> bool:
    return data[:4] == b"%PDF"
