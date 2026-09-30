"""Schemas for Stage: Sarvam OCR -> Gemini Extraction."""

from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class SarvamBlock(BaseModel):
    block_id: str
    text: str
    bbox: List[int] = Field(description="[x1,y1,x2,y2]")
    confidence: float = Field(ge=0, le=1)
    language: Optional[str] = None
    script: Optional[str] = None


class SarvamPage(BaseModel):
    page_number: int
    blocks: List[SarvamBlock]
    block_count: int
    page_confidence: float


class SarvamOcrResponse(BaseModel):
    document_id: str
    provider: str = Field(default="sarvam")
    raw_response: Dict[str, Any] = Field(description="Complete raw Sarvam API response — never discarded")
    pages: List[SarvamPage]
    concatenated_text: str
    all_boxes: List[Dict[str, Any]] = Field(description="Flat list with page + block_id + bbox + confidence")
    page_count: int
    total_blocks: int
    elapsed_seconds: float
    timestamp: str

    model_config = {"json_schema_extra": {"example": {
        "document_id": "abc123",
        "provider": "sarvam",
        "raw_response": {"request_id": "mock-123", "status": "success", "pages": []},
        "pages": [{"page_number": 1, "blocks": [{"block_id": "block_1_0", "text": "Survey No: 123/4A", "bbox": [10, 20, 120, 40], "confidence": 0.94}], "block_count": 1, "page_confidence": 0.94}],
        "concatenated_text": "Survey No: 123/4A",
        "all_boxes": [],
        "page_count": 1,
        "total_blocks": 1,
        "elapsed_seconds": 1.2,
        "timestamp": "2026-03-15T10:00:00Z",
    }}}


class GeminiField(BaseModel):
    name: str
    value: Optional[Any] = Field(description="Extracted value, None if not present (never hallucinated)")
    confidence: float = Field(ge=0, le=1)
    status: str = Field(description="EXTRACTED | UNCERTAIN | UNREADABLE | AMBIGUOUS | MISSING")
    page: Optional[int] = None
    evidence: Optional[str] = Field(default=None, description="Substring of OCR text")
    source_block_ids: List[str] = Field(default_factory=list, description="Sarvam block IDs for bbox highlighting")
    unit: Optional[str] = None


class DocumentTypeInfo(BaseModel):
    value: str = Field(description="RTC | MUTATION | SURVEY_SKETCH | SALE_DEED | UNKNOWN")
    confidence: float = Field(ge=0, le=1)


class GeminiExtractionResponse(BaseModel):
    document_id: str
    document_type: DocumentTypeInfo
    fields: List[GeminiField]
    additional_fields: List[GeminiField] = Field(default_factory=list)
    warnings: List[str] = Field(default_factory=list)
    confidence: Dict[str, Any] = Field(description="ocr_confidence, gemini_confidence, system_confidence + weights")
    system_confidence: float = Field(ge=0, le=1, description="Weighted OCR+Gemini, labeled system_confidence, not calibrated")
    ocr_confidence: float = Field(ge=0, le=1)
    gemini_confidence: float = Field(ge=0, le=1)
    providers: Dict[str, str]
    elapsed_seconds: float
    gemini_elapsed_seconds: Optional[float] = None
    timestamp: str
    raw_gemini: Optional[Dict[str, Any]] = Field(default=None, description="Raw Gemini JSON preserved for audit")

    model_config = {"json_schema_extra": {"example": {
        "document_id": "abc123",
        "document_type": {"value": "RTC", "confidence": 0.95},
        "fields": [
            {"name": "owner_name", "value": "Ramesh Kumar", "confidence": 0.94, "status": "EXTRACTED", "page": 1, "evidence": "Owner: Ramesh Kumar", "source_block_ids": ["block_1_2"]},
            {"name": "survey_number", "value": "123/4A", "confidence": 0.97, "status": "EXTRACTED", "page": 1, "evidence": "Survey No. 123/4A", "source_block_ids": ["block_1_0"]},
            {"name": "area", "value": "2.50", "unit": "acre", "confidence": 0.88, "status": "EXTRACTED", "page": 1, "evidence": "2.50 acres", "source_block_ids": ["block_1_5"]},
            {"name": "khata_number", "value": None, "confidence": 0, "status": "MISSING", "page": None, "evidence": None, "source_block_ids": []}
        ],
        "additional_fields": [],
        "warnings": [],
        "confidence": {"ocr_confidence": 0.87, "gemini_confidence": 0.93, "system_confidence": 0.90},
        "system_confidence": 0.90,
        "ocr_confidence": 0.87,
        "gemini_confidence": 0.93,
        "providers": {"ocr": "sarvam", "extraction": "gemini", "gemini_model": "gemini-2.0-flash"},
        "elapsed_seconds": 2.1,
        "timestamp": "2026-03-15T10:00:00Z"
    }}}
