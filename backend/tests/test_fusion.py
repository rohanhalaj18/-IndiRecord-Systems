import io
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
    for sub in ("processed", "debug", "uploads"):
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


def _make_image_bytes() -> bytes:
    img = np.ones((800, 600, 3), dtype=np.uint8) * 255
    cv2.rectangle(img, (10, 10), (590, 790), (0, 0, 0), 1)
    cv2.putText(img, "Survey No: 123/4A", (30, 60), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 0), 2)
    cv2.putText(img, "Owner: Test Owner 1", (30, 110), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 0), 1)
    cv2.putText(img, "Village: Test Village", (30, 150), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 0), 1)
    for y in range(200, 500, 40):
        cv2.line(img, (20, y), (580, y), (180, 180, 180), 1)
    ok, buf = cv2.imencode(".png", img)
    assert ok
    return buf.tobytes()


def _make_pdf_bytes():
    import fitz
    doc = fitz.open()
    page = doc.new_page(width=595, height=842)
    page.insert_text((50, 50), "Survey No: 123", fontsize=12)
    page.insert_text((50, 80), "Owner: Test Owner 1", fontsize=11)
    buf = doc.tobytes()
    doc.close()
    return buf


def _upload(filename, data, ctype):
    resp = client.post(f"{settings.api_v1_prefix}/documents/upload", files={"file": (filename, io.BytesIO(data), ctype)})
    assert resp.status_code == 201, resp.text
    return resp.json()["id"]


def test_fusion_single_page_high_confidence():
    doc_id = _upload("fuse.png", _make_image_bytes(), "image/png")
    resp = client.post(f"{settings.api_v1_prefix}/documents/{doc_id}/ocr/fuse")
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert data["document_id"] == doc_id
    assert data["pages"] == 1
    assert "language" in data
    assert "raw_results" in data
    # Raw should contain 4 engines
    assert set(data["raw_results"].keys()) == {"paddleocr", "tesseract", "handwritten", "regional"}
    for eng, boxes in data["raw_results"].items():
        assert isinstance(boxes, list)
        for b in boxes:
            assert "text" in b and "confidence" in b and "bbox" in b and "engine" in b
            assert len(b["bbox"]) == 4
            assert 0 <= b["confidence"] <= 1

    # Fused should have boxes with transparent confidence
    assert len(data["fused"]) == 1
    page = data["fused"][0]
    assert page["page"] == 1
    assert "fused_text" in page
    assert "boxes" in page
    assert "confidence" in page
    assert "status" in page
    assert page["status"] in ("HIGH_CONFIDENCE", "MEDIUM", "LOW", "CONFLICT")
    # Each fused box must have required fields and not blind avg
    for b in page["boxes"]:
        assert "text" in b and "confidence" in b and "agreement" in b and "engines" in b and "status" in b and "bbox" in b
        assert 0 <= b["confidence"] <= 1
        assert b["agreement"] >= 1
        assert isinstance(b["engines"], list)
        assert b["status"] in ("HIGH_CONFIDENCE", "MEDIUM", "LOW", "CONFLICT")
        assert "raw_texts" in b and "raw_confidences" in b
        assert "disagreement" in b
        # Check that confidence is not simple average of raw confidences (transparent)
        # For agreement >=2, fused should be >= weighted mean due to bonus
        # We can verify that fused confidence is not equal to naive mean when agreement
        if b["agreement"] >= 2 and not b["disagreement"]:
            # Should have bonus, so fused > min raw
            raw_confs = list(b["raw_confidences"].values())
            if raw_confs:
                assert b["confidence"] >= min(raw_confs) - 0.01

    assert 0 <= data["overall_confidence"] <= 1
    assert data["overall_status"] in ("HIGH_CONFIDENCE", "MEDIUM", "LOW", "CONFLICT")
    # Overall confidence should be mean of fused boxes, not blind avg of all raw
    assert data["elapsed_seconds"] >= 0


