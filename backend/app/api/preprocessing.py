import logging
from pathlib import Path

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse

from app.schemas.preprocessing import PreprocessResponse
from app.services.preprocessing.pipeline import preprocess_document
from app.services import document_service
from app.utils.storage import get_storage

logger = logging.getLogger("land_record.api.preprocessing")

router = APIRouter()


@router.post(
    "/{document_id}/preprocess",
    response_model=PreprocessResponse,
    summary="Preprocess document",
    description="Runs PDF→images → orientation → deskew → denoise → CLAHE → binarize. Preserves original, saves processed under data/processed/{id}/.",
)
async def preprocess(document_id: str):
    logger.info("preprocess request for %s", document_id)
    # Validate document exists first (404 if not)
    try:
        await document_service.get_document(document_id)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=404, detail=str(e))

    try:
        result = await preprocess_document(document_id)
        return PreprocessResponse(**result)
    except HTTPException:
        raise
    except Exception as e:
        logger.exception("preprocess failed for %s", document_id)
        raise HTTPException(status_code=500, detail=f"Preprocessing failed: {e}")


@router.get(
    "/{document_id}/file",
    summary="Download original uploaded file",
)
async def get_original_file(document_id: str):
    doc = await document_service.get_document(document_id)
    storage = get_storage()
    try:
        data = storage.get(doc.storage_path)
    except Exception as e:
        raise HTTPException(status_code=404, detail=f"File not found: {e}")

    # Determine media type from extension
    mime_map = {
        ".pdf": "application/pdf",
        ".png": "image/png",
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".tiff": "image/tiff",
        ".tif": "image/tiff",
    }
    media_type = mime_map.get(doc.file_type, "application/octet-stream")

    # Need to return FileResponse; storage path is absolute via LocalStorage
    storage_impl = get_storage()
    # Access private _full to get absolute path for FileResponse
    try:
        abs_path = storage_impl._full(doc.storage_path)  # type: ignore
    except Exception:
        # Fallback to temp file
        from tempfile import NamedTemporaryFile
        import os

        tmp = NamedTemporaryFile(delete=False, suffix=doc.file_type)
        tmp.write(data)
        tmp.close()
        return FileResponse(tmp.name, media_type=media_type, filename=doc.original_filename)

    if not abs_path.exists():
        raise HTTPException(status_code=404, detail="File not found on disk")

    return FileResponse(
        str(abs_path), media_type=media_type, filename=doc.original_filename
    )


@router.get(
    "/{document_id}/image/{variant}/{page}",
    summary="Serve processed/original rendered page image",
    description="variant: original | processed, page: 1-indexed",
)
async def get_page_image(document_id: str, variant: str, page: int):
    if variant not in ("original", "processed"):
        raise HTTPException(status_code=400, detail="variant must be original or processed")
    if page < 1 or page > 100:
        raise HTTPException(status_code=400, detail="page out of range")

    # Validate document exists
    await document_service.get_document(document_id)

    storage = get_storage()
    rel = f"processed/{document_id}/page_{page:03d}_{variant}.png"
    try:
        abs_path = storage._full(rel)  # type: ignore
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

    if not abs_path.exists():
        raise HTTPException(
            status_code=404,
            detail=f"{variant} image for page {page} not found. Run preprocess first.",
        )

    return FileResponse(str(abs_path), media_type="image/png")


@router.get(
    "/{document_id}/images",
    summary="List available processed/original images",
)
async def list_images(document_id: str):
    doc = await document_service.get_document(document_id)
    storage = get_storage()
    # Try to list from filesystem
    # We know patterns: processed/{id}/page_*_original.png and _processed.png
    # Also check stored metadata for processed_images if available
    from app.services.document_service import _IN_MEMORY_STORE
    from app.core.database import get_mongo_db
    from app.services.document_service import _mongo_available

    # Try to get from Mongo/in-memory metadata
    meta = None
    if await _mongo_available():
        try:
            db = get_mongo_db()
            meta = await db["documents"].find_one({"id": document_id}, {"processed_images": 1, "original_images": 1, "pages_processed": 1})
            if meta and "_id" in meta:
                meta.pop("_id")
        except Exception:
            pass
    if not meta:
        meta = _IN_MEMORY_STORE.get(document_id, {})

    # Also scan filesystem for safety
    base = storage._full(f"processed/{document_id}")  # type: ignore
    files = []
    if base.exists():
        for p in sorted(base.glob("*.png")):
            rel = f"processed/{document_id}/{p.name}"
            files.append(rel)

    return {
        "document_id": document_id,
        "pages_processed": meta.get("pages_processed"),
        "processed_images": meta.get("processed_images", []),
        "original_images": meta.get("original_images", []),
        "files_on_disk": files,
        "file_type": doc.file_type,
        "storage_path": doc.storage_path,
    }
