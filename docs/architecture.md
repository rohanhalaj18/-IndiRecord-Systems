# Architecture — Land Record Digitization System

## 1. Overview

AI-powered pipeline to digitize multilingual Indian land records (handwritten / scanned / printed PDF & images) into structured fields and validate against business rules, mock DB and cadastral GIS.

**Prototype constraints:** Runnable on developer laptop, local storage, mock data only — no real government API integration.

**Database:** **MongoDB** (migrated from PostgreSQL+PostGIS). GIS now uses MongoDB native GeoJSON + `2dsphere` indexes (see §3). Redis/Celery removed for now — sync processing.

## 2. System Diagram

```
[ Next.js Dashboard ]  ←→  [ FastAPI /api/* ]  ←→  [ MongoDB ]
        │                        │
        │                   [ Background Tasks — stub, sync for now ]
        │                        │
        └───────────── [ Local Storage / data/* ]  (abstracted → S3 later)
```

**Core pipeline (staged):**

```
Upload → PDF/Image Conversion → Preprocessing (OpenCV) → Triage → Language Detection
→ Doc-Type Detection → Handwriting Detection → OCR Router
→ Printed OCR / Regional OCR / Handwriting OCR → Fusion → Confidence Scoring
→ Field Extraction → Land-Specific Normalization → Validation Engine
→ DB Cross-Check (MongoDB) → GIS/Cadastral Validation (MongoDB GeoJSON) → Human Review → Approval → Audit Trail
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
- `core/config.py` — `pydantic-settings` env config (now `MONGODB_URL`, `MONGODB_DB`)
- `core/database.py` — Motor (async) + PyMongo (sync) client helpers, `ping_mongo()`
- `core/logging.py` — structured logging, request middleware
- `api/router.py` — aggregates `/api/*` routers
- `api/health.py` — `GET /api/health` (liveness; DB is lazy, not required for Stage 0)
- `schemas/` — Pydantic request/response models (typed contracts)
- `models/` — Pydantic/MongoDB document schemas (no SQLAlchemy). Stage 4+ defines collections:
  - `documents` — upload metadata + processing status
  - `land_records` — extracted fields + `geometry: GeoJSON` (2dsphere)
  - `validation_results`
  - `audit_logs`
  - `users / roles`
- `services/` — business logic boundaries:
  - `preprocessing/` (Stage 1)
  - `ocr/` (Stage 2) — router, fusion, confidence
  - `extraction/` (Stage 3) — NER + regex for Indian fields
  - `validation/` (Stage 4) — rule engine + MongoDB cross-check
  - `gis/` (Stage 4) — MongoDB GeoJSON queries (`$geoWithin`, `$near`) + Leaflet on frontend
- `workers/celery_app.py` — stub (Redis/Celery removed). Future: FastAPI `BackgroundTasks` or re-add Celery with Redis/Mongo broker.
- `utils/storage.py` — `StorageBackend` protocol (`LocalStorage` now, `S3Storage` later)

### Data `data/`

- `samples/` — sample PDFs/images + sample GeoJSON parcels (committed). GeoJSON will be seeded into MongoDB `land_records` in Stage 4.
- `uploads/`, `processed/`, `outputs/` — gitignored, runtime only

### Infra

- `docker-compose.yml` — `mongo:7` (healthcheck `mongosh ping`), `backend`, `frontend`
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
- `MONGODB_URL` / `MONGODB_DB` overridable for Docker (`mongo:27017`) vs local (`localhost:27017`).
- `CORS_ORIGINS` allowlist.
- Redis/Celery vars removed; to re-enable, add `CELERY_BROKER_URL` and `redis` service back to `docker-compose.yml:1`.

## 6. MongoDB Design (Post-Migration)

- **Why MongoDB:** Flexible schema for heterogeneous land records, native GeoJSON, horizontal scaling, simpler prototype without PostGIS extension.
- **GIS:** Store cadastral parcels as GeoJSON `geometry` field; create `2dsphere` index: `db.land_records.createIndex({geometry:"2dsphere"})`. Query with `$geoIntersects`, `$geoWithin`.
- **Land record fields** map 1:1 to Pydantic document (see §8). Future: use Beanie ODM or direct Motor collections.
- **Connection:** `core/database.py:1` lazy `AsyncIOMotorClient`. Health check via `ping_mongo()` (not required for Stage 0 liveness).
- **Migrations:** No Alembic; use `mongosh` scripts or `motor` index setup in Stage 4 `scripts/seed_mongo.py`.

## 7. Logging & Observability

- `core/logging.py` configures `uvicorn` + app loggers with level from env.
- JSON-friendly format for future aggregation.
- Request logging middleware (Stage 1+ adds request-id, latency).
- Health endpoint doubles as liveness probe for Docker/K8s.

## 8. Security (Prototype)

- Local-only processing, files stay in `data/` or Docker volume.
- RBAC + audit log collections scaffolded in `models/` (Stage 5).
- Upload validation (MIME, size, extension) — placeholder in Stage 0, enforced Stage 1.
- `.env` never committed.

## 9. Land Record Fields (target schema)

```
owner_name, survey_number, khata_number, area, village, district, taluk, state,
mutation_number, mutation_date, land_type, document_type, language,
source_document, ocr_confidence, geometry (GeoJSON)
```

Typed in `schemas/` / `models/` and mirrored in `frontend/types/`. `geometry` stored natively as GeoJSON in MongoDB.

## 10. Stage Gating

| Stage | Scope | Exit Criteria |
|-------|-------|---------------|
| 0 | Foundation (this doc) | `GET /api/health` + dashboard shell + `docker compose up` green (MongoDB) |
| 1 | Upload & preprocessing | PDF→image, OpenCV, preview, MongoDB `documents` collection, tests |
| 2 | OCR pipeline | Triage + router + fusion + confidence |
| 3 | Extraction | Field NER, normalization → land_records |
| 4 | Validation | Rules + MongoDB cross-check + GeoJSON 2dsphere GIS |
| 5 | Human loop | Review queue, approval, audit, RBAC |

No stage may claim real gov integration; use mocks and sample GeoJSON seeded into MongoDB.

## 11. Testing Strategy

- Backend: `pytest` + `httpx` for API, unit tests per service. MongoDB tests use `mongomock` or testcontainers in Stage 4+.
- Frontend: `eslint` + `npm run build` + Playwright (Stage 1+).
- Each stage independently testable; CI can run `pytest` and `build` in isolation.
