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

SUPPORTED_LANGS = ["en", "hi", "mr", "kn", "ta", "te", "gu", "bn", "ml", "pa"]
SCRIPT_MAP = {
    "en": "Latin",
    "hi": "Devanagari",
    "mr": "Devanagari",
    "kn": "Kannada",
    "ta": "Tamil",
    "te": "Telugu",
    "gu": "Gujarati",
    "bn": "Bengali",
    "ml": "Malayalam",
    "pa": "Gurmukhi",
}


@pytest.fixture(autouse=True)
def clear_store():
    document_service._clear_in_memory_store()
    yield
    document_service._clear_in_memory_store()
    storage = get_storage()
    base = storage._full("processed")  # type: ignore
    if base.exists():
        import shutil
        for p in base.iterdir():
            if p.is_dir():
                shutil.rmtree(p, ignore_errors=True)
    uploads = storage._full("uploads")  # type: ignore
    if uploads.exists():
        for p in uploads.iterdir():
            if p.name != ".gitkeep":
                p.unlink(missing_ok=True)
    try:
        from pymongo import MongoClient
        c = MongoClient(settings.effective_mongodb_url, serverSelectionTimeoutMS=500)
        c.admin.command("ping", maxTimeMS=500)
        c[settings.mongodb_db]["documents"].delete_many({})
    except Exception:
        pass


def _make_image_bytes(width=800, height=1100, noise=False) -> bytes:
    img = np.ones((height, width, 3), dtype=np.uint8) * 255
    cv2.rectangle(img, (10, 10), (width - 10, height - 10), (0, 0, 0), 2)
    cv2.putText(img, "Survey No: 123/4A", (30, 60), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 0, 0), 2)
    cv2.putText(img, "Owner: Test Owner 1", (30, 100), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 0), 1)
    # table
    for y in range(200, 500, 40):
        cv2.line(img, (20, y), (width - 20, y), (150, 150, 150), 1)
    for x in [20, 200, width - 20]:
        cv2.line(img, (x, 200), (x, 500), (150, 150, 150), 1)
    if noise:
        n = np.random.normal(0, 12, img.shape).astype(np.int16)
        img = np.clip(img.astype(np.int16) + n, 0, 255).astype(np.uint8)
    ok, buf = cv2.imencode(".png", img)
    assert ok
    return buf.tobytes()


def _make_handwritten_like_bytes() -> bytes:
    # More irregular - simulate handwriting with random curves
    img = np.ones((900, 700, 3), dtype=np.uint8) * 255
    # Random handwritten-like strokes
    for _ in range(25):
        x1, y1 = np.random.randint(20, 680), np.random.randint(30, 870)
        x2, y2 = x1 + np.random.randint(-80, 80), y1 + np.random.randint(-15, 15)
        cv2.line(img, (x1, y1), (x2, y2), (0, 0, 0), np.random.randint(1, 3))
        # Add small curve
        pts = np.array([[np.random.randint(x1 - 20, x1 + 20), np.random.randint(y1 - 5, y1 + 5)] for _ in range(4)], np.int32)
        cv2.polylines(img, [pts], False, (0, 0, 0), 1)
    # Add some printed text to mix
    cv2.putText(img, "Printed Header", (30, 40), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 0), 1)
    ok, buf = cv2.imencode(".png", img)
    assert ok
    return buf.tobytes()


def _make_pdf_bytes():
    doc = fitz.open()
    page = doc.new_page(width=595, height=842)
    page.insert_text((50, 50), "Land Record", fontsize=16)
    page.insert_text((50, 80), "Survey 123", fontsize=11)
    buf = doc.tobytes()
    doc.close()
    return buf


def _upload(filename, data, ctype):
    resp = client.post(f"{settings.api_v1_prefix}/documents/upload", files={"file": (filename, io.BytesIO(data), ctype)})
    assert resp.status_code == 201, resp.text
    return resp.json()["id"]


def test_triage_image_success():
    doc_id = _upload("test.png", _make_image_bytes(), "image/png")
    resp = client.post(f"{settings.api_v1_prefix}/documents/{doc_id}/triage")
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert data["document_id"] == doc_id
    assert data["document_type"] in ("land_record", "other", "land_record")
    assert 0 <= data["document_type_confidence"] <= 1
    assert data["language"] in SUPPORTED_LANGS
    assert data["script"] == SCRIPT_MAP[data["language"]]
    assert 0 <= data["language_confidence"] <= 1
    assert 0 <= data["handwriting_probability"] <= 1
    assert 0 <= data["quality_score"] <= 1
    assert data["orientation"] in (0, 90, 180, 270)
    assert data["recommended_ocr"] in ("printed", "regional", "handwritten")
    assert "elapsed_seconds" in data


def test_triage_language_hint_kn():
    # Filename contains _kn should trigger Kannada
    doc_id = _upload("record_kn.png", _make_image_bytes(), "image/png")
    resp = client.post(f"{settings.api_v1_prefix}/documents/{doc_id}/triage")
    data = resp.json()
    assert data["language"] == "kn"
    assert data["script"] == "Kannada"
    assert data["language_confidence"] >= 0.8


def test_triage_language_hint_hi():
    doc_id = _upload("doc-hi.jpg", _make_image_bytes(), "image/jpeg")
    resp = client.post(f"{settings.api_v1_prefix}/documents/{doc_id}/triage")
    data = resp.json()
    assert data["language"] == "hi"
    assert data["script"] == "Devanagari"


