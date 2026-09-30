"""Pipeline Orchestrator — auto chain: PREPROCESS → SARVAM OCR → GEMINI EXTRACTION.

Streaming per-page: as soon as page N preprocess finishes, its OCR starts immediately
while page N+1 still preprocessing. Frontend polls pipeline_status.pages for per-page tracking.

Fallback: single-page or whole-PDF mode kept if streaming disabled.

Persists pipeline_status in documents + pipeline_jobs collection.
Never discards raw OCR. Idempotent unless force=true.

Usage:
  POST /api/documents/{id}/pipeline -> BackgroundTasks.add_task(run_full_pipeline, id)
  GET  /api/documents/{id}/pipeline/status -> get_pipeline_status(id)
"""

import asyncio
import datetime
import logging
import time
import uuid
from typing import Any, Dict, List, Optional

from app.core.config import settings

logger = logging.getLogger("land_record.pipeline.orchestrator")

# In-memory tracker for live progress when Mongo lagging
_PIPELINE_IN_MEMORY: Dict[str, Dict[str, Any]] = {}


def _now_iso() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def _new_pipeline_status(document_id: str) -> Dict[str, Any]:
    return {
        "document_id": document_id,
        "job_id": uuid.uuid4().hex[:12],
        "overall_status": "queued",  # queued|running|completed|failed|partial
        "stage": "queued",  # queued|preprocess|ocr|extract|completed|failed
        "stages": {
            "preprocess": {"status": "pending", "elapsed_seconds": 0, "error": None, "started_at": None},
            "ocr": {"status": "pending", "elapsed_seconds": 0, "error": None, "started_at": None},
            "extract": {"status": "pending", "elapsed_seconds": 0, "error": None, "started_at": None},
        },
        "pages": [],  # per-page tracking: [{page, preprocess:{status}, ocr:{}, extract:{}, elapsed}]
        "pages_processed": 0,
        "created_at": _now_iso(),
        "updated_at": _now_iso(),
        "auto": True,
    }


async def _persist_status(document_id: str, patch: Dict[str, Any]) -> None:
    """Patch pipeline_status in memory + Mongo documents + pipeline_jobs."""
    cur = _PIPELINE_IN_MEMORY.get(document_id) or _new_pipeline_status(document_id)
    # deep merge stages
    if "stages" in patch:
        for k, v in patch["stages"].items():
            if k in cur["stages"]:
                cur["stages"][k].update(v)
            else:
                cur["stages"][k] = v
        patch = {k: v for k, v in patch.items() if k != "stages"}
    # pages replace if provided
    if "pages" in patch:
        cur["pages"] = patch["pages"]
        patch = {k: v for k, v in patch.items() if k != "pages"}
    cur.update(patch)
    cur["updated_at"] = _now_iso()
    _PIPELINE_IN_MEMORY[document_id] = cur

    # Persist to Mongo documents.pipeline_status + pipeline_jobs
    try:
        from app.services.document_service import _IN_MEMORY_STORE, _mongo_available
        from app.core.database import get_mongo_db

        if document_id in _IN_MEMORY_STORE:
            _IN_MEMORY_STORE[document_id]["pipeline_status"] = cur
            if cur.get("overall_status") == "completed":
                _IN_MEMORY_STORE[document_id]["status"] = "COMPLETED"
            elif cur.get("overall_status") in ("running", "queued"):
                _IN_MEMORY_STORE[document_id]["status"] = "PROCESSING"

        if await _mongo_available():
            try:
                db = get_mongo_db()
                await db["documents"].update_one(
                    {"id": document_id},
                    {"$set": {"pipeline_status": cur, "pipeline_updated_at": cur["updated_at"]}},
                )
                await db["pipeline_jobs"].update_one(
                    {"document_id": document_id},
                    {"$set": cur, "updated_at": cur["updated_at"]},
                    upsert=True,
                )
            except Exception as e:
                logger.debug("mongo pipeline persist failed %s: %s", document_id, e)
    except Exception as e:
        logger.debug("persist_status failed %s: %s", document_id, e)


