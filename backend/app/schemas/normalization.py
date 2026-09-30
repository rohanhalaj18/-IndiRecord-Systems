from typing import Optional, Dict, Any
from pydantic import BaseModel, Field


class NormalizedField(BaseModel):
    original: Optional[Any] = Field(description="Original extracted value")
    normalized: Optional[Any] = Field(description="Normalized value")
    value: Optional[Any] = Field(description="Alias for normalized (for area, value is numeric)")
    unit: Optional[str] = Field(default=None, description="Canonical unit for area")
    rule: str = Field(description="Normalization rule applied, e.g. AREA_UNIT_AC_TO_ACRE")
    confidence: float = Field(ge=0, le=1)
    source: str = Field(default="")
    method: str = Field(default="")


class NormalizationResponse(BaseModel):
    document_id: str
    fields: Dict[str, NormalizedField]
    overall_confidence: float = Field(ge=0, le=1)
    language: str
    elapsed_seconds: float

    model_config = {"json_schema_extra": {"example": {
        "document_id": "abc123",
        "fields": {
            "area": {"original": "2.5 AC", "normalized": "2.5 acre", "value": 2.5, "unit": "acre", "rule": "AREA_UNIT_AC_TO_ACRE", "confidence": 0.88},
            "owner_name": {"original": "ramesh kumar", "normalized": "Ramesh Kumar", "value": "Ramesh Kumar", "rule": "OWNER_TITLECASE", "confidence": 0.91},
            "survey_number": {"original": "123/4a", "normalized": "123/4A", "value": "123/4A", "rule": "SURVEY_UPPER", "confidence": 0.97}
        },
        "overall_confidence": 0.85,
        "language": "en",
        "elapsed_seconds": 0.08
    }}}
