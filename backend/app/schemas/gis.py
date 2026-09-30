"""GIS / Cadastral Validation Schemas — Stage 10.

MongoDB + GeoJSON + 2dsphere, NOT PostGIS.
Synthetic demo data, not official government records.
"""

from typing import Any, Dict, List, Optional, Literal
from pydantic import BaseModel, Field, field_validator


class ParcelArea(BaseModel):
    value: float = Field(description="Numeric area, e.g., 2.47")
    unit: str = Field(default="acre", description="acre | hectare | gunta | ...")

    model_config = {"json_schema_extra": {"example": {"value": 2.47, "unit": "acre"}}}


class ParcelGeometry(BaseModel):
    type: str = Field(default="Polygon", description="GeoJSON type: Polygon | MultiPolygon")
    coordinates: Any = Field(description="GeoJSON coordinates [lon, lat] — NOTE: lon,lat not lat,lon")

    @field_validator("type")
    @classmethod
    def validate_type(cls, v: str) -> str:
        allowed = {"Polygon", "MultiPolygon", "Point", "LineString"}
        if v not in allowed:
            raise ValueError(f"geometry.type must be one of {allowed}")
        return v

    @field_validator("coordinates")
    @classmethod
    def validate_coordinates(cls, v: Any) -> Any:
        # Basic non-empty check; detailed GeoJSON validation happens in service/import
        if v is None or (isinstance(v, list) and len(v) == 0):
            raise ValueError("coordinates must be non-empty")
        return v

    model_config = {"json_schema_extra": {"example": {
        "type": "Polygon",
        "coordinates": [[[77.5901, 15.3401], [77.5912, 15.3401], [77.5912, 15.3412], [77.5901, 15.3412], [77.5901, 15.3401]]]
    }}}


class CadastralParcel(BaseModel):
    parcel_id: str = Field(description="Unique parcel ID, e.g., P001")
    survey_number: str = Field(description="Survey number, e.g., 123/4A")
    village: str
    taluk: str
    district: str
    owner_name: str
    area: ParcelArea
    geometry: ParcelGeometry
    # Optional extra fields
    created_at: Optional[str] = None
    updated_at: Optional[str] = None

    model_config = {"json_schema_extra": {"example": {
        "parcel_id": "P001",
        "survey_number": "123/4A",
        "village": "Example Village",
        "taluk": "Example Taluk",
        "district": "Example District",
        "owner_name": "Example Owner",
        "area": {"value": 2.47, "unit": "acre"},
        "geometry": {
            "type": "Polygon",
            "coordinates": [[[77.5901, 15.3401], [77.5912, 15.3401], [77.5912, 15.3412], [77.5901, 15.3412], [77.5901, 15.3401]]]
        }
    }}}


class CadastralParcelResponse(CadastralParcel):
    id: Optional[str] = Field(default=None, description="MongoDB _id as string")
    # Allow extra fields from DB like _id
    model_config = {"extra": "allow"}


# ---- Validation sub-results ----

class SurveyNumberValidation(BaseModel):
    document: Optional[str] = Field(description="Original extracted survey number")
    normalized_document: Optional[str] = None
    database: Optional[str] = None
    normalized_database: Optional[str] = None
    status: str = Field(description="MATCH | MISMATCH | NOT_FOUND | REVIEW_REQUIRED")


class AreaValidation(BaseModel):
    document: Optional[float] = None
    document_unit: Optional[str] = None
    document_raw: Optional[str] = None
    cadastral: Optional[float] = None
    cadastral_unit: Optional[str] = None
    difference: Optional[float] = None
    difference_percentage: Optional[float] = None
    tolerance_percent: float
    status: str = Field(description="MATCH | MISMATCH | NOT_FOUND | REVIEW_REQUIRED | MISSING_DOCUMENT | MISSING_CADASTRAL")


class OwnerValidation(BaseModel):
    document: Optional[str] = None
    cadastral: Optional[str] = None
    normalized_document: Optional[str] = None
    normalized_cadastral: Optional[str] = None
    status: str = Field(description="EXACT_MATCH | NORMALIZED_MATCH | POSSIBLE_MATCH | MISMATCH | NOT_FOUND | MISSING")


class VillageValidation(BaseModel):
    document: Optional[str] = None
    cadastral: Optional[str] = None
    status: str
    taluk: Optional[Dict[str, Any]] = None
    district: Optional[Dict[str, Any]] = None


class SpatialValidation(BaseModel):
    status: str = Field(description="MATCH | MISMATCH | NOT_FOUND | REVIEW_REQUIRED | INSIDE | OUTSIDE | ERROR")
    parcel_found: bool = False
    location_inside_parcel: Optional[bool] = None
    parcel_id: Optional[str] = None
    method: Optional[str] = Field(default=None, description="$geoWithin | $geoIntersects | $near | python-fallback")
    details: Optional[str] = None


class GISValidationResult(BaseModel):
    document_id: Optional[str] = None
    survey_number: SurveyNumberValidation
    area: AreaValidation
    owner: OwnerValidation
    village: VillageValidation
    spatial: SpatialValidation
    overall_status: str = Field(description="MATCH | WARNING | MISMATCH | REVIEW_REQUIRED | NOT_FOUND")
    warnings: List[str] = Field(default_factory=list)
    elapsed_seconds: Optional[float] = None
    timestamp: Optional[str] = None
    cadastral_parcel: Optional[CadastralParcelResponse] = None

    model_config = {"json_schema_extra": {"example": {
        "survey_number": {"document": "123/4A", "database": "123/4A", "status": "MATCH"},
        "area": {"document": 2.5, "cadastral": 2.47, "difference": 0.03, "difference_percentage": 1.21, "status": "MATCH", "tolerance_percent": 5},
        "owner": {"document": "Example Owner", "cadastral": "Example Owner", "status": "EXACT_MATCH"},
        "spatial": {"status": "MATCH", "parcel_found": True, "location_inside_parcel": True},
        "overall_status": "MATCH"
    }}}


# ---- API Requests ----

class GISValidateRequest(BaseModel):
    survey_number: str = Field(description="Survey number to validate, e.g., 123/4A")
    latitude: float = Field(ge=-90, le=90, description="Latitude WGS84")
    longitude: float = Field(ge=-180, le=180, description="Longitude WGS84")
    document_id: Optional[str] = Field(default=None, description="Optional document_id to compare extracted vs cadastral")
    area_tolerance_percent: Optional[float] = Field(default=None, description="Override AREA_TOLERANCE_PERCENT")

    model_config = {"json_schema_extra": {"example": {
        "survey_number": "123/4A",
        "latitude": 15.3405,
        "longitude": 77.5906
    }}}


class GISValidateResponse(BaseModel):
    parcel_found: bool
    parcel_id: Optional[str] = None
    survey_number: Optional[str] = None
    survey_number_match: Optional[bool] = None
    location_inside_parcel: Optional[bool] = None
    geometry: Optional[ParcelGeometry] = None
    # Also include full validation if document_id provided
    validation: Optional[GISValidationResult] = None

    model_config = {"json_schema_extra": {"example": {
        "parcel_found": True,
        "parcel_id": "P001",
        "survey_number_match": True,
        "location_inside_parcel": True
    }}}


class ParcelQueryParams(BaseModel):
    village: Optional[str] = None
    taluk: Optional[str] = None
    district: Optional[str] = None
    owner: Optional[str] = None
    survey_number: Optional[str] = None
    limit: int = Field(default=50, ge=1, le=200)
    offset: int = Field(default=0, ge=0)