async def get_pipeline_status(document_id: str, raise_if_missing: bool = False) -> Optional[Dict[str, Any]]:
    """Retrieve pipeline status (memory -> mongo -> 404)."""
    if document_id in _PIPELINE_IN_MEMORY:
        return _PIPELINE_IN_MEMORY[document_id]

    try:
        from app.services.document_service import _IN_MEMORY_STORE, _mongo_available
        from app.core.database import get_mongo_db

        if document_id in _IN_MEMORY_STORE and "pipeline_status" in _IN_MEMORY_STORE[document_id]:
            cur = _IN_MEMORY_STORE[document_id]["pipeline_status"]
            _PIPELINE_IN_MEMORY[document_id] = cur
            return cur

        if await _mongo_available():
            try:
                db = get_mongo_db()
                doc = await db["pipeline_jobs"].find_one({"document_id": document_id})
                if doc:
                    doc.pop("_id", None)
                    _PIPELINE_IN_MEMORY[document_id] = doc
                    return doc
                m = await db["documents"].find_one({"id": document_id}, {"pipeline_status": 1})
                if m and "pipeline_status" in m:
                    cur = m["pipeline_status"]
                    _PIPELINE_IN_MEMORY[document_id] = cur
                    return cur
            except Exception as e:
                logger.debug("mongo get_pipeline_status failed %s: %s", document_id, e)
    except Exception as e:
        logger.debug("get_pipeline_status error %s: %s", document_id, e)

    if raise_if_missing:
        from fastapi import HTTPException

        raise HTTPException(status_code=404, detail=f"Pipeline status not found for {document_id}. Run POST /api/documents/{document_id}/pipeline first.")
    return None


# ---- helpers for streaming ----

def _ensure_pages_status(total: int) -> List[Dict[str, Any]]:
    return [
        {
            "page": i + 1,
            "preprocess": {"status": "pending", "elapsed_seconds": 0, "error": None, "started_at": None},
            "ocr": {"status": "pending", "elapsed_seconds": 0, "error": None, "started_at": None},
            "extract": {"status": "pending", "elapsed_seconds": 0, "error": None, "started_at": None},
            "blocks": 0,
        }
        for i in range(total)
    ]


async def _save_page_images(document_id: str, page_num: int, result: Dict[str, Any], storage) -> Dict[str, Any]:
    """Save per-page images as adaptive_pipeline does; returns paths and variant info."""
    import cv2

    # save original (rendered)
    rel_original = f"processed/{document_id}/page_{page_num:03d}_original.png"
    rel_debug_original = f"debug/{document_id}/page_{page_num:03d}_original.png"
    for rel in [rel_original, rel_debug_original]:
        ok, buf = cv2.imencode(".png", result["original"])
        if ok:
            storage.save(buf.tobytes(), rel)

    # best
    rel_best = f"processed/{document_id}/page_{page_num:03d}_processed.png"
    ok, buf = cv2.imencode(".png", result["best_image"])
    if ok:
        storage.save(buf.tobytes(), rel_best)
        rel_best_debug = f"debug/{document_id}/page_{page_num:03d}_{result['best_variant']}.png"
        storage.save(buf.tobytes(), rel_best_debug)

    debug_paths = []
    for vname, vimg in result["variants"].items():
        rel_v = f"debug/{document_id}/page_{page_num:03d}_{vname}.png"
        try:
            ok, buf = cv2.imencode(".png", vimg)
            if ok:
                storage.save(buf.tobytes(), rel_v)
                debug_paths.append(rel_v)
        except Exception as e:
            logger.warning("save variant %s page %d failed: %s", vname, page_num, e)

    variant_list = [{"name": k, "score": round(float(v), 3)} for k, v in result["scores"].items()]
    return {
        "rel_original": rel_original,
        "rel_best": rel_best,
        "debug_paths": debug_paths,
        "variant_list": sorted(variant_list, key=lambda x: x["score"], reverse=True),
    }


