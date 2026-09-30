import logging
from pathlib import Path

from fastapi import APIRouter, HTTPException, Query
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
    summary="Preprocess document (adaptive, non-destructive)",
    description="Adaptive: ANALYSIS → VARIANTS (original/grayscale/contrast/light_denoise/adaptive_threshold) → SCORING → BEST. Preserves original in uploads/, best in processed/, all variants in debug/. Conservative deskew/denoise, no forced binarization.",
)
async def preprocess(
    document_id: str,
    profile: str = Query(default="UNKNOWN", description="Preprocessing profile: PRINTED/HANDWRITTEN/MIXED/MAP/UNKNOWN"),
):
    # Validate profile
    profile = profile.upper()
    if profile not in ("PRINTED", "HANDWRITTEN", "MIXED", "MAP", "UNKNOWN"):
        raise HTTPException(status_code=400, detail="profile must be PRINTED/HANDWRITTEN/MIXED/MAP/UNKNOWN")
    logger.info("preprocess request for %s profile %s", document_id, profile)
    # Validate document exists first (404 if not)
    try:
        await document_service.get_document(document_id)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=404, detail=str(e))

    try:
        result = await preprocess_document(document_id, profile=profile)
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

    # Serve inline so browsers preview (iframe/img) instead of downloading.
    # FileResponse with `filename=` defaults to `attachment`, which forces
    # download and leaves the in-app preview blank.
    safe_filename = doc.original_filename.replace('"', "")
    inline_headers = {"Content-Disposition": f'inline; filename="{safe_filename}"'}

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
        return FileResponse(tmp.name, media_type=media_type, headers=inline_headers)

    if not abs_path.exists():
        raise HTTPException(status_code=404, detail="File not found on disk")

    return FileResponse(
        str(abs_path), media_type=media_type, headers=inline_headers
    )


@router.get(
    "/{document_id}/image/{variant}/{page}",
    summary="Serve rendered page image (original/processed or debug variant)",
    description="variant: original | processed | grayscale | contrast | light_denoise | adaptive_threshold | illumination | debug, page: 1-indexed",
)
async def get_page_image(document_id: str, variant: str, page: int):
    allowed = {"original", "processed", "grayscale", "contrast", "light_denoise", "adaptive_threshold", "illumination", "sauvola", "shadow_removed", "histogram_stretch", "faded_enhance"}
    # Also allow debug prefix
    if variant.startswith("debug_"):
        variant = variant[6:]
    if variant not in allowed:
        raise HTTPException(status_code=400, detail=f"variant must be one of {', '.join(sorted(allowed))}")
    if page < 1 or page > 100:
        raise HTTPException(status_code=400, detail="page out of range")

    # Validate document exists
    await document_service.get_document(document_id)

    storage = get_storage()
    # Check in order: debug/variant, processed/variant, processed/original
    candidates = []
    if variant == "original":
        candidates.append(f"processed/{document_id}/page_{page:03d}_original.png")
        candidates.append(f"debug/{document_id}/page_{page:03d}_original.png")
    elif variant == "processed":
        candidates.append(f"processed/{document_id}/page_{page:03d}_processed.png")
        candidates.append(f"debug/{document_id}/page_{page:03d}_processed.png")
    else:
        candidates.append(f"debug/{document_id}/page_{page:03d}_{variant}.png")
        candidates.append(f"processed/{document_id}/page_{page:03d}_{variant}.png")

    found = None
    for rel in candidates:
        try:
            abs_path = storage._full(rel)  # type: ignore
            if abs_path.exists():
                found = abs_path
                break
        except Exception:
            continue

    if not found:
        # Fallback: try debug folder
        rel_debug = f"debug/{document_id}/page_{page:03d}_{variant}.png"
        try:
            abs_path = storage._full(rel_debug)  # type: ignore
            if abs_path.exists():
                found = abs_path
        except Exception:
            pass

    if not found:
        raise HTTPException(
            status_code=404,
            detail=f"{variant} image for page {page} not found. Run preprocess first. Tried {candidates}",
        )

    return FileResponse(str(found), media_type="image/png")


@router.get(
    "/{document_id}/preprocess/debug",
    summary="Preprocessing debug - all variants with scores",
)
async def get_preprocess_debug(document_id: str):
    """Return debug info: quality, variants, scores, best selection."""
    doc = await document_service.get_document(document_id)
    from app.services.document_service import _IN_MEMORY_STORE, _mongo_available
    from app.core.database import get_mongo_db

    meta = _IN_MEMORY_STORE.get(document_id, {})
    # Try mongo
    if await _mongo_available() and not meta.get("preprocess_pages"):
        try:
            db = get_mongo_db()
            m = await db["documents"].find_one({"id": document_id}, {"preprocess_pages": 1, "pages_processed": 1, "preprocess_logs": 1})
            if m and "preprocess_pages" in m:
                meta = m
        except Exception:
            pass

    pages = meta.get("preprocess_pages") or meta.get("pages") or []
    if not pages:
        raise HTTPException(status_code=404, detail="No preprocess debug found. Run POST /preprocess first.")

    storage = get_storage()
    # List debug files
    debug_base = storage._full(f"debug/{document_id}")  # type: ignore
    files = []
    if debug_base.exists():
        for p in sorted(debug_base.glob("*.png")):
            files.append(f"debug/{document_id}/{p.name}")

    return {
        "document_id": document_id,
        "pages": pages,
        "files": files,
        "file_type": doc.file_type,
    }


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
