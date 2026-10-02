"""Tests for Human-in-the-Loop (HITL) Review & Verification API."""

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.services import document_service

client = TestClient(app)


@pytest.fixture(autouse=True)
def clean_stores():
    document_service._clear_in_memory_store()
    yield
    document_service._clear_in_memory_store()


def test_hitl_initial_status():
    # 1. Upload a document
    r_up = client.post(
        "/api/documents/upload",
        files={"file": ("deed.pdf", b"%PDF-1.4 test deed", "application/pdf")},
        data={"auto_pipeline": "false"},
    )
    assert r_up.status_code == 201
    doc_id = r_up.json()["id"]

    # 2. Get initial HITL review status
    r_hitl = client.get(f"/api/documents/{doc_id}/hitl")
    assert r_hitl.status_code == 200
    data = r_hitl.json()
    assert data["document_id"] == doc_id
    assert data["status"] == "PENDING_REVIEW"
    assert "audit_trail" in data


def test_hitl_submit_verification_and_corrections():
    # 1. Upload document
    r_up = client.post(
        "/api/documents/upload",
        files={"file": ("deed.pdf", b"%PDF-1.4 test deed", "application/pdf")},
        params={"auto_pipeline": False},
    )
    assert r_up.status_code == 201
    doc_id = r_up.json()["id"]

    # Seed mock extraction
    from app.services.document_service import _IN_MEMORY_STORE
    _IN_MEMORY_STORE[doc_id]["extraction_result"] = {
        "document_id": doc_id,
        "document_type": {"value": "SALE_DEED", "confidence": 0.95},
        "fields": [
            {"name": "survey_number", "value": "45/2b", "confidence": 0.8, "status": "EXTRACTED"},
            {"name": "vendor_name", "value": "Ramesh Kumar", "confidence": 0.9, "status": "EXTRACTED"},
        ],
    }

    # 2. Submit HITL review with 1 verified and 1 corrected field
    payload = {
        "decision": "APPROVED",
        "reviewer_name": "R. Sharma",
        "reviewer_designation": "Revenue Inspector",
        "review_notes": "Survey number capitalization corrected, verified against physical sub-registrar records.",
        "field_actions": [
            {
                "field_name": "vendor_name",
                "action": "VERIFIED",
                "original_value": "Ramesh Kumar",
                "corrected_value": None,
                "comment": "Name matches Aadhaar and prior deed",
            },
            {
                "field_name": "survey_number",
                "action": "CORRECTED",
                "original_value": "45/2b",
                "corrected_value": "45/2B",
                "comment": "Sub-division B uppercase as per RTC",
            },
        ],
    }

    r_post = client.post(f"/api/documents/{doc_id}/hitl/review", json=payload)
    assert r_post.status_code == 200
    res = r_post.json()
    assert res["status"] == "APPROVED"
    assert res["reviewer_name"] == "R. Sharma"
    assert "vendor_name" in res["verified_fields"]
    assert "survey_number" in res["corrected_fields"]
    assert res["corrected_fields"]["survey_number"]["corrected"] == "45/2B"

    # 3. Verify extraction_result was updated with ground truth
    ext = _IN_MEMORY_STORE[doc_id]["extraction_result"]
    survey_f = next(f for f in ext["fields"] if f["name"] == "survey_number")
    assert survey_f["value"] == "45/2B"
    assert survey_f["status"] == "CORRECTED_BY_OFFICER"
    assert survey_f["confidence"] == 1.0

    # 4. Verify document status changed to CERTIFIED
    doc_meta = _IN_MEMORY_STORE[doc_id]
    assert doc_meta["status"] == "CERTIFIED"