async def _persist_ocr_result(document_id: str, ocr_result: Dict[str, Any]) -> None:
    """Persist ocr_result to ocr_results + documents like sarvam_pipeline does."""
    import datetime

    ts = datetime.datetime.now(datetime.timezone.utc)
    try:
        from app.services.document_service import _IN_MEMORY_STORE, _mongo_available
        from app.core.database import get_mongo_db

        if document_id in _IN_MEMORY_STORE:
            _IN_MEMORY_STORE[document_id]["ocr_result"] = ocr_result
            _IN_MEMORY_STORE[document_id]["ocr_at"] = ts
            _IN_MEMORY_STORE[document_id]["status"] = "COMPLETED"
        else:
            _IN_MEMORY_STORE[document_id] = {"ocr_result": ocr_result, "ocr_at": ts}

        if await _mongo_available():
            try:
                db = get_mongo_db()
                await db["ocr_results"].update_one(
                    {"document_id": document_id},
                    {"$set": {**ocr_result, "updated_at": ts}},
                    upsert=True,
                )
                await db["documents"].update_one(
                    {"id": document_id},
                    {"$set": {"ocr_result": ocr_result, "ocr_at": ts, "status": "COMPLETED"}},
                )
            except Exception as e:
                logger.debug("mongo ocr persist failed: %s", e)
    except Exception as e:
        logger.warning("persist ocr failed: %s", e)


