from typing import Optional

from pydantic import BaseModel, Field


class TriageResponse(BaseModel):
    document_id: str = Field(description="Source document ID")
    document_type: str = Field(description="Predicted document type, e.g. land_record")
    document_type_confidence: float = Field(ge=0, le=1)
    document_type_reason: str
    language: str = Field(description="ISO 639-1 code, e.g. kn, hi, en")
    script: str = Field(description="Script name, e.g. Kannada, Devanagari, Latin")
    language_confidence: float = Field(ge=0, le=1)
    handwriting_probability: float = Field(ge=0, le=1, description="0=printed, 1=handwritten")
    handwriting_reason: str
    quality_score: float = Field(ge=0, le=1, description="0=poor, 1=excellent")
    quality_reason: str
    orientation: int = Field(description="Detected orientation 0/90/180/270")
    orientation_confidence: float = Field(ge=0, le=1)
    orientation_reason: str
    recommended_ocr: str = Field(description="printed | regional | handwritten")
    elapsed_seconds: float

    model_config = {"json_schema_extra": {"example": {
        "document_id": "abc123",
        "document_type": "land_record",
        "document_type_confidence": 0.89,
        "document_type_reason": "table grid",
        "language": "kn",
        "script": "Kannada",
        "language_confidence": 0.85,
        "handwriting_probability": 0.82,
        "handwriting_reason": "handwritten (var 1.4)",
        "quality_score": 0.76,
        "quality_reason": "blur 420→0.84",
        "orientation": 0,
        "orientation_confidence": 0.85,
        "orientation_reason": "deskew 1.2° → 0",
        "recommended_ocr": "handwritten",
        "elapsed_seconds": 0.42
    }}}
