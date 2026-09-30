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


def _make_line_image(text="Survey No", width=400, height=80) -> bytes:
    img = np.ones((height, width, 3), dtype=np.uint8) * 255
    cv2.putText(img, text, (10, 50), cv2.FONT_HERSHEY_SIMPLEX, 1.0, (0, 0, 0), 2)
    # Add slight handwritten-like wobble
    # Add noise
    noise = np.random.normal(0, 3, img.shape).astype(np.int16)
    img = np.clip(img.astype(np.int16) + noise, 0, 255).astype(np.uint8)
    ok, buf = cv2.imencode(".png", img)
    assert ok
    return buf.tobytes()


def _make_handwritten_page() -> bytes:
    img = np.ones((600, 800, 3), dtype=np.uint8) * 255
    # Simulate 5 handwritten lines
    for i, txt in enumerate(["Survey 123", "Owner Test Owner 1", "Village Test Village", "Area 2.5 Acre", "Khata 45"]):
        y = 60 + i * 100
        # Handwritten font simulation: use script font
        cv2.putText(img, txt, (30, y), cv2.FONT_HERSHEY_SCRIPT_SIMPLEX, 0.8, (0, 0, 0), 1)
        # Add wobble
        for _ in range(3):
            x1, y1 = np.random.randint(30, 700), y - 5
            cv2.line(img, (x1, y1), (x1 + np.random.randint(10, 40), y1), (0, 0, 0), 1)
    ok, buf = cv2.imencode(".png", img)
    assert ok
    return buf.tobytes()


def test_handwriting_info():
    resp = client.get(f"{settings.api_v1_prefix}/ocr/handwriting/info")
    assert resp.status_code == 200
    data = resp.json()
    assert "model_name" in data
    assert "device" in data
    assert "available" in data
    assert data["model_name"] == settings.trocr_model_name


def test_handwriting_single_crop():
    data = _make_line_image("Survey No: 123/4A")
    resp = client.post(
        f"{settings.api_v1_prefix}/ocr/handwriting",
        files={"file": ("line.png", io.BytesIO(data), "image/png")},
        params={"language": "en"},
    )
    assert resp.status_code == 200, resp.text
    j = resp.json()
    assert "text" in j
    assert "confidence" in j
    assert "model" in j
    assert j["model"] == "trocr"
    assert 0 <= j["confidence"] <= 1
    assert isinstance(j["text"], str)
    assert j["language"] == "en"


def test_handwriting_language_variants():
    for lang in ["en", "hi", "kn"]:
        data = _make_line_image(f"Test {lang}")
        resp = client.post(
            f"{settings.api_v1_prefix}/ocr/handwriting",
            files={"file": (f"line_{lang}.png", io.BytesIO(data), "image/png")},
            params={"language": lang},
        )
        assert resp.status_code == 200
        assert resp.json()["language"] == lang
        assert 0 <= resp.json()["confidence"] <= 1


def test_handwriting_empty_file():
    resp = client.post(
        f"{settings.api_v1_prefix}/ocr/handwriting",
        files={"file": ("empty.png", io.BytesIO(b""), "image/png")},
    )
    assert resp.status_code in (400, 413, 422)


def test_handwriting_invalid_file():
    resp = client.post(
        f"{settings.api_v1_prefix}/ocr/handwriting",
        files={"file": ("bad.txt", io.BytesIO(b"not an image"), "text/plain")},
    )
    # Should be 422 (decode failed) or 400
    assert resp.status_code in (400, 422, 500)


def test_handwriting_service_line_detection():
    from app.services.ocr.handwriting_service import detect_text_lines

    # Create page with 3 lines
    img = np.ones((600, 800, 3), dtype=np.uint8) * 255
    for i in range(3):
        y = 100 + i * 150
        cv2.putText(img, f"Line {i+1}", (50, y), cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 0, 0), 2)
    lines = detect_text_lines(img)
    assert len(lines) >= 2  # should detect at least 2 lines
    for crop, bbox in lines:
        assert crop is not None
        assert len(bbox) == 4
        assert bbox[2] > bbox[0] and bbox[3] > bbox[1]
        assert crop.shape[0] > 10 and crop.shape[1] > 30