async def _run_streaming_pipeline(document_id: str, profile: str, force: bool) -> Dict[str, Any]:
    """Streaming per-page pipeline: preprocess and OCR overlapped."""
    import cv2
    import numpy as np

    from app.services import document_service
    from app.utils.storage import get_storage
    from app.services.preprocessing.pdf_renderer import pdf_bytes_to_images
    from app.services.preprocessing.adaptive_pipeline import adaptive_preprocess_single_image
    from app.services.ocr.sarvam_service import sarvam_provider

    start_all = time.time()
    storage = get_storage()

    # Load document bytes
    doc = await document_service.get_document(document_id)
    raw = storage.get(doc.storage_path)
    is_pdf = doc.file_type == ".pdf" or raw[:4] == b"%PDF"
    if is_pdf:
        images = pdf_bytes_to_images(raw, dpi=settings.preprocess_dpi)
    else:
        from app.services.preprocessing.pipeline import _load_image_from_bytes

        images = [_load_image_from_bytes(raw)]

    total_pages = len(images)
    max_workers = max(1, int(getattr(settings, "preprocess_max_workers", 4)))

    # Init per-page status
    pages_status = _ensure_pages_status(total_pages)
    await _persist_status(
        document_id,
        {
            "pages": pages_status,
            "pages_processed": total_pages,
            "overall_status": "running",
            "stage": "preprocess",
            "stages": {"preprocess": {"status": "running", "started_at": _now_iso()}},
        },
    )

    # If single page, fallback to simple path but still streaming loop works
    raw_by_page: List[Optional[Dict[str, Any]]] = [None] * total_pages
    preprocess_results: List[Optional[Dict[str, Any]]] = [None] * total_pages
    all_original_paths: List[str] = []
    all_best_paths: List[str] = []
    all_debug_paths: List[str] = []
    overall_logs: List[str] = []
    pages_meta_for_doc: List[Dict[str, Any]] = []

    sem = asyncio.Semaphore(max_workers)
    # Streaming: each page preprocess (CPU, limited by sem) then immediately OCR (network, parallel),
    # overlapping with next pages' preprocess — reduces wall time vs sequential.
    tasks = []
    for i in range(total_pages):
        # limit concurrent preprocess via sem inside process_one — we will create new wrapper
        async def wrapper(idx=i):
            # preprocess under sem
            async with sem:
                # Run preprocess part only
                page_num = idx + 1
                img = images[idx]
                pages_status[idx]["preprocess"]["status"] = "running"
                pages_status[idx]["preprocess"]["started_at"] = _now_iso()
                await _persist_status(document_id, {"pages": pages_status})
                t0 = time.time()
                try:
                    result = await asyncio.to_thread(adaptive_preprocess_single_image, img, page_num, profile)
                    pages_status[idx]["preprocess"]["status"] = "completed"
                except Exception as e:
                    logger.error("page %d preprocess failed: %s", page_num, e, exc_info=True)
                    result = {
                        "original": img,
                        "quality": {},
                        "variants": {"original": img},
                        "scores": {"original": 0.5},
                        "best_variant": "original",
                        "best_image": img,
                        "logs": [f"error {e}"],
                        "profile": profile,
                    }
                    pages_status[idx]["preprocess"]["status"] = "failed"
                    pages_status[idx]["preprocess"]["error"] = str(e)
                pages_status[idx]["preprocess"]["elapsed_seconds"] = round(time.time() - t0, 2)
                try:
                    saved = await _save_page_images(document_id, page_num, result, storage)
                    all_original_paths.append(saved["rel_original"])
                    all_best_paths.append(saved["rel_best"])
                    all_debug_paths.extend(saved["debug_paths"])
                    preprocess_results[idx] = result
                    pages_meta_for_doc.append(
                        {
                            "page": page_num,
                            "selected_variant": result["best_variant"],
                            "variants": saved["variant_list"],
                            "quality": result["quality"],
                            "profile": result.get("profile", profile),
                            "logs": result["logs"][-6:],
                        }
                    )
                    overall_logs.extend([f"page {page_num}: {m}" for m in result["logs"]])
                except Exception as e:
                    logger.error("save page %d failed: %s", page_num, e, exc_info=True)
                    pages_status[idx]["preprocess"]["status"] = "failed"
                    pages_status[idx]["preprocess"]["error"] = str(e)
                await _persist_status(document_id, {"pages": pages_status})
                # Now OCR without sem (network I/O, allow parallel)
                pages_status[idx]["ocr"]["status"] = "running"
                pages_status[idx]["ocr"]["started_at"] = _now_iso()
                await _persist_status(document_id, {"pages": pages_status, "stage": "ocr", "stages": {"ocr": {"status": "running", "started_at": _now_iso()}}})
                t_ocr = time.time()
                try:
                    ok, buf = cv2.imencode(".png", result["best_image"])
                    if not ok:
                        raise ValueError("Failed encode")
                    raw = await sarvam_provider.parse_document(buf.tobytes(), "image/png")
                    raw_by_page[idx] = raw
                    try:
                        tmp_pages = raw.get("pages") or []
                        if not tmp_pages and "documents" in raw:
                            tmp_pages = raw.get("documents", [{}])[0].get("pages", [])
                        blocks_cnt = sum(len(p.get("blocks", [])) for p in tmp_pages) if tmp_pages else 0
                    except Exception:
                        blocks_cnt = 0
                    pages_status[idx]["blocks"] = blocks_cnt
                    pages_status[idx]["ocr"]["status"] = "completed"
                except Exception as e:
                    logger.exception("page %d OCR failed: %s", page_num, e)
                    pages_status[idx]["ocr"]["status"] = "failed"
                    pages_status[idx]["ocr"]["error"] = str(e)
                    raw_by_page[idx] = {
                        "status": "error",
                        "error": str(e),
                        "pages": [{"page_number": page_num, "blocks": [{"text": "", "bbox": [0, 0, 100, 20], "confidence": 0.0, "block_id": f"block_{page_num}_0"}]}],
                    }
                pages_status[idx]["ocr"]["elapsed_seconds"] = round(time.time() - t_ocr, 2)
                await _persist_status(document_id, {"pages": pages_status})
        tasks.append(wrapper(i))

    await asyncio.gather(*tasks)

    # After all pages done, merge raws
    # Merge logic like sarvam_pipeline: if single, use it else merge pages arrays
    # raw_by_page now contains per-page raw dicts
    merged_pages: List[Dict[str, Any]] = []
    merged_parts: List[Dict[str, Any]] = []
    for idx, raw in enumerate(raw_by_page):
        if raw is None:
            continue
        merged_parts.append(raw)
        # Extract pages from raw (supports mock and real)
        pages = []
        if "pages" in raw:
            pages = raw.get("pages", [])
        elif "documents" in raw:
            for doc in raw.get("documents", []):
                for pg in doc.get("pages", []):
                    # Normalize page_num to actual page idx
                    pnum = pg.get("page_num") or pg.get("page_number") or (idx + 1)
                    # Ensure blocks have correct page
                    pages.append({"page_number": int(pnum), "blocks": pg.get("blocks", [])})
            # If already extracted via documents path, skip other handling
            if pages:
                merged_pages.extend(pages)
                continue
        elif "data" in raw and isinstance(raw["data"], dict) and "pages" in raw["data"]:
            pages = raw["data"]["pages"]
        for pg in pages:
            if "page_number" not in pg and "page_num" not in pg:
                pg["page_number"] = idx + 1
            # Ensure page_number is int and consistent
            if "page_num" in pg and "page_number" not in pg:
                pg["page_number"] = pg.pop("page_num")
            merged_pages.append(pg)

    # Sort by page_number to keep order
    merged_pages.sort(key=lambda x: x.get("page_number", 0))
    merged_raw: Dict[str, Any]
    if len(merged_parts) == 1:
        merged_raw = merged_parts[0]
        # Ensure merged_raw has correct pages (if per-page, need merged_pages)
        if len(merged_pages) != len(merged_raw.get("pages", [])):
            merged_raw = {
                "request_id": merged_parts[0].get("request_id", "merged"),
                "status": "success",
                "pages": merged_pages,
                "_merged": True,
                "_parts": merged_parts,
            }
    else:
        merged_raw = {
            "request_id": merged_parts[0].get("request_id", "merged") if merged_parts else "merged",
            "status": "success",
            "pages": merged_pages,
            "_merged": True,
            "_parts": merged_parts,
        }

    elapsed_preprocess_ocr = round(time.time() - start_all, 2)

    # Build OCR result via provider
    ocr_result = sarvam_provider.build_ocr_result(document_id, merged_raw, elapsed_seconds=elapsed_preprocess_ocr)
    ocr_result["provider"] = "sarvam"
    ocr_result["mime_type"] = "image/png"

    # Persist OCR
    await _persist_ocr_result(document_id, ocr_result)

    # Update stages: preprocess + ocr completed
    await _persist_status(
        document_id,
        {
            "stages": {
                "preprocess": {"status": "completed", "elapsed_seconds": elapsed_preprocess_ocr, "error": None},
                "ocr": {"status": "completed", "elapsed_seconds": 0, "error": None},  # per-page already tracked
            },
            "pages": pages_status,
        },
    )

    # Persist preprocess meta to documents (like adaptive pipeline does)
    try:
        from app.services.document_service import _IN_MEMORY_STORE, _mongo_available
        from app.core.database import get_mongo_db

        # Sort pages_meta_for_doc by page
        pages_meta_for_doc.sort(key=lambda x: x["page"])
        update_fields = {
            "preprocess_status": "completed",
            "pages_processed": total_pages,
            "processed_images": sorted(all_best_paths),
            "original_images": sorted(all_original_paths),
            "debug_images": sorted(all_debug_paths),
            "preprocess_pages": pages_meta_for_doc,
            "preprocess_logs": overall_logs,
            "status": "PROCESSING",
        }
        if document_id in _IN_MEMORY_STORE:
            _IN_MEMORY_STORE[document_id].update(update_fields)
        if await _mongo_available():
            try:
                db = get_mongo_db()
                await db["documents"].update_one({"id": document_id}, {"$set": update_fields})
            except Exception as e:
                logger.debug("mongo update preprocess streaming failed: %s", e)
    except Exception as e:
        logger.warning("persist preprocess streaming failed: %s", e)

    # ---- GEMINI EXTRACTION (whole doc) — mark per-page extract as running ----
    for p in pages_status:
        p["extract"]["status"] = "running"
        p["extract"]["started_at"] = _now_iso()
    await _persist_status(
        document_id,
        {"pages": pages_status, "stage": "extract", "stages": {"extract": {"status": "running", "started_at": _now_iso()}}},
    )
    t_extract = time.time()
    try:
        from app.services.gemini.extraction_service import extract_with_gemini

        extract_result = await extract_with_gemini(document_id, force=force)
        elapsed = round(time.time() - t_extract, 2)
        for p in pages_status:
            p["extract"]["status"] = "completed"
            p["extract"]["elapsed_seconds"] = elapsed
        await _persist_status(
            document_id,
            {
                "overall_status": "completed",
                "stage": "completed",
                "stages": {"extract": {"status": "completed", "elapsed_seconds": elapsed, "error": None}},
                "pages": pages_status,
                "elapsed_seconds": round(time.time() - start_all, 2),
            },
        )
        logger.info("streaming pipeline %s done total %.2fs", document_id, time.time() - start_all)
    except Exception as e:
        elapsed = round(time.time() - t_extract, 2)
        err = str(e)
        logger.exception("streaming pipeline %s extract failed: %s", document_id, e)
        for p in pages_status:
            p["extract"]["status"] = "failed"
            p["extract"]["error"] = err
            p["extract"]["elapsed_seconds"] = elapsed
        await _persist_status(
            document_id,
            {
                "overall_status": "partial",
                "stage": "extract",
                "stages": {"extract": {"status": "failed", "elapsed_seconds": elapsed, "error": err}},
                "pages": pages_status,
                "error": err,
            },
        )
    return await get_pipeline_status(document_id)  # type: ignore