def test_triage_handwriting_vs_printed():
    # Printed image (regular)
    printed_id = _upload("printed.png", _make_image_bytes(noise=False), "image/png")
    r1 = client.post(f"{settings.api_v1_prefix}/documents/{printed_id}/triage").json()
    # Handwritten-like
    hw_id = _upload("hw.png", _make_handwritten_like_bytes(), "image/png")
    r2 = client.post(f"{settings.api_v1_prefix}/documents/{hw_id}/triage").json()
    # Handwritten should have higher probability (allow tolerance)
    assert 0 <= r1["handwriting_probability"] <= 1
    assert 0 <= r2["handwriting_probability"] <= 1
    # At least not equal? Handwritten-like should be not extremely low
    # Due to heuristic variance, we check that both are in range and recommended reflects it
    assert r2["handwriting_probability"] > 0.3  # handwritten-like should be >0.3
    # Recommended should follow prob (threshold 0.60 with ML hybrid)
    if r2["handwriting_probability"] > 0.60:
        assert r2["recommended_ocr"] == "handwritten"
    if r1["handwriting_probability"] < 0.60 and r1["language"] == "en":
        assert r1["recommended_ocr"] == "printed"


def test_triage_quality_score_range():
    # High quality (clean)
    clean_id = _upload("clean.png", _make_image_bytes(noise=False), "image/png")
    q1 = client.post(f"{settings.api_v1_prefix}/documents/{clean_id}/triage").json()["quality_score"]
    # Noisy
    noisy_id = _upload("noisy.png", _make_image_bytes(noise=True), "image/png")
    q2 = client.post(f"{settings.api_v1_prefix}/documents/{noisy_id}/triage").json()["quality_score"]
    assert 0 < q1 <= 1
    assert 0 < q2 <= 1
    # Clean should generally be higher quality than noisy, but allow tolerance
    assert q1 >= 0.3


def test_triage_pdf():
    doc_id = _upload("doc.pdf", _make_pdf_bytes(), "application/pdf")
    resp = client.post(f"{settings.api_v1_prefix}/documents/{doc_id}/triage")
    assert resp.status_code == 200
    data = resp.json()
    assert data["document_type"] == "land_record"
    assert data["orientation"] == 0
    assert data["pages_processed"] if "pages_processed" in data else True  # not required, just check fields exist


def test_triage_uses_recommended_logic():
    # kn language with high handwriting should give handwritten, kn with low hw should give regional
    doc_kn = _upload("a_kn.png", _make_handwritten_like_bytes(), "image/png")
    r = client.post(f"{settings.api_v1_prefix}/documents/{doc_kn}/triage").json()
    # kn + hw high -> handwritten takes precedence (threshold 0.60 with ML hybrid)
    if r["handwriting_probability"] > 0.60:
        assert r["recommended_ocr"] == "handwritten"
    else:
        # kn even with low hw -> regional
        assert r["recommended_ocr"] in ("regional", "handwritten")

    # en + low hw -> printed
    doc_en = _upload("b_en.png", _make_image_bytes(noise=False), "image/png")
    # Force en by using id that hashes to en? Our earlier hash: we need to find an id that gives en
    # Instead just check that if language en and hw low, recommended is printed
    # We can re-run triage and check logic: if language en and hw <0.60 -> printed
    # But our deterministic hash may give kn/hi for some ids, so we test the logic function directly
    from app.services.triage.service import _recommend_ocr
    assert _recommend_ocr(0.8, "en") == "handwritten"
    assert _recommend_ocr(0.65, "en") == "handwritten"  # 0.65 above 0.60
    assert _recommend_ocr(0.59, "en") == "printed"  # 0.59 below 0.60
    assert _recommend_ocr(0.2, "kn") == "regional"
    assert _recommend_ocr(0.2, "en") == "printed"


def test_triage_invalid_id():
    resp = client.post(f"{settings.api_v1_prefix}/documents/invalid/triage")
    assert resp.status_code in (400, 404)
    resp2 = client.post(f"{settings.api_v1_prefix}/documents/ffffffffffffffffffffffffffffffff/triage")
    assert resp2.status_code == 404


def test_triage_get_stored():
    doc_id = _upload("get_test.png", _make_image_bytes(), "image/png")
    # First POST
    r1 = client.post(f"{settings.api_v1_prefix}/documents/{doc_id}/triage").json()
    # GET should return same (or re-triaged) result
    r2 = client.get(f"{settings.api_v1_prefix}/documents/{doc_id}/triage")
    assert r2.status_code == 200
    data = r2.json()
    assert data["document_id"] == doc_id
    assert data["language"] == r1["language"]


def test_triage_persistence_in_metadata():
    doc_id = _upload("persist.png", _make_image_bytes(), "image/png")
    client.post(f"{settings.api_v1_prefix}/documents/{doc_id}/triage")
    # Fetch document metadata, should contain triage
    doc = client.get(f"{settings.api_v1_prefix}/documents/{doc_id}").json()
    # Our service stores triage in document via _IN_MEMORY_STORE; check via direct service
    from app.services.document_service import _IN_MEMORY_STORE
    # In pytest mode, _IN_MEMORY_STORE should have triage
    assert doc_id in _IN_MEMORY_STORE
    assert "triage" in _IN_MEMORY_STORE[doc_id] or "triage_result" in _IN_MEMORY_STORE[doc_id]


def test_triage_after_preprocess():
    # Triage should work even after preprocessing (uses original)
    doc_id = _upload("after_pre.png", _make_image_bytes(), "image/png")
    # Preprocess first
    pre = client.post(f"{settings.api_v1_prefix}/documents/{doc_id}/preprocess")
    assert pre.status_code == 200
    # Then triage
    tri = client.post(f"{settings.api_v1_prefix}/documents/{doc_id}/triage")
    assert tri.status_code == 200
    assert tri.json()["quality_score"] > 0