def test_fusion_pdf_multipage():
    doc_id = _upload("fuse.pdf", _make_pdf_bytes(), "application/pdf")
    resp = client.post(f"{settings.api_v1_prefix}/documents/{doc_id}/ocr/fuse")
    assert resp.status_code == 200
    data = resp.json()
    assert data["pages"] == 1  # our pdf has 1 page
    assert len(data["fused"]) == 1
    # Each page should have at least 1 fused box
    assert len(data["fused"][0]["boxes"]) > 0


def test_fusion_stores_raw_and_fused():
    doc_id = _upload("store.png", _make_image_bytes(), "image/png")
    post = client.post(f"{settings.api_v1_prefix}/documents/{doc_id}/ocr/fuse").json()
    # GET should return same
    get = client.get(f"{settings.api_v1_prefix}/documents/{doc_id}/ocr/fuse")
    assert get.status_code == 200
    assert get.json()["document_id"] == doc_id
    assert get.json()["overall_confidence"] == post["overall_confidence"]
    # Also check document metadata has fusion_result
    from app.services.document_service import _IN_MEMORY_STORE
    assert doc_id in _IN_MEMORY_STORE
    assert "fusion_result" in _IN_MEMORY_STORE[doc_id]
    assert "raw_results" in _IN_MEMORY_STORE[doc_id]["fusion_result"]


def test_fusion_transparent_confidence_not_blind_avg():
    # Direct test of fusion service with crafted disagreement
    from app.services.ocr.fusion import OCRFusionService

    service = OCRFusionService(iou_threshold=0.4)
    # Create two engines agreeing, one disagreeing on same bbox
    bbox = [10, 10, 100, 30]
    # Engine A and B agree "Test Owner 1" with high conf, C says "Ramesh" low conf
    engine_boxes = {
        "paddleocr": [{"text": "Test Owner 1", "confidence": 0.91, "bbox": bbox, "page": 1, "engine": "paddleocr", "language": "en"}],
        "tesseract": [{"text": "Test Owner 1", "confidence": 0.89, "bbox": bbox, "page": 1, "engine": "tesseract", "language": "en"}],
        "handwritten": [{"text": "Ramesh", "confidence": 0.45, "bbox": bbox, "page": 1, "engine": "handwritten", "language": "en"}],
        "regional": [{"text": "Test Owner 1", "confidence": 0.85, "bbox": bbox, "page": 1, "engine": "regional", "language": "en"}],
    }
    import asyncio
    fused, _ = service.fuse_page(engine_boxes, page=1, language="en")
    assert len(fused) == 1
    box = fused[0]
    # Should have agreement 3 (paddle, tesseract, regional)
    assert box["agreement"] == 3
    assert box["disagreement"] is True  # because handwritten disagrees
    assert len(box["engines"]) == 4
    # Confidence should not be blind avg (0.91+0.89+0.85+0.45)/4 = 0.775
    # Transparent: weighted mean of agreeing (0.91,0.89,0.85) → ~0.88 + bonus 0.10 - penalty 0.10 → ~0.88, not 0.775
    # So it should be higher than blind avg
    blind_avg = (0.91 + 0.89 + 0.85 + 0.45) / 4
    assert box["confidence"] != round(blind_avg, 2)
    assert box["confidence"] > blind_avg
    # Status should be CONFLICT because distinct >1 and confidence not ultra high, or MEDIUM
    assert box["status"] in ("CONFLICT", "MEDIUM", "HIGH_CONFIDENCE")
    # Raw texts preserved
    assert box["raw_texts"]["paddleocr"] == "Test Owner 1"
    assert box["raw_texts"]["handwritten"] == "Ramesh"


