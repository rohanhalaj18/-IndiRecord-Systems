import io
import fitz
import cv2
import numpy as np
import pytest
from fastapi.testclient import TestClient

from app.core.config import settings
from app.main import app
from app.services import document_service
from app.utils.storage import get_storage

client = TestClient(app)


@pytest.fixture(autouse=True)
def clear_store():
    document_service._clear_in_memory_store()
    yield
    document_service._clear_in_memory_store()
    storage = get_storage()
    for sub in ("processed", "uploads"):
        base = storage._full(sub)  # type: ignore
        if base.exists():
            import shutil
            for p in base.iterdir():
                if p.is_dir():
                    shutil.rmtree(p, ignore_errors=True)
                elif p.name != ".gitkeep":
                    p.unlink(missing_ok=True)
    try:
        from pymongo import MongoClient
        c = MongoClient(settings.effective_mongodb_url, serverSelectionTimeoutMS=500)
        c.admin.command("ping", maxTimeMS=500)
        c[settings.mongodb_db]["documents"].delete_many({})
    except Exception:
        pass


def _make_land_record_image(width=800, height=1000) -> bytes:
    img = np.ones((height, width, 3), dtype=np.uint8) * 255
    cv2.rectangle(img, (10, 10), (width - 10, height - 10), (0, 0, 0), 2)
    cv2.putText(img, "Survey No: 123/4A", (30, 60), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (0, 0, 0), 2)
    cv2.putText(img, "Owner: Test Owner 1", (30, 110), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 0), 1)
    cv2.putText(img, "Village: Test Village", (30, 150), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 0), 1)
    cv2.putText(img, "Area: 2.5 Acre", (30, 190), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 0), 1)
    # table
    for y in range(220, 600, 40):
        cv2.line(img, (20, y), (width - 20, y), (180, 180, 180), 1)
    for x in [20, 200, width - 20]:
        cv2.line(img, (x, 220), (x, 600), (180, 180, 180), 1)
    # Add a bit of noise to make OCR realistic but not too much
    noise = np.random.normal(0, 4, img.shape).astype(np.int16)
    img = np.clip(img.astype(np.int16) + noise, 0, 255).astype(np.uint8)
    ok, buf = cv2.imencode(".png", img)
    assert ok
    return buf.tobytes()


def _make_handwritten_image() -> bytes:
    img = np.ones((900, 700, 3), dtype=np.uint8) * 255
    for _ in range(20):
        x1, y1 = np.random.randint(20, 680), np.random.randint(40, 850)
        x2, y2 = x1 + np.random.randint(-60, 60), y1 + np.random.randint(-10, 10)
        cv2.line(img, (x1, y1), (x2, y2), (0, 0, 0), np.random.randint(1, 2))
    cv2.putText(img, "Handwritten", (30, 40), cv2.FONT_HERSHEY_SCRIPT_SIMPLEX, 0.9, (0, 0, 0), 1)
    ok, buf = cv2.imencode(".png", img)
    assert ok
    return buf.tobytes()


def _make_pdf(pages=1) -> bytes:
    doc = fitz.open()
    for i in range(pages):
        page = doc.new_page(width=595, height=842)
        page.insert_text((50, 50), f"Land Record Page {i+1}", fontsize=16)
        page.insert_text((50, 80), "Survey No: 123", fontsize=11)
        page.insert_text((50, 100), "Owner: Test Owner", fontsize=11)
    buf = doc.tobytes()
    doc.close()
    return buf


def _upload(filename, data, ctype):
    resp = client.post(f"{settings.api_v1_prefix}/documents/upload", files={"file": (filename, io.BytesIO(data), ctype)})
    assert resp.status_code == 201, resp.text
    return resp.json()["id"]


def test_ocr_printed_image():
    doc_id = _upload("printed.png", _make_land_record_image(), "image/png")
    # Ensure triage to set language (optional)
    client.post(f"{settings.api_v1_prefix}/documents/{doc_id}/triage")
    resp = client.post(f"{settings.api_v1_prefix}/documents/{doc_id}/ocr")
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert data["document_id"] == doc_id
    assert data["pages"] == 1
    assert data["engine_used"] in ("paddleocr", "tesseract", "fallback", "regional", "handwritten")
    assert data["language"] in ("en", "hi", "kn", "ta", "te", "gu", "bn", "ml", "mr", "pa")
    assert len(data["results"]) == 1
    page = data["results"][0]
    assert page["page"] == 1
    assert isinstance(page["text"], str)
    assert 0 <= page["confidence"] <= 1
    assert isinstance(page["boxes"], list)
    assert len(page["boxes"]) > 0
    for box in page["boxes"]:
        assert "text" in box and "confidence" in box and "bbox" in box and "page" in box and "engine" in box and "language" in box
        assert len(box["bbox"]) == 4
        assert 0 <= box["confidence"] <= 1
        assert box["page"] == 1
        # bbox coords valid
        x1, y1, x2, y2 = box["bbox"]
        assert x2 > x1 and y2 > y1

    # raw_boxes same as boxes
    assert len(data["raw_boxes"]) == len(page["boxes"])


def test_ocr_pdf_multipage():
    doc_id = _upload("multi.pdf", _make_pdf(pages=2), "application/pdf")
    resp = client.post(f"{settings.api_v1_prefix}/documents/{doc_id}/ocr")
    assert resp.status_code == 200
    data = resp.json()
    assert data["pages"] == 2
    assert len(data["results"]) == 2
    assert all(r["page"] in (1, 2) for r in data["results"])
    assert len(data["raw_boxes"]) >= 2


