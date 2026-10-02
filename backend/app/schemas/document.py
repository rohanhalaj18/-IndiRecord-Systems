from datetime import datetime
from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field


class DocumentStatus(str, Enum):
    UPLOADED = "UPLOADED"
    PROCESSING = "PROCESSING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    REVIEW_REQUIRED = "REVIEW_REQUIRED"
    CERTIFIED = "CERTIFIED"
    REJECTED = "REJECTED"
    UNDER_REVIEW = "UNDER_REVIEW"


class DocumentResponse(BaseModel):
    id: str = Field(description="Unique document identifier")
    filename: str = Field(description="Storage filename (unique)")
    original_filename: str = Field(description="Original sanitized filename")
    file_type: str = Field(description="File extension including dot, e.g. .pdf")
    file_size: int = Field(description="File size in bytes")
    storage_path: str = Field(description="Relative storage path, e.g. uploads/<uuid>.pdf")
    uploaded_at: datetime = Field(description="Upload timestamp UTC")
    status: DocumentStatus = Field(description="Processing status")
    created_by: str = Field(description="Uploader identifier")

    model_config = {"from_attributes": True}


class DocumentListResponse(BaseModel):
    items: list[DocumentResponse]
    total: int


class ErrorResponse(BaseModel):
    detail: str
    code: Optional[str] = None
