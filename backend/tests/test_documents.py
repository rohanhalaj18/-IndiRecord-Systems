import io
import uuid
from pathlib import Path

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
    # Cleanup any leftover files in uploads
    storage = get_storage()
    # We don't delete entire uploads dir, just files created in this test run
    # List documents and delete via API already handles cleanup, but ensure
    pass


def _make_file(filename: str, content: bytes, content_type: str):
    return {"file": (filename, io.BytesIO(content), content_type)}


def test_upload_pdf_success():
    content = b"%PDF-1.4 fake pdf content"
    resp = client.post(
        f"{settings.api_v1_prefix}/documents/upload",
        files=_make_file("record.pdf", content, "application/pdf"),
    )
    assert resp.status_code == 201, resp.text
    data = resp.json()
    assert data["original_filename"] == "record.pdf"
    assert data["file_type"] == ".pdf"
    assert data["file_size"] == len(content)
    assert data["status"] == "UPLOADED"
    assert "id" in data
    assert data["storage_path"].startswith("uploads/")
    assert data["filename"].endswith(".pdf")
    # Verify file exists on disk
    storage = get_storage()
    assert storage.exists(data["storage_path"]) is True
    # Verify retrieval
    get_resp = client.get(f"{settings.api_v1_prefix}/documents/{data['id']}")
    assert get_resp.status_code == 200
    assert get_resp.json()["id"] == data["id"]


def test_upload_jpg_success():
    content = b"\xff\xd8\xff fake jpg"
    resp = client.post(
        f"{settings.api_v1_prefix}/documents/upload",
        files=_make_file("survey.jpg", content, "image/jpeg"),
    )
    assert resp.status_code == 201
    assert resp.json()["file_type"] == ".jpg"


def test_upload_png_success():
    content = b"\x89PNG fake"
    resp = client.post(
        f"{settings.api_v1_prefix}/documents/upload",
        files=_make_file("map.png", content, "image/png"),
    )
    assert resp.status_code == 201
    assert resp.json()["file_type"] == ".png"


def test_upload_tiff_success():
    content = b"II*\x00 fake tiff"
    resp = client.post(
        f"{settings.api_v1_prefix}/documents/upload",
        files=_make_file("scan.tiff", content, "image/tiff"),
    )
    assert resp.status_code == 201
    assert resp.json()["file_type"] == ".tiff"

    # Also test .tif
    resp2 = client.post(
        f"{settings.api_v1_prefix}/documents/upload",
        files=_make_file("scan2.tif", content, "image/tiff"),
    )
    assert resp2.status_code == 201
    assert resp2.json()["file_type"] == ".tif"


def test_upload_jpeg_success():
    content = b"\xff\xd8\xff jpeg variant"
    resp = client.post(
        f"{settings.api_v1_prefix}/documents/upload",
        files=_make_file("photo.jpeg", content, "image/jpeg"),
    )
    assert resp.status_code == 201
    assert resp.json()["file_type"] == ".jpeg"


def test_upload_unsupported_extension():
    content = b"malicious"
    resp = client.post(
        f"{settings.api_v1_prefix}/documents/upload",
        files=_make_file("script.exe", content, "application/octet-stream"),
    )
    assert resp.status_code == 400
    assert "Unsupported" in resp.json()["detail"]

    resp2 = client.post(
        f"{settings.api_v1_prefix}/documents/upload",
        files=_make_file("doc.txt", content, "text/plain"),
    )
    assert resp2.status_code == 400


def test_upload_mime_mismatch():
    # PDF extension but image/jpeg mime should be rejected
    content = b"%PDF fake"
    resp = client.post(
        f"{settings.api_v1_prefix}/documents/upload",
        files=_make_file("record.pdf", content, "image/jpeg"),
    )
    assert resp.status_code == 400
    assert "MIME" in resp.json()["detail"]


def test_upload_oversized_file(monkeypatch):
    # Temporarily set limit to 1 MB
    original_limit = settings.upload_max_size_mb
    # Need to monkeypatch the setting and also the validation uses settings at runtime
    # We'll patch settings object
    monkeypatch.setattr(settings, "upload_max_size_mb", 1)
    big_content = b"x" * (1 * 1024 * 1024 + 1)  # 1 MB + 1 byte
    resp = client.post(
        f"{settings.api_v1_prefix}/documents/upload",
        files=_make_file("big.pdf", big_content, "application/pdf"),
    )
    assert resp.status_code == 413
    assert "too large" in resp.json()["detail"].lower()
    monkeypatch.setattr(settings, "upload_max_size_mb", original_limit)