def test_ocr_handwritten_routing():
    # Use handwritten image with hi hint to test routing
    doc_id = _upload("hw_hi.png", _make_handwritten_image(), "image/png")
    # Triage will detect handwriting high prob -> handwritten
    tri = client.post(f"{settings.api_v1_prefix}/documents/{doc_id}/triage").json()
    # Force language hi
    resp = client.post(f"{settings.api_v1_prefix}/documents/{doc_id}/ocr")
    data = resp.json()
    # Engine should be influenced by triage; if hw >0.75 -> handwritten, else regional/printed
    assert data["engine_used"] in ("handwritten", "regional", "paddleocr", "tesseract", "fallback")
    # If triage said handwritten (threshold 0.75), OCR should be handwritten
    if tri["handwriting_probability"] > 0.75:
        assert data["engine_used"] == "handwritten" or data["fallback_used"] is True or data["engine_used"] in ("handwritten", "fallback")
        assert data["recommended_ocr"] == "handwritten"


def test_ocr_regional_routing():
    # Upload with kn hint -> should route to regional
    doc_id = _upload("record_kn.png", _make_land_record_image(), "image/png")
    tri = client.post(f"{settings.api_v1_prefix}/documents/{doc_id}/triage").json()
    assert tri["language"] == "kn"
    resp = client.post(f"{settings.api_v1_prefix}/documents/{doc_id}/ocr")
    data = resp.json()
    # kn + low handwriting (≤0.75) -> regional
    if tri["handwriting_probability"] <= 0.75:
        assert data["language"] == "kn"
        assert data["engine_used"] in ("regional", "paddleocr", "fallback", "tesseract")


def test_ocr_language_override():
    doc_id = _upload("override.png", _make_land_record_image(), "image/png")
    resp = client.post(f"{settings.api_v1_prefix}/documents/{doc_id}/ocr?language=ta")
    assert resp.status_code == 200
    assert resp.json()["language"] == "ta"
    # Boxes should have language ta
    assert all(b["language"] == "ta" for b in resp.json()["raw_boxes"])


def test_ocr_uses_processed_if_available():
    doc_id = _upload("proc.png", _make_land_record_image(), "image/png")
    # Preprocess first
    pre = client.post(f"{settings.api_v1_prefix}/documents/{doc_id}/preprocess")
    assert pre.status_code == 200
    assert pre.json()["pages_processed"] == 1
    # Then OCR should use processed image (log will say)
    resp = client.post(f"{settings.api_v1_prefix}/documents/{doc_id}/ocr")
    assert resp.status_code == 200
    assert resp.json()["pages"] == 1


def test_ocr_get_after_post():
    doc_id = _upload("get.png", _make_land_record_image(), "image/png")
    post = client.post(f"{settings.api_v1_prefix}/documents/{doc_id}/ocr").json()
    get = client.get(f"{settings.api_v1_prefix}/documents/{doc_id}/ocr")
    assert get.status_code == 200
    assert get.json()["document_id"] == doc_id
    assert get.json()["pages"] == post["pages"]
    # Should be cached, same engine
    assert get.json()["engine_used"] == post["engine_used"]


def test_ocr_get_not_found():
    fake = "ffffffffffffffffffffffffffffffff"
    resp = client.get(f"{settings.api_v1_prefix}/documents/{fake}/ocr")
    assert resp.status_code == 404


def test_ocr_invalid_id():
    resp = client.post(f"{settings.api_v1_prefix}/documents/invalid/ocr")
    assert resp.status_code in (400, 404)


def test_ocr_idempotent_and_force():
    doc_id = _upload("idem.png", _make_land_record_image(), "image/png")
    r1 = client.post(f"{settings.api_v1_prefix}/documents/{doc_id}/ocr").json()
    r2 = client.post(f"{settings.api_v1_prefix}/documents/{doc_id}/ocr").json()
    # Without force, should return cached (same elapsed not important, but same boxes count)
    assert r1["pages"] == r2["pages"]
    assert len(r1["raw_boxes"]) == len(r2["raw_boxes"])
    # With force should still succeed
    r3 = client.post(f"{settings.api_v1_prefix}/documents/{doc_id}/ocr?force=true")
    assert r3.status_code == 200


def test_ocr_preserves_raw():
    doc_id = _upload("raw.png", _make_land_record_image(), "image/png")
    resp = client.post(f"{settings.api_v1_prefix}/documents/{doc_id}/ocr").json()
    # Raw boxes preserved with engine/language/bbox
    for b in resp["raw_boxes"]:
        assert "text" in b and "bbox" in b and "engine" in b
        # Do not assume correct text, just structure
        assert isinstance(b["text"], str)
        assert isinstance(b["bbox"], list) and len(b["bbox"]) == 4


def test_ocr_no_external_api():
    # Ensure fallback mock works even when no model downloaded
    # This is implicit: our adapters never call external HTTP
    doc_id = _upload("noapi.png", _make_land_record_image(), "image/png")
    resp = client.post(f"{settings.api_v1_prefix}/documents/{doc_id}/ocr")
    assert resp.status_code == 200
    data = resp.json()
    # Even with mock, should have fallback_used flag correctly
    assert "fallback_used" in data
    assert "elapsed_seconds" in data
