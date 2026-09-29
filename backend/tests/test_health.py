from fastapi.testclient import TestClient

from app.core.config import settings
from app.main import app

client = TestClient(app)


def test_health_status_ok():
    resp = client.get(f"{settings.api_v1_prefix}/health")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "ok"
    assert data["service"] == "land-record-digitization"


def test_health_has_version_and_env():
    resp = client.get(f"{settings.api_v1_prefix}/health")
    data = resp.json()
    assert "version" in data
    assert "environment" in data
    assert data["version"] == settings.app_version
    assert data["environment"] == settings.app_env


def test_root_returns_docs_hint():
    resp = client.get("/")
    assert resp.status_code == 200
    assert "health" in resp.json()


def test_openapi_available():
    resp = client.get("/openapi.json")
    assert resp.status_code == 200
    schema = resp.json()
    assert "openapi" in schema
    assert "/api/health" in str(schema)


def test_docs_available():
    resp = client.get("/docs")
    assert resp.status_code == 200
    assert "swagger" in resp.text.lower()


def test_cors_headers_present():
    resp = client.get(
        f"{settings.api_v1_prefix}/health",
        headers={"Origin": "http://localhost:3000"},
    )
    assert resp.status_code == 200
    # CORSMiddleware should echo allowed origin
    assert "access-control-allow-origin" in {k.lower() for k in resp.headers.keys()}
