# AI-Powered Multimodal Land Record Digitization & Validation System

Converts handwritten, scanned and printed multilingual Indian land records into structured digital data and validates against rules, mock DB and cadastral/GIS data.

> **Stage 0 — Project Architecture and Foundation** — runnable skeleton only. No OCR/GIS/AI yet.

## Architecture

See `docs/architecture.md` for the full pipeline and `docs/api-contracts.md` for API spec.

```
Document Upload → PDF/Image Conversion → Image Preprocessing → Triage → Language/Type/Handwriting Detection
→ OCR Router → Fusion → Confidence → Field Extraction → Normalization → Validation → DB Cross-Check
→ GIS Validation → Human Verification → Approval → Audit Trail
```

**Stack:** Next.js 14 / React, FastAPI + Python 3.12, **MongoDB** (migrated from PostgreSQL/PostGIS), OpenCV/PaddleOCR/TrOCR (Stage 2+), Leaflet. Background jobs currently **disabled** (Redis/Celery removed, sync processing for prototype).

## Project Structure

```
sih/
├── frontend/          # Next.js dashboard
├── backend/           # FastAPI + services
├── data/              # samples / uploads / processed / outputs
├── models/            # local model weights (gitignored)
├── scripts/           # setup helpers
├── docs/              # architecture + contracts
└── docker-compose.yml # mongo, backend, frontend
```

## Quick Start (Development)

### 1. Clone & env
```powershell
copy .env.example .env
# edit .env if needed — MONGODB_URL defaults to mongodb://localhost:27017
```

### 2. Backend (local, without Docker)
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
# http://localhost:8000/api/health
# http://localhost:8000/docs
```

MongoDB is optional for Stage 0 health check. If MongoDB is not running, health endpoint still returns `ok` (DB check is lazy).

### 3. Frontend
```powershell
cd frontend
npm install
npm run dev
# http://localhost:3000
```

### 4. Full stack via Docker (MongoDB + backend + frontend)
```powershell
docker compose up --build
# backend: http://localhost:8000
# frontend: http://localhost:3000
# mongo: localhost:27017  (user: admin / pass: admin, db: land_records)
```

No Redis required. Background jobs run synchronously in prototype; re-add Redis/Celery later via `backend/app/workers/celery_app.py:1` stub.

## API

| Method | Path | Description |
|--------|------|-------------|
| GET | `/api/health` | Service health check |

```json
// GET /api/health
{ "status": "ok", "service": "land-record-digitization", "version": "0.1.0", "environment": "development" }
```

## Testing

```powershell
# backend
cd backend
pytest -v

# frontend
cd frontend
npm run lint
npm run build
```

## Stage Roadmap

- **Stage 0 (current):** Foundation — FastAPI + Next.js shells, health endpoint, Docker (MongoDB), env, storage abstraction, logging.
- **Stage 1:** Document ingestion & preprocessing — upload, PDF→image, OpenCV pipeline, preview. Store metadata in MongoDB `documents` collection.
- **Stage 2:** OCR pipeline — triage, language/type detection, PaddleOCR/TrOCR router, fusion, confidence.
- **Stage 3:** Field extraction & normalization — Indian land-record NER, rule-based + transformer extraction.
- **Stage 4:** Validation — rule engine, mock DB cross-check, **MongoDB GeoJSON** for GIS validation (2dsphere index).
- **Stage 5:** Human-in-the-loop — review queue, approval, audit trail, role-based access.

## Design Principles

Modular services, typed Pydantic schemas, env-driven config, storage abstraction (`LocalStorage` → S3 later), structured logging, low-confidence → human review, replaceable AI models.

## Security Notes (prototype)

- Local processing only, no external gov API calls (mock DB + sample GeoJSON in later stages).
- Secrets via `.env`, never committed.
- Audit log & RBAC scaffolding ready for Stage 5 (MongoDB collections).

## License

Prototype for SIH — not for production use without security hardening.