def test_handwriting_service_recognize_line():
    from app.services.ocr.handwriting_service import handwriting_service

    crop = np.ones((64, 300, 3), dtype=np.uint8) * 255
    cv2.putText(crop, "Hello", (10, 40), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 0, 0), 1)
    result = handwriting_service.recognize_line(crop, language="en")
    assert "text" in result
    assert "confidence" in result
    assert result["model"] == "trocr"
    assert 0 <= result["confidence"] <= 1


def test_handwriting_service_recognize_page():
    from app.services.ocr.handwriting_service import handwriting_service

    img = np.ones((500, 600, 3), dtype=np.uint8) * 255
    cv2.putText(img, "Test Page", (30, 60), cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 0, 0), 2)
    boxes = handwriting_service.recognize(img, language="en", page=1)
    assert isinstance(boxes, list)
    assert len(boxes) >= 1
    for b in boxes:
        assert "text" in b and "bbox" in b and "confidence" in b
        assert b["engine"] == "handwritten"
        assert b["model"] == "trocr"


def test_handwriting_via_document_ocr():
    # Upload handwritten-like document and ensure OCR router uses Sarvam (stage spec: OCR = Sarvam only)
    data = _make_handwritten_page()
    # Upload as png with hint? Use default, but triage will detect handwriting
    resp = client.post(
        f"{settings.api_v1_prefix}/documents/upload",
        files={"file": ("hw.png", io.BytesIO(data), "image/png")},
    )
    doc_id = resp.json()["id"]
    # Triage to get handwriting prob (should be high with ML hybrid, threshold 0.60)
    tri = client.post(f"{settings.api_v1_prefix}/documents/{doc_id}/triage").json()
    # OCR via Sarvam (sole provider per stage spec) should succeed
    ocr = client.post(f"{settings.api_v1_prefix}/documents/{doc_id}/ocr").json()
    assert "provider" in ocr or "engine_used" in ocr or "pages" in ocr
    # If triage says handwritten (threshold 0.60), recommended_ocr should be handwritten
    if tri["handwriting_probability"] > 0.60:
        assert tri["recommended_ocr"] == "handwritten"
        # Sarvam OCR still provider sarvam per spec
        if "provider" in ocr:
            assert ocr["provider"] == "sarvam"


def test_handwriting_replaceable_model_config():
    # Model name should be configurable and service respects it
    from app.services.ocr.handwriting_service import HandwritingOCRService

    custom = HandwritingOCRService(model_name="microsoft/trocr-base-printed")
    assert custom.model_name == "microsoft/trocr-base-printed"
    # Also check settings
    assert settings.trocr_model_name == "microsoft/trocr-base-handwritten"  # default


def test_dataset_structure_exists():
    from pathlib import Path

    # Resolve from project root (backend/ -> sih/)
    project_root = Path(__file__).resolve().parents[2]
    base = project_root / "data" / "handwriting"
    # Check existence or at least that path is defined
    assert base.exists(), f"missing {base}"
    # Check docs exist
    assert (project_root / "docs" / "handwriting_dataset.md").exists()
    assert (project_root / "scripts" / "train_trocr.py").exists()


def test_train_script_validate_only():
    import subprocess
    import sys
    from pathlib import Path

    project_root = Path(__file__).resolve().parents[2]
    script = project_root / "scripts" / "train_trocr.py"
    data_dir = project_root / "data" / "handwriting"
    result = subprocess.run(
        [sys.executable, str(script), "--validate-only", "--data_dir", str(data_dir)],
        capture_output=True,
        text=True,
        timeout=15,
    )
    # Should succeed (exit 0) even with empty dataset (just warnings)
    assert result.returncode == 0, f"stdout: {result.stdout}\n stderr: {result.stderr}"
    assert "Validating dataset" in result.stdout or "Validating dataset" in result.stderr or "validate" in result.stdout.lower()
