from typing import List, Optional, Dict, Any

from pydantic import BaseModel, Field


class VariantScore(BaseModel):
    name: str = Field(description="Variant name: original, grayscale, contrast, light_denoise, adaptive_threshold, illumination")
    score: float = Field(ge=0, le=1, description="OCR suitability score")


class PagePreprocessResult(BaseModel):
    page: int
    selected_variant: str
    variants: List[VariantScore]
    quality: Dict[str, Any] = Field(description="ImageQualityAnalyzer output")
    profile: str = Field(description="PRINTED/HANDWRITTEN/MIXED/MAP/UNKNOWN")
    logs: List[str] = Field(default_factory=list)


class PreprocessResponse(BaseModel):
    document_id: str = Field(description="Source document ID")
    pages_processed: int = Field(description="Number of pages rendered")
    status: str = Field(description="completed | completed_with_errors | failed")
    processed_images: List[str] = Field(description="Relative storage paths for best variant (backwards compat)")
    original_images: List[str] = Field(description="Relative paths for original rendered pages")
    debug_images: List[str] = Field(default_factory=list, description="All debug variant paths")
    pages: List[PagePreprocessResult] = Field(default_factory=list, description="Per-page adaptive results")
    logs: List[str] = Field(default_factory=list, description="Per-step logs")
    errors: List[str] = Field(default_factory=list, description="Errors if any")
    elapsed_seconds: float = Field(description="Processing time in seconds")
    profile: str = Field(default="UNKNOWN", description="Preprocessing profile used")


class PreprocessStatusResponse(BaseModel):
    document_id: str
    status: str
    pages_processed: Optional[int] = None
    processed_images: Optional[List[str]] = None
    original_images: Optional[List[str]] = None
