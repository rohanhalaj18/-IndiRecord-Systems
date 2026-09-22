from typing import List, Optional

from pydantic import BaseModel, Field


class PreprocessResponse(BaseModel):
    document_id: str = Field(description="Source document ID")
    pages_processed: int = Field(description="Number of pages rendered")
    status: str = Field(description="completed | completed_with_errors | failed")
    processed_images: List[str] = Field(description="Relative storage paths for processed pages")
    original_images: List[str] = Field(description="Relative paths for original rendered pages")
    logs: List[str] = Field(default_factory=list, description="Per-step logs")
    errors: List[str] = Field(default_factory=list, description="Errors if any")
    elapsed_seconds: float = Field(description="Processing time in seconds")


class PreprocessStatusResponse(BaseModel):
    document_id: str
    status: str
    pages_processed: Optional[int] = None
    processed_images: Optional[List[str]] = None
    original_images: Optional[List[str]] = None
