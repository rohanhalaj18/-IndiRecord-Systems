"""OCR interfaces - replaceable contracts."""

from abc import ABC, abstractmethod
from typing import List, Protocol
import numpy as np


class OcrResult(Protocol):
    text: str
    confidence: float
    bbox: List[int]
    page: int
    engine: str
    language: str


class OcrAdapter(ABC):
    """Replaceable OCR engine contract."""

    name: str  # e.g. paddleocr, tesseract, handwritten, regional, fallback

    @abstractmethod
    async def recognize(self, image: np.ndarray, language: str, page: int = 1) -> List[dict]:
        """Return list of dicts {text, confidence, bbox, page, engine, language}."""
        ...

    def is_available(self) -> bool:
        """Whether engine can be used in this environment."""
        return True