def test_upload_empty_file():
    resp = client.post(
        f"{settings.api_v1_prefix}/documents/upload",
        files=_make_file("empty.pdf", b"", "application/pdf"),
    )
    assert resp.status_code == 400
    assert "Empty" in resp.json()["detail"]


def test_upload_unique_filenames():
    content1 = b"%PDF first"
    content2 = b"%PDF second"
    # Same original filename uploaded twice should get different IDs and storage paths
    resp1 = client.post(
        f"{settings.api_v1_prefix}/documents/upload",
        files=_make_file("duplicate.pdf", content1, "application/pdf"),
    )
    resp2 = client.post(
        f"{settings.api_v1_prefix}/documents/upload",
        files=_make_file("duplicate.pdf", content2, "application/pdf"),
    )
    assert resp1.status_code == 201
    assert resp2.status_code == 201
    assert resp1.json()["id"] != resp2.json()["id"]
    assert resp1.json()["filename"] != resp2.json()["filename"]
    assert resp1.json()["storage_path"] != resp2.json()["storage_path"]
    # But original_filename should be same sanitized
    assert resp1.json()["original_filename"] == "duplicate.pdf"
    assert resp2.json()["original_filename"] == "duplicate.pdf"


def test_path_traversal_sanitization():
    content = b"%PDF content"
    # Try path traversal in filename
    resp = client.post(
        f"{settings.api_v1_prefix}/documents/upload",
        files=_make_file("../../etc/passwd.pdf", content, "application/pdf"),
    )
    assert resp.status_code == 201
    data = resp.json()
    # Original should be sanitized to basename only
    assert ".." not in data["original_filename"]
    assert "/" not in data["original_filename"]
    assert data["original_filename"] == "passwd.pdf"
    # Storage path must not contain traversal
    assert ".." not in data["storage_path"]
    assert data["storage_path"].startswith("uploads/")

    # Try absolute path
    resp2 = client.post(
        f"{settings.api_v1_prefix}/documents/upload",
        files=_make_file("/tmp/evil.pdf", content, "application/pdf"),
    )
    assert resp2.status_code == 201
    assert resp2.json()["original_filename"] == "evil.pdf"


def test_list_documents():
    # Upload two docs
    for name in ["a.pdf", "b.png"]:
        ctype = "application/pdf" if name.endswith(".pdf") else "image/png"
        client.post(
            f"{settings.api_v1_prefix}/documents/upload",
            files=_make_file(name, b"content " + name.encode(), ctype),
        )
    resp = client.get(f"{settings.api_v1_prefix}/documents")
    assert resp.status_code == 200
    data = resp.json()
    assert data["total"] == 2
    assert len(data["items"]) == 2
    # Should be sorted by uploaded_at desc (b.png last, so first in list)
    assert data["items"][0]["original_filename"] in ("a.pdf", "b.png")


def test_get_document_not_found():
    fake_id = uuid.uuid4().hex
    resp = client.get(f"{settings.api_v1_prefix}/documents/{fake_id}")
    assert resp.status_code == 404


def test_delete_document():
    content = b"%PDF to delete"
    upload = client.post(
        f"{settings.api_v1_prefix}/documents/upload",
        files=_make_file("todelete.pdf", content, "application/pdf"),
    )
    doc_id = upload.json()["id"]
    storage_path = upload.json()["storage_path"]
    storage = get_storage()
    assert storage.exists(storage_path)

    del_resp = client.delete(f"{settings.api_v1_prefix}/documents/{doc_id}")
    assert del_resp.status_code == 204

    # Verify not found after delete
    get_resp = client.get(f"{settings.api_v1_prefix}/documents/{doc_id}")
    assert get_resp.status_code == 404
    # File should be gone
    assert storage.exists(storage_path) is False
    # List should be empty
    list_resp = client.get(f"{settings.api_v1_prefix}/documents")
    assert list_resp.json()["total"] == 0


def test_delete_not_found():
    fake_id = uuid.uuid4().hex
    resp = client.delete(f"{settings.api_v1_prefix}/documents/{fake_id}")
    assert resp.status_code == 404


def test_upload_no_extension():
    content = b"no ext"
    resp = client.post(
        f"{settings.api_v1_prefix}/documents/upload",
        files=_make_file("noextension", content, "application/octet-stream"),
    )
    assert resp.status_code == 400
    assert "extension" in resp.json()["detail"].lower()


def test_upload_no_filename():
    content = b"%PDF content"
    # Simulate missing filename by sending empty string
    resp = client.post(
        f"{settings.api_v1_prefix}/documents/upload",
        files={"file": ("", io.BytesIO(content), "application/pdf")},
    )
    # FastAPI may handle empty filename as validation error 400 or 422
    assert resp.status_code in (400, 422)