async def run_full_pipeline(
    document_id: str,
    profile: str = "UNKNOWN",
    force: bool = False,
    auto: bool = True,
) -> Dict[str, Any]:
    """Entry point — decides streaming vs legacy whole-doc."""
    from fastapi import HTTPException
    from app.services import document_service

    start_all = time.time()
    try:
        await document_service.get_document(document_id)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=404, detail=str(e))

    # Idempotency: if not force and extraction exists -> short-circuit
    if not force:
        try:
            from app.services.gemini.extraction_service import get_extraction_result

            cached = await get_extraction_result(document_id, raise_if_missing=False)
            if cached:
                logger.info("pipeline %s already completed, returning cached", document_id)
                cur = await get_pipeline_status(document_id)
                if cur and cur.get("overall_status") == "completed":
                    return cur
                completed = _new_pipeline_status(document_id)
                completed.update(
                    {
                        "overall_status": "completed",
                        "stage": "completed",
                        "auto": auto,
                        "stages": {
                            "preprocess": {"status": "completed", "elapsed_seconds": 0, "error": None, "started_at": None},
                            "ocr": {"status": "completed", "elapsed_seconds": 0, "error": None, "started_at": None},
                            "extract": {"status": "completed", "elapsed_seconds": 0, "error": None, "started_at": None},
                        },
                    }
                )
                await _persist_status(document_id, completed)
                return completed
        except Exception:
            pass

    # Decide streaming: if multi-page or per-page flag enabled
    should_stream = False
    try:
        # Peek pages count without heavy processing — load bytes and count via pdf header or render
        from app.utils.storage import get_storage
        from app.services.preprocessing.pdf_renderer import is_pdf_bytes

        doc = await document_service.get_document(document_id)
        storage = get_storage()
        raw = storage.get(doc.storage_path)
        is_pdf = doc.file_type == ".pdf" or is_pdf_bytes(raw)
        if is_pdf:
            # Quick estimate via PDF header (avoid full render if single page?)
            # Use pdf_bytes_to_images only to count — but that's heavy for 10 pages at 300dpi
            # Instead estimate via bytes count / or try fast count
            try:
                txt = raw[:50000].decode(errors="ignore")
                est = txt.count("/Type /Page")
                # But if we need accurate, we will still render in streaming
                should_stream = (est > 1) or settings.sarvam_per_page_parallel
            except Exception:
                should_stream = settings.sarvam_per_page_parallel
            # If we can't estimate, assume streaming for PDFs with >1 page expected
            if est == 1 and not settings.sarvam_per_page_parallel:
                # Single page PDF — no need streaming
                should_stream = False
            elif est > 1:
                should_stream = True
        else:
            # Image single page — no streaming
            should_stream = False
        # Force streaming if flag enabled
        if settings.sarvam_per_page_parallel:
            should_stream = True
        # For this iteration, user explicitly wants page parallelism — enable for multi-page
        # So we treat any PDF with >1 page as streaming (matches user 10-page example)
        if is_pdf:
            # Use actual render to be safe? We already estimated, but ensure streaming for 10-page case
            # The 241s case had 10 pages, so should_stream True
            pass
    except Exception as e:
        logger.debug("streaming decision failed %s: %s", document_id, e)
        should_stream = settings.sarvam_per_page_parallel

    # If streaming disabled or single page, fallback to legacy whole-doc
    if not should_stream:
        return await _run_legacy_pipeline(document_id, profile, force, auto)

    # Streaming path
    init = _new_pipeline_status(document_id)
    init.update({"overall_status": "running", "stage": "preprocess", "auto": auto})
    await _persist_status(document_id, init)
    try:
        return await _run_streaming_pipeline(document_id, profile, force)
    except Exception as e:
        logger.exception("streaming pipeline failed for %s, falling back to legacy: %s", document_id, e)
        # Fallback to legacy if streaming crashes
        return await _run_legacy_pipeline(document_id, profile, force, auto)


