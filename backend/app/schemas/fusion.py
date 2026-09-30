from typing import List, Optional, Dict
from pydantic import BaseModel, Field


class FusionBox(BaseModel):
    text: str = Field(description="Selected text (most agreed)")
    confidence: float = Field(ge=0, le=1, description="Transparent fused confidence, not blind avg")
    agreement: int = Field(ge=1, description="Number of engines agreeing")
    engines: List[str] = Field(description="Contributing engines for this box")
    status: str = Field(description="HIGH_CONFIDENCE | MEDIUM | LOW | CONFLICT")
    bbox: List[int] = Field(description="[x1,y1,x2,y2] fused (mean of agreeing boxes)")
    page: int
    language: str
    raw_texts: Dict[str, str] = Field(description="engine -> text for this region")
    raw_confidences: Dict[str, float] = Field(description="engine -> confidence")
    disagreement: bool = Field(description="True if engines disagree on text")


class FusionPageResult(BaseModel):
    page: int
    fused_text: str = Field(description="Concatenated fused texts for page")
    boxes: List[FusionBox]
    confidence: float = Field(description="Mean fused confidence for page")
    status: str = Field(description="Overall page status: HIGH/MEDIUM/LOW/CONFLICT")


class FusionResponse(BaseModel):
    document_id: str
    pages: int
    language: str
    # raw per-engine results preserved
    raw_results: Dict[str, List[Dict]] = Field(description="engine -> list of raw boxes (preserved)")
    fused: List[FusionPageResult] = Field(description="Per-page fused results")
    overall_confidence: float
    overall_status: str
    elapsed_seconds: float

    model_config = {"json_schema_extra": {"example": {
        "document_id": "abc123",
        "pages": 1,
        "language": "en",
        "raw_results": {"paddleocr": [{"text": "Ramesh Kumar", "confidence": 0.91, "bbox": [10,20,80,40], "page": 1, "engine": "paddleocr", "language": "en"}]},
        "fused": [{"page": 1, "fused_text": "Ramesh Kumar", "boxes": [{"text": "Ramesh Kumar", "confidence": 0.93, "agreement": 3, "engines": ["paddleocr","trocr","tesseract"], "status": "HIGH_CONFIDENCE", "bbox": [10,20,80,40], "page": 1, "language": "en", "raw_texts": {}, "raw_confidences": {}, "disagreement": False}], "confidence": 0.93, "status": "HIGH_CONFIDENCE"}],
        "overall_confidence": 0.93,
        "overall_status": "HIGH_CONFIDENCE"
    }}}