def test_fusion_high_confidence_agreement():
    from app.services.ocr.fusion import OCRFusionService

    service = OCRFusionService()
    bbox = [20, 20, 120, 40]
    # All 4 agree same text high conf
    engine_boxes = {
        "paddleocr": [{"text": "Survey No: 123/4A", "confidence": 0.92, "bbox": bbox, "page": 1, "engine": "paddleocr", "language": "en"}],
        "tesseract": [{"text": "Survey No: 123/4A", "confidence": 0.90, "bbox": bbox, "page": 1, "engine": "tesseract", "language": "en"}],
        "handwritten": [{"text": "Survey No: 123/4A", "confidence": 0.88, "bbox": bbox, "page": 1, "engine": "handwritten", "language": "en"}],
        "regional": [{"text": "Survey No: 123/4A", "confidence": 0.89, "bbox": bbox, "page": 1, "engine": "regional", "language": "en"}],
    }
    fused, _ = service.fuse_page(engine_boxes, 1, "en")
    assert fused[0]["agreement"] == 4
    assert fused[0]["disagreement"] is False
    assert fused[0]["status"] == "HIGH_CONFIDENCE"
    assert fused[0]["confidence"] >= 0.85  # bonus should push high
    # Not blind avg (0.8975) but slightly higher due to bonus
    assert fused[0]["confidence"] > 0.90


def test_fusion_low_confidence_single_engine():
    from app.services.ocr.fusion import OCRFusionService

    service = OCRFusionService()
    # Only one engine detects
    engine_boxes = {
        "paddleocr": [{"text": "Test", "confidence": 0.45, "bbox": [10, 10, 50, 30], "page": 1, "engine": "paddleocr", "language": "en"}],
        "tesseract": [],
        "handwritten": [],
        "regional": [],
    }
    fused, _ = service.fuse_page(engine_boxes, 1, "en")
    assert fused[0]["agreement"] == 1
    assert fused[0]["status"] == "LOW"
    assert fused[0]["confidence"] < 0.6


def test_fusion_conflict_detection():
    from app.services.ocr.fusion import OCRFusionService

    service = OCRFusionService()
    bbox = [10, 10, 80, 30]
    # 2 engines disagree, similar confidence -> CONFLICT
    engine_boxes = {
        "paddleocr": [{"text": "Test Owner 1", "confidence": 0.72, "bbox": bbox, "page": 1, "engine": "paddleocr", "language": "en"}],
        "tesseract": [{"text": "Test Owner 2", "confidence": 0.70, "bbox": bbox, "page": 1, "engine": "tesseract", "language": "en"}],
        "handwritten": [],
        "regional": [],
    }
    fused, _ = service.fuse_page(engine_boxes, 1, "en")
    # Distinct 2, agreement 1 each -> one cluster with 2 boxes, distinct 2
    assert fused[0]["disagreement"] is True
    assert fused[0]["status"] == "CONFLICT"
    # Confidence should be penalized, not avg 0.71
    assert fused[0]["confidence"] < 0.71


def test_fusion_invalid_id():
    resp = client.post(f"{settings.api_v1_prefix}/documents/invalid/ocr/fuse")
    assert resp.status_code in (400, 404)
    resp2 = client.get(f"{settings.api_v1_prefix}/documents/ffffffffffffffffffffffffffffffff/ocr/fuse")
    assert resp2.status_code == 404


def test_fusion_idempotent():
    doc_id = _upload("idem.png", _make_image_bytes(), "image/png")
    r1 = client.post(f"{settings.api_v1_prefix}/documents/{doc_id}/ocr/fuse").json()
    r2 = client.post(f"{settings.api_v1_prefix}/documents/{doc_id}/ocr/fuse").json()
    assert r1["document_id"] == r2["document_id"]
    assert r1["overall_confidence"] == r2["overall_confidence"]
    # Force should still succeed
    r3 = client.post(f"{settings.api_v1_prefix}/documents/{doc_id}/ocr/fuse?force=true")
    assert r3.status_code == 200


def test_fusion_with_language_override():
    doc_id = _upload("lang.png", _make_image_bytes(), "image/png")
    resp = client.post(f"{settings.api_v1_prefix}/documents/{doc_id}/ocr/fuse?language=kn")
    assert resp.status_code == 200
    assert resp.json()["language"] == "kn"
