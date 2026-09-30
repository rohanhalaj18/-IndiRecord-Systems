from typing import List, Optional

from pydantic import BaseModel, Field


class OcrBox(BaseModel):
    text: str = Field(description="Recognized text")
    confidence: float = Field(ge=0, le=1, description="Confidence 0-1")
    bbox: List[int] = Field(description="[x1,y1,x2,y2] in image coords")
    page: int = Field(ge=1, description="1-indexed page number")
    engine: str = Field(description="paddleocr | tesseract | regional | handwritten | fallback")
    language: str = Field(description="ISO code used for OCR")


class OcrPageResult(BaseModel):
    page: int
    text: str = Field(description="Concatenated text for page")
    boxes: List[OcrBox]
    confidence: float = Field(description="Mean confidence for page")
    engine: str
    language: str


class OcrResponse(BaseModel):
    document_id: str
    pages: int
    engine_used: str = Field(description="Primary engine (router decision)")
    language: str
    script: Optional[str] = None
    recommended_ocr: Optional[str] = None
    results: List[OcrPageResult]
    raw_boxes: List[OcrBox] = Field(description="Flat list of all boxes")
    elapsed_seconds: float
    fallback_used: bool = Field(default=False, description="True if fallback/mock was used")

    model_config = {"json_schema_extra": {"example": {
        "document_id": "abc123",
        "pages": 1,
        "engine_used": "paddleocr",
        "language": "kn",
        "results": [{"page": 1, "text": "Survey No: 123", "boxes": [], "confidence": 0.91, "engine": "paddleocr", "language": "kn"}],
        "raw_boxes": [{"text": "Survey", "confidence": 0.91, "bbox": [10, 20, 80, 40], "page": 1, "engine": "paddleocr", "language": "kn"}]
    }}}


class OcrRequest(BaseModel):
    force: bool = Field(default=False, description="Re-run even if cached")
    language_override: Optional[str] = Field(default=None, description="Force language, e.g. kn")