async def _run_legacy_pipeline(document_id: str, profile: str, force: bool, auto: bool) -> Dict[str, Any]:
    """Legacy whole-document pipeline (kept for single-page / fallback)."""
    import time

    start_all = time.time()
    init = await get_pipeline_status(document_id)
    if not init or init.get("overall_status") not in ("running", "queued"):
        init = _new_pipeline_status(document_id)
        init.update({"overall_status": "running", "stage": "preprocess", "auto": auto})
        await _persist_status(document_id, init)

    t0 = time.time()
    await _persist_status(document_id, {"stage": "preprocess", "stages": {"preprocess": {"status": "running", "started_at": _now_iso()}}})
    try:
        from app.services.preprocessing.pipeline import preprocess_document
        from app.services.document_service import _IN_MEMORY_STORE

        already_done = False
        if not force:
            try:
                meta = _IN_MEMORY_STORE.get(document_id, {})
                if meta.get("pages_processed"):
                    already_done = True
            except Exception:
                pass
        if already_done:
            logger.info("pipeline %s preprocess already done, skipping", document_id)
            await _persist_status(
                document_id,
                {"stages": {"preprocess": {"status": "completed", "elapsed_seconds": round(time.time() - t0, 2)}}},
            )
        else:
            result = await preprocess_document(document_id, profile=profile)
            elapsed = round(time.time() - t0, 2)
            await _persist_status(
                document_id,
                {"stages": {"preprocess": {"status": "completed", "elapsed_seconds": elapsed, "error": None}}},
            )
            logger.info("pipeline %s preprocess done %s pages %.2fs", document_id, result.get("pages_processed"), elapsed)
    except Exception as e:
        elapsed = round(time.time() - t0, 2)
        err = str(e)
        logger.exception("pipeline %s preprocess failed: %s", document_id, e)
        await _persist_status(
            document_id,
            {
                "overall_status": "failed",
                "stage": "preprocess",
                "stages": {"preprocess": {"status": "failed", "elapsed_seconds": elapsed, "error": err}},
                "error": err,
            },
        )
        return await get_pipeline_status(document_id)  # type: ignore

    t0 = time.time()
    await _persist_status(document_id, {"stage": "ocr", "stages": {"ocr": {"status": "running", "started_at": _now_iso()}}})
    try:
        from app.services.ocr.sarvam_pipeline import run_sarvam_ocr

        ocr_result = await run_sarvam_ocr(document_id, force=force)
        elapsed = round(time.time() - t0, 2)
        concat = (ocr_result.get("concatenated_text") or "").strip()
        if not concat:
            logger.warning("pipeline %s OCR completed but concatenated_text empty", document_id)
        await _persist_status(
            document_id,
            {"stages": {"ocr": {"status": "completed", "elapsed_seconds": elapsed, "error": None}}},
        )
        logger.info("pipeline %s OCR done %s blocks %.2fs", document_id, ocr_result.get("total_blocks"), elapsed)
    except Exception as e:
        elapsed = round(time.time() - t0, 2)
        err = str(e)
        logger.exception("pipeline %s OCR failed: %s", document_id, e)
        await _persist_status(
            document_id,
            {
                "overall_status": "failed",
                "stage": "ocr",
                "stages": {"ocr": {"status": "failed", "elapsed_seconds": elapsed, "error": err}},
                "error": err,
            },
        )
        return await get_pipeline_status(document_id)  # type: ignore

    t0 = time.time()
    await _persist_status(document_id, {"stage": "extract", "stages": {"extract": {"status": "running", "started_at": _now_iso()}}})
    try:
        from app.services.gemini.extraction_service import extract_with_gemini

        extract_result = await extract_with_gemini(document_id, force=force)
        elapsed = round(time.time() - t0, 2)
        await _persist_status(
            document_id,
            {
                "overall_status": "completed",
                "stage": "completed",
                "stages": {"extract": {"status": "completed", "elapsed_seconds": elapsed, "error": None}},
                "elapsed_seconds": round(time.time() - start_all, 2),
            },
        )
        logger.info("pipeline %s extract done type=%s %.2fs total %.2fs", document_id, extract_result.get("document_type", {}).get("value"), elapsed, time.time() - start_all)
    except Exception as e:
        elapsed = round(time.time() - t0, 2)
        err = str(e)
        logger.exception("pipeline %s extract failed: %s", document_id, e)
        await _persist_status(
            document_id,
            {
                "overall_status": "partial",
                "stage": "extract",
                "stages": {"extract": {"status": "failed", "elapsed_seconds": elapsed, "error": err}},
                "error": err,
            },
        )
        return await get_pipeline_status(document_id)  # type: ignore

    return await get_pipeline_status(document_id)  # type: ignore
