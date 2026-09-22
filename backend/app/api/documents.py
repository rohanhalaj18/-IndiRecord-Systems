import logging
from typing import Optional

from fastapi import APIRouter, Depends, File, Header, HTTPException, UploadFile

from app.schemas.document import DocumentListResponse, DocumentResponse
from app.services import document_service

logger = logging.getLogger("land_record.api.documents")

router = APIRouter()


def get_created_by(x_user: Optional[str] = Header(default=None, alias="X-User")) -> str:
    return x_user or "anonymous"


@router.post(
    "/upload",
    response_model=DocumentResponse,
    status_code=201,
    summary="Upload land-record document",
    description="Accepts PDF, JPG, JPEG, PNG, TIFF up to configured max size. Validates MIME, extension and size, stores locally with unique name.",
)
async def upload_document(
    file: UploadFile = File(..., description="Land record file"),
    created_by: str = Depends(get_created_by),
):
    if not file.filename:
        raise HTTPException(status_code=400, detail="Filename is required")
    logger.info("upload request: filename=%s content_type=%s by=%s", file.filename, file.content_type, created_by)
    return await document_service.create_document(file, created_by=created_by)


@router.get(
    "",
    response_model=DocumentListResponse,
    summary="List documents",
    description="Returns all uploaded document metadata sorted by upload date desc.",
)
async def list_documents():
    items = await document_service.list_documents()
    return DocumentListResponse(items=items, total=len(items))


@router.get(
    "/{document_id}",
    response_model=DocumentResponse,
    summary="Get document metadata",
)
async def get_document(document_id: str):
    return await document_service.get_document(document_id)


@router.delete(
    "/{document_id}",
    status_code=204,
    summary="Delete document",
    description="Deletes both file and metadata. Idempotent — returns 204 if deleted, 404 if not found.",
)
async def delete_document(document_id: str):
    await document_service.delete_document(document_id)
    return None
