# Architecture — Land Record Digitization System

## 1. Overview

AI-powered pipeline to digitize multilingual Indian land records (handwritten / scanned / printed PDF & images) into structured fields and validate against business rules, mock DB and cadastral GIS.

**Prototype constraints:** Runnable on developer laptop, local storage, mock data only — no real government API integration.

## 2. System Diagram

```
[ Next.js Dashboard ]  ←→  [ FastAPI /api/* ]  ←→  [ PostgreSQL+PostGIS ]
        │                        │
        │                   [ Redis + Celery Workers ]
        │                        │
        └───────────── [ Local Storage / data/* ]  (abstracted → S3 later)
```

**Core pipeline (staged):**

```
Upload → PDF/Image Conversion → Preprocessing (OpenCV) → Triage → Language Detection
→ Doc-Type Detection → Handwriting Detection → OCR Router
→ Printed OCR / Regional OCR / Handwriting OCR → Fusion → Confidence Scoring
→ Field Extraction → Land-Specific Normalization → Validation Engine
→ DB Cross-Check → GIS/Cadastral Validation → Human Review → Approval → Audit Trail
```

Each box is a replaceable service in `backend/app/services/`.

## 3. Module Map

### Frontend `frontend/`

- `app/` — Next.js App Router pages (`page.tsx`, `layout.tsx`)
- `components/ui/` — primitive UI (Card, Badge, Button)
- `components/layout/` — Header, Sidebar
- `components/dashboard/` — StatusCard, PipelineOverview
- `services/api.ts` — typed fetch client for backend
- `types/index.ts` — shared TypeScript types mirroring Pydantic schemas
- `hooks/` — React hooks (`useHealth`)

### Backend `backend/app/`

- `main.py` — FastAPI factory, CORS, router mount, logging setup
- `core/config.py` — `pydantic-settings` env config
- `core/logging.py` — structured logging, request middleware
- `api/router.py` — aggregates `/api/*` routers
- `api/health.py` — `GET /api/health`
- `schemas/` — Pydantic request/response models (typed contracts)
- `models/` — SQLAlchemy ORM (PostGIS-ready, Stage 4)
- `services/` — business logic boundaries:
  - `preprocessing/` (Stage 1)
  - `ocr/` (Stage 2) — router, fusion, confidence
  - `extraction/` (Stage 3) — NER + regex for Indian fields
  - `validation/` (Stage 4) — rule engine
  - `gis/` (Stage 4) — PostGIS + GeoJSON
- `workers/celery_app.py` — Celery app, tasks registered per stage
- `utils/storage.py` — `StorageBackend` protocol (`LocalStorage` now, `S3Storage` later)

### Data `data/`

- `samples/` — sample PDFs/images + sample GeoJSON parcels (committed)
- `uploads/`, `processed/`, `outputs/` — gitignored, runtime only

### Infra

- `docker-compose.yml` — `db` (postgis), `redis`, `backend`, `frontend`
- `backend/Dockerfile`, `frontend/Dockerfile` — dev + prod targets

## 4. API Contracts

See `docs/api-contracts.md`. All endpoints use `API_V1_PREFIX=/api`, typed Pydantic schemas, consistent error envelope:

```json
{ "detail": "...", "code": "VALIDATION_ERROR" }
```

## 5. Configuration

All via `.env` → `core/config.py`. No secrets in code. `.env.example` documents every key.

Key decisions:
- `STORAGE_BACKEND=local` abstraction allows cloud swap without code change.
- `DATABASE_URL` and `REDIS_URL` overridable for Docker vs local.
- `CORS_ORIGINS` allowlist.

## 6. Logging & Observability

- `core/logging.py` configures `uvicorn` + app loggers with level from env.
- JSON-friendly format for future aggregation.
- Request logging middleware (Stage 1+ adds request-id, latency).
- Health endpoint doubles as liveness probe for Docker/K8s.

## 7. Security (Prototype)

- Local-only processing, files stay in `data/` or Docker volume.
- RBAC + audit log tables scaffolded in `models/` (Stage 5).
- Upload validation (MIME, size, extension) — placeholder in Stage 0, enforced Stage 1.
- `.env` never committed.

## 8. Land Record Fields (target schema)

```
owner_name, survey_number, khata_number, area, village, district, taluk, state,
mutation_number, mutation_date, land_type, document_type, language,
source_document, ocr_confidence
```

Typed in `schemas/` and mirrored in `frontend/types/`.

## 9. Stage Gating

| Stage | Scope | Exit Criteria |
|-------|-------|---------------|
| 0 | Foundation (this doc) | `GET /api/health` + dashboard shell + `docker compose up` green |
| 1 | Upload & preprocessing | PDF→image, OpenCV, preview, tests |
| 2 | OCR pipeline | Triage + router + fusion + confidence |
| 3 | Extraction | Field NER, normalization |
| 4 | Validation | Rules + mock DB + PostGIS |
| 5 | Human loop | Review queue, approval, audit, RBAC |

No stage may claim real gov integration; use mocks and sample GeoJSON.

## 10. Testing Strategy

- Backend: `pytest` + `httpx` for API, unit tests per service.
- Frontend: `eslint` + `npm run build` + Playwright (Stage 1+).
- Each stage independently testable; CI can run `pytest` and `build` in isolation.
