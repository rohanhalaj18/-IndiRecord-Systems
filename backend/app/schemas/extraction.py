from typing import Optional, Dict, Any
from pydantic import BaseModel, Field


class FieldResult(BaseModel):
    value: Optional[Any] = Field(description="Extracted value, None if not found")
    confidence: float = Field(ge=0, le=1, description="Confidence 0-1")
    source: str = Field(default="", description="Snippet of source text that produced this")
    method: str = Field(default="none", description="regex | rule | dictionary | nlp | fallback | none")
    unit: Optional[str] = Field(default=None, description="For area: canonical unit")


class AreaFieldResult(FieldResult):
    unit: Optional[str] = Field(default=None, description="Canonical unit: acre, gunta, hectare, etc.")


class ExtractionResponse(BaseModel):
    document_id: str
    fields: Dict[str, FieldResult] = Field(description="Map field name -> result")
    overall_confidence: float = Field(ge=0, le=1)
    ocr_text: str = Field(description="Truncated OCR text used (2000 chars)")
    ocr_source: str = Field(description="fusion | ocr | filename_fallback | none")
    language: str
    elapsed_seconds: float

    model_config = {"json_schema_extra": {"example": {
        "document_id": "abc123",
        "fields": {
            "owner_name": {"value": "Test Owner 1", "confidence": 0.91, "source": "Owner: Test Owner 1", "method": "regex"},
            "survey_number": {"value": "123/4A", "confidence": 0.97, "source": "Survey No: 123/4A", "method": "regex"},
            "area": {"value": 2.45, "unit": "acre", "confidence": 0.88, "source": "Area: 2.45 Acre", "method": "regex"},
            "village": {"value": "Test Village", "confidence": 0.80, "source": "Village: Test Village", "method": "regex"},
        },
        "overall_confidence": 0.85,
        "ocr_text": "Survey No: 123/4A Owner: Test Owner 1 ...",
        "ocr_source": "fusion",
        "language": "en",
        "elapsed_seconds": 0.12
    }}}
