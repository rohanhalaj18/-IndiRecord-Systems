# AI-Powered Multimodal Land Record Digitization & Validation System
## Software Engineering Guide — For Developers

**Version:** 1.0 — Stage 7 Complete  
**Date:** September 23, 2026  
**Stack:** Next.js 14 + FastAPI (Python 3.12) + MongoDB + OpenCV + PyMuPDF + Transformers (TrOCR)  
**Repo:** `sih/` — `git` with `main`, `feature/*` branches

---

# 1. What This Project Does (Simple Words)

Indian land records exist as **handwritten, scanned, printed PDFs and images** in many languages (English, Kannada, Hindi, Tamil, Telugu, etc.). They contain:
- Owner name, survey number, khata number, area, village/taluk/district/state, mutation info, land type.

This system turns those papers into **structured digital data** and checks if the data makes sense.

**No real government API is called.** For the hackathon prototype we use:
- Local file storage (`data/`)
- Mock land database (in-memory + MongoDB)
- Sample GeoJSON parcels for map checks later
- All processing runs on your laptop (no cloud).

**User flow:**
1. User uploads PDF/JPG/PNG/TIFF on the dashboard.
2. Backend saves file with a unique name (never trusts user filename).
3. Preprocessing cleans the image but **never destroys** the original.
4. Triage decides: printed vs handwritten vs regional, language, quality, orientation.
5. OCR reads text (PaddleOCR / Tesseract / TrOCR) and fusion picks the best result.
6. Extraction pulls fields like `owner_name` with confidence.
7. (Next: validation vs mock DB + GIS, human review, approval, audit trail.)

---

# 2. Tech Stack

| Layer | Tech | Why |
|-------|------|-----|
| Frontend | Next.js 14 (App Router), React 18, TypeScript, TailwindCSS | Fast, clean dashboard, responsive |
| Backend | Python 3.12, FastAPI, Pydantic, Uvicorn | Typed APIs, auto docs at `/docs`, async |
| CV / AI | OpenCV (headless 4.10), PyMuPDF 1.24 (PDF→image), Pillow, Transformers 4.44 + PyTorch 2.4 (TrOCR), numpy | Local, no paid APIs |
| OCR | PaddleOCR (printed/regional), Tesseract (fallback), TrOCR `microsoft/trocr-base-handwritten` (handwritten), Fallback mock | Router picks per triage |
| DB | MongoDB 7 (Motor async + PyMongo sync) via `MONGODB_URL` | Flexible JSON, GeoJSON `2dsphere` later |
| Jobs | Sync `BackgroundTasks` for prototype (Redis/Celery removed, stub `app/workers/celery_app.py`) | No extra infra for Stage 0-7 |
| Storage | `LocalStorage` (`data/uploads/`, `data/processed/`, `data/debug/`, `data/handwriting/`) abstracted via `StorageBackend` → S3 later |
| Infra | Docker Compose (`mongo`, `backend`, `frontend`), `.env` config | One command `docker compose up --build` |
| Tests | `pytest` + `httpx` (backend), `next lint` + `next build` (frontend) | Each stage independently testable |

---

# 3. Project Structure

```
sih/
├─ frontend/                 # Next.js
│  ├─ app/
│  │  ├─ layout.tsx          # Root HTML, metadata
│  │  ├─ page.tsx            # Dashboard (health, pipeline, → /documents)
│  │  ├─ documents/
│  │  │  ├─ page.tsx         # Upload page (drag&drop, list with View/Delete)
│  │  │  └─ [id]/
│  │  │     ├─ page.tsx      # Detail: preprocess vs original, triage flow, OCR viewer, fusion, extraction table
│  │  │     └─ debug/page.tsx# Preprocessing debug: 5 variants with scores
│  │  └─ handwriting/page.tsx# TrOCR single-line crop uploader
│  ├─ components/
│  │  ├─ ui/Card, Badge, Button
│  │  ├─ layout/Header, Sidebar (pipeline nav)
│  │  ├─ documents/UploadDropzone, DocumentList
│  │  ├─ triage/TriageFlow (vertical flow)
│  │  ├─ ocr/OcrViewer (boxes overlay, confidence)
│  │  ├─ fusion/FusionView (Engine A/B/C → Fusion)
│  │  └─ extraction/ExtractionTable (field→value, confidence)
│  ├─ services/api.ts        # Typed fetch client (health, documents, preprocess, triage, ocr, fusion, extraction, handwriting)
│  ├─ types/index.ts         # Document, TriageResponse, OcrResponse, FusionResponse, FieldResult
│  └─ hooks/useHealth.ts
├─ backend/
│  ├─ app/
│  │  ├─ main.py             # FastAPI factory, CORS, lifespan, include_router(/api)
│  │  ├─ core/config.py      # pydantic-settings (env → settings), upload limits, OCR/TrOCR/preprocess thresholds
│  │  ├─ core/database.py    # Motor Async + PyMongo sync, get_mongo_db(), ping_mongo()
│  │  ├─ core/logging.py     # Structured logging
│  │  ├─ api/                # Routers (all under /api)
│  │  │  ├─ health.py        # GET /health
│  │  │  ├─ documents.py     # upload/list/get/delete
│  │  │  ├─ preprocessing.py # POST /{id}/preprocess?profile, GET /image/{variant}/{page}, GET /preprocess/debug
│  │  │  ├─ triage.py        # POST/GET /{id}/triage
│  │  │  ├─ ocr.py           # POST/GET /{id}/ocr
│  │  │  ├─ fusion.py        # POST/GET /{id}/ocr/fuse
│  │  │  ├─ handwriting.py   # POST /ocr/handwriting, GET /ocr/handwriting/info
│  │  │  └─ extraction.py    # POST/GET /{id}/extract
│  │  ├─ schemas/            # Pydantic request/response (typed contracts)
│  │  │  ├─ document.py, health.py, preprocessing.py, triage.py, ocr.py, fusion.py, extraction.py
│  │  ├─ models/             # Mongo document schemas (placeholder, Beanie later)
│  │  ├─ services/
│  │  │  ├─ document_service.py    # Validation (MIME/ext/size, sanitize, uuid), Mongo + in-memory fallback
│  │  │  ├─ preprocessing/
│  │  │  │  ├─ analyzer.py         # ImageQualityAnalyzer
│  │  │  │  ├─ scorer.py           # PreprocessingScorer (OCR-suitability)
│  │  │  │  ├─ variants.py         # 5 candidates
│  │  │  │  ├─ adaptive_pipeline.py# ANALYSIS → VARIANTS → SCORING → BEST
│  │  │  │  ├─ pipeline.py         # Wrapper delegates to adaptive (legacy kept)
│  │  │  │  ├─ pdf_renderer.py     # fitz PDF→BGR
│  │  │  │  └─ transforms.py       # deskew, denoise, CLAHE, binarize (conservative)
│  │  │  ├─ triage/
│  │  │  │  ├─ detectors.py        # Language, Handwriting, Quality, DocType, Orientation
│  │  │  │  └─ service.py          # triage_document()
│  │  │  ├─ ocr/
│  │  │  │  ├─ interfaces.py       # OcrAdapter ABC
│  │  │  │  ├─ adapters.py         # Paddle, Tesseract, Regional, Handwriting, Fallback, Router
│  │  │  │  ├─ handwriting_service.py # TrOCR (line detection + VisionEncoderDecoder)
│  │  │  │  ├─ fusion.py           # OCRFusionService (IoU, weighted confidence)
│  │  │  │  └─ service.py          # run_ocr(), get_ocr_result()
│  │  │  └─ extraction/
│  │  │     ├─ dictionaries.py     # Survey/khata/area/mutation/land_type dicts
│  │  │     ├─ patterns.py         # Regex for 11 fields
│  │  │     └─ service.py          # extract_land_record() hybrid
│  │  ├─ workers/celery_app.py     # Stub (no Redis)
│  │  └─ utils/storage.py          # LocalStorage (Path traversal guard, project root resolve)
│  ├─ tests/                 # pytest, each stage isolated
│  │  ├─ test_health.py, test_documents.py, test_preprocessing.py, test_triage.py, test_ocr.py, test_fusion.py, test_handwriting.py, test_extraction.py
│  ├─ requirements.txt
│  ├─ Dockerfile
│  └─ pyproject.toml
├─ data/
│  ├─ samples/               # Sample PDFs/images + parcels.geojson (committed)
│  ├─ uploads/               # Runtime uploads (gitignored, .gitkeep kept)
│  ├─ processed/             # Best variant per page (gitignored)
│  ├─ debug/                 # All 5 variants per page (gitignored)
│  ├─ outputs/               # Future final outputs
│  ├─ handwriting/           # TrOCR fine-tune dataset
│  │  ├─ train/images + labels.tsv
│  │  ├─ validation/images + labels.tsv
│  │  └─ test/images + labels.tsv
├─ models/                   # Local weights (gitignored, README only)
├─ scripts/
│  ├─ setup.ps1 / setup.sh   # venv + npm install
│  └─ train_trocr.py         # TrOCR fine-tune template (validate-only, dry-run, no auto-train)
├─ docs/
│  ├─ Software_Engineering_Guide.md (this file)
│  ├─ architecture.md
│  ├─ api-contracts.md
│  └─ handwriting_dataset.md # Dataset spec
├─ .env.example              # All env vars documented
├─ docker-compose.yml        # mongo + backend + frontend
└─ README.md
```

---

# 4. Architecture

## 4.1 System Overview

```mermaid
flowchart LR
  U[User Browser] --> FE[Next.js Dashboard]
  FE -->|REST /api/*| BE[FastAPI]
  BE --> ST[Local Storage data/]
  BE --> DB[(MongoDB land_records)]
  BE --> PP[Preprocessing Adaptive]
  PP --> TR[Triage Detectors]
  TR --> OCR[OCR Router]
  OCR --> FU[Fusion]
  FU --> EX[Extraction]
  EX --> |Future| VA[Validation + GIS]
  VA --> HU[Human Review]
```

## 4.2 Pipeline (Stages 0-7, Incremental)

```mermaid
flowchart TD
  A[Document Upload] --> B[PDF/Image Conversion]
  B --> C[Image Preprocessing — Adaptive]
  C --> D[Document Triage]
  D --> E[Language Detection]
  E --> F[Doc Type / Handwriting / Quality / Orientation]
  F --> G[OCR Router]
  G --> H[Printed Paddle / Regional / Handwriting TrOCR / Tesseract Fallback]
  H --> I[OCR Fusion — IoU + Weighted Confidence]
  I --> J[Field Extraction — Regex+Rules+Dict+NLP]
  J --> K[Future: Validation Engine]
  K --> L[Future: DB Cross-Check]
  L --> M[Future: GIS Cadastral]
  M --> N[Future: Human Verification]
  N --> O[Approval + Audit Trail]
```

**Key rule:** Each stage is independently testable. No stage invents government data. Low confidence → human review (later).

## 4.3 Module Map

- `main.py` creates `FastAPI` with `lifespan`, `CORS` from `config.cors_origins_list`, mounts `api_router` at `API_V1_PREFIX=/api`, serves `/docs`, `/redoc`, `/openapi.json`.
- `core/config.py` `Settings(BaseSettings)` reads `.env` (never commit `.env`), `effective_mongodb_url` handles `DATABASE_URL` alias, `allowed_extensions_list` split, `cors_origins_list`.
- `utils/storage.py` `LocalStorage` — `base = Path(storage_path)` resolved to project root (`sih/`) when relative, `save()` creates parent, `_full()` checks `startswith(base)` to block `../` traversal.
- `document_service.py` — `create_document()` sanitizes `Path(name).name` → `re.sub` `[^a-zA-Z0-9._-]` → limit 120, `uuid.hex + ext`, validates `ext in allowed`, `mime in MIME_MAP` (allows `octet-stream`), `size <= 20 MB`, `storage.save()`, dual-write `_IN_MEMORY_STORE` + Mongo `documents` (fallback when `PYTEST_CURRENT_TEST` → memory only for offline CI).
- `preprocessing` — new adaptive: `analyzer.analyze_image_quality()` → `variants.generate_variants()` (5) → `scorer.score_variant()` → `select_best_variant()` (see §5.3).
- `triage` — 5 detectors each `detect(image) → (value, confidence, reason)` with isolated `try/except`, `service.triage_document()` picks `recommended_ocr = handwritten if hw>0.75 else regional if lang in kn/hi… else printed`.
- `ocr` — `OcrAdapter` ABC, `OcrRouter.select(recommended)`, `service.run_ocr()` loads `processed` if exists else renders PDF, runs router, stores `ocr_result`.
- `fusion` — `OCRFusionService` groups boxes by `IoU 0.4`, `confidence = wmean(weighted) + agreement*0.05 - distinct*0.10`.
- `extraction` — hybrid on `fused_text`, per-field `value + confidence + source + method`, dictionaries configurable.

## 4.4 Storage Abstraction

`StorageBackend` protocol: `save(bytes, rel)`, `get(rel)`, `delete(rel)`, `exists(rel)`. `LocalStorage` now, `S3Storage` later via `STORAGE_BACKEND` env.

Layout:
- `data/uploads/{uuid}.ext` — original (never modified)
- `data/processed/{id}/page_{n}_original.png` (rendered) + `page_{n}_processed.png` (best variant, backwards compat)
- `data/debug/{id}/page_{n}_{variant}.png` — all 5 variants (`original`, `grayscale`, `contrast`, `light_denoise`, `adaptive_threshold`, `illumination`)

## 4.5 Database

MongoDB `land_records` with collections (future):
- `documents` — upload metadata + `preprocess_pages`, `triage_result`, `ocr_result`, `fusion_result`, `extraction_result`, `geometry: GeoJSON` (2dsphere index `db.land_records.createIndex({geometry:"2dsphere"})`)
- No SQLAlchemy after migration from PostgreSQL/PostGIS; `models/__init__.py` holds Pydantic placeholders.

---

# 5. How Each Stage Works

## Stage 0 — Foundation
- `GET /api/health` → `{status:ok, service:land-record-digitization, version, environment}`
- Next.js shell polling health every 15s, `docker compose up --build` (mongo 27017, backend 8000, frontend 3000)
- Tests: `pytest`, `next build`

## Stage 1 — Upload & Management
- **Validation:** ext allowlist `.pdf,.png,.jpg,.jpeg,.tiff,.tif`, MIME map, size 20 MB, sanitize `re.sub`, `uuid` filename, `storage._full` traversal guard.

## Stage 2 — Adaptive Preprocessing (Reworked)

**Old (removed):** `grayscale → denoise(h=10) → CLAHE → binarize` always → destroyed thin strokes, Kannada matras, faded text.

**New:**
1. **Preserve** `original` untouched.
2. **Analyze** `analyzer.py` → `{width,height,brightness 0-255, contrast std, sharpness Laplacian var, noise median-diff, skew_angle, dynamic_range, background_variation 3×3, resolution}`
3. **Conservative base:** `orientation` via EXIF only if present; `deskew` only if `|skew|≥0.5°` (config `PREPROCESS_DESKEW_THRESHOLD`), single `warpAffine` with `BORDER_REPLICATE`.
4. **Do NOT always denoise** — `should_denoise()` only if `noise>0.08`; use light `medianBlur(3)` + mild `CLAHE clip 1.5` (not `fastNlMeans h=10`).
5. **Do NOT always binarize** — `should_binarize()` returns `False` for `handwritten` or `contrast<30` or `noise>0.15` or `sharpness<30`; else `contrast>45 && dr>120`.
6. **Generate 5 variants** `variants.py`:
   - `original` — copy
   - `grayscale` — `BGR→GRAY→BGR`
   - `contrast` — `GRAY + CLAHE clip 2.0` (conservative)
   - `light_denoise` — `median 3 + CLAHE 1.5`
   - `adaptive_threshold` — `adaptive Gaussian block 11 C2` or Otsu
   - `illumination` — optional if `background_variation>12` (median 51 background normalization)
7. **Score** `scorer.py` → `score_variant()` weighted: `contrast 0.25 + sharpness 0.25 + bw_balance 0.15 + connectedComponents 0.15 + region 0.10 + ocrSample 0.10`, binary `adaptive_threshold` penalized `-0.15` for handwriting, `Tesseract` sample if available else heuristic.
8. **Select** `select_best_variant()` max score; `HANDWRITTEN` profile penalizes `threshold` extra.
9. **Store** best as `processed/page_xxx_processed.png`, all variants under `debug/`.

## Stage 3 — Triage
- `LanguageDetector` — filename hint `_kn`→`kn 0.85` else `en 0.52` low fallback (OCR text will correct later).
- `HandwritingDetector` — contours `>50px`, `var(aspect)`, `solidity`, `n` → `prob 0.30-0.60` for mixed, capped `≤0.40` if `solidity>0.80 && var<0.9` (printed), `≥0.70` if `var>1.8 || solidity<0.50`.
- `QualityAnalyzer` — `blur lap_var/500 + contrast std/64 + brightness distance from 0.5`.
- `DocumentTypeClassifier` — `morphOpen 40×1 / 1×40` → `h_sum`, `v_sum` → `table grid → land_record 0.96`.
- `OrientationDetector` — EXIF or `minAreaRect` deskew angle.
- Router `handwritten if hw>0.75 else regional if lang in kn/hi… else printed`.

## Stage 4 — OCR
- Router picks engine; each adapter `recognize(image, language, page)` returns `[{text, confidence, bbox[4], page, engine, language}]`
- `PaddleOcrAdapter` tries `PaddleOCR(lang)` else fallback; `TesseractAdapter` via `pytesseract.image_to_data` else fallback; `FallbackOcrAdapter` deterministic mock via `hash(language,x,y,page)` picking from `snippets_en/kn/hi` (now `Test Owner 1` / `ಪರೀಕ್ಷಾ ಮಾಲೀಕ`).

## Stage 5 — Handwriting TrOCR
- `handwriting_service.py` — `detect_text_lines()` dilate `40×3`, `handwriting_service.recognize()` batch `TrOCRProcessor + VisionEncoderDecoderModel.from_pretrained("microsoft/trocr-base-handwritten")` on `device auto` (cuda→cpu), fallback mock if `torch` missing.
- `POST /api/ocr/handwriting` single crop → `{text, confidence, model:"trocr"}`, replaceable via `TROCR_MODEL_NAME` env → `models/trocr-handwriting-landrecords`.

## Stage 6 — Fusion
- `OCRFusionService` groups boxes `IoU 0.4`, normalized text `lower().split()`, `agreement = count(most_common)`, `distinct = len(set)`, `disagreement = distinct>1`, `fused_bbox = mean`.
- `fused_confidence = wmean(weighted paddle 1.0, tesseract 0.9, handwritten 1.1) + agreement*0.05 - distinct*0.10` → `clip 0.05-0.98`, `status HIGH (agree≥2 & conf≥0.80) / MEDIUM / LOW / CONFLICT`.

## Stage 7 — Extraction
- Input `fused.fused_text` (or `ocr` fallback), `dictionaries.py` (survey/khata/area units etc.), `patterns.py` regex (survey `123/4A`, khata, area `2.5 + unit`, village/taluk/district/state, mutation date `DD/MM/YYYY`, land_type dict, owner `Owner: + [A-Z][a-z]{1,3}` + light NLP).
- Each field `{value, confidence 0-1, source snippet, method regex|dictionary|rule|nlp|none, unit?}`, `area` has `unit` canonical via `UNIT_ALIASES`, `overall_confidence = mean(fields)`.

---

# 6. GitHub Rules

## Branches
- `main` — protected, always deployable, `docker compose up` green, `pytest` 77+ passes, `next build` passes.
- `feature/*` — e.g. `feature/preprocessing-adaptive`, `feature/triage`, `feature/ocr-fusion`. One feature per branch, rebased onto `main`.
- No direct push to `main` — always via PR.

## Commits
- Conventional: `feat:`, `fix:`, `docs:`, `refactor:`, `test:` + concise imperative. Example: `feat: adaptive preprocessing with 5 variants`.
- Atomic commits, no secrets (`.env` never committed, only `.env.example`).
- Before commit: `pytest -q`, `npm run lint`, `npm run build` locally.

## Pull Requests
1. Create PR from `feature/*` → `main`, template: **What, Why, How tested, Screenshots**.
2. CI must pass (future: GitHub Actions `pytest` + `build`).
3. Required review: 1 approver, no `CONFLICT`, health `GET /api/health` checked.
4. Squash and merge, delete branch.
5. Version bump via `scripts/setup` if needed.

## Code Review Checklist
- Typed Pydantic schemas for every endpoint?
- Env-driven config, no hardcoded secrets?
- `try/except` per detector/adapter, logs with `logger`?
- Storage `LocalStorage._full()` used (no `open(user_path)`)?
- New background job? If Redis re-added, document in `docker-compose.yml`.
- Frontend uses `services/api.ts` typed client, not raw `fetch` scattered?

## Secrets & Security
- `.env` gitignored, `.env.example` documents every key.
- Land records sensitive → local processing only, no external gov API, role-based later.
- `python -m pip audit` / `npm audit` before PR if deps added.

## CI/CD (Future)
- `docker-compose.yml` `healthcheck` `pg_isready`/`mongosh ping` for DB.
- Deploy via `docker compose up --build` on VM, `next start` + `uvicorn --host 0.0.0.0`.

---

# 7. API Design

## Principles
- Base: `http://localhost:8000`, prefix `API_V1_PREFIX=/api` (env).
- Versioned via `APP_VERSION` in `HealthResponse`, not URL version yet.
- Typed: Pydantic `BaseModel` request/response, `anyio` async, `FileResponse` for images.
- Errors: `{detail: string, code?: string}` with HTTP status (`400` bad, `404` not found, `413` too large, `422` decode fail, `500` internal). Never 200 for error.
- Pagination future: `DocumentListResponse {items, total}` (currently all).
- Auth future: `X-User` header → `created_by` (now `anonymous`), JWT later (`JWT_SECRET_KEY`).
- Docs: Swagger `http://localhost:8000/docs`, ReDoc `/redoc`, `openapi.json`.

## Common Headers
- `CORS`: allow `http://localhost:3000` via `CORS_ORIGINS` env.
- `Content-Type`: `application/json` or `multipart/form-data` for uploads.

## How It Works (Per Request)

**Upload:**
1. Frontend `UploadDropzone` validates `ext`/`size 20 MB` client-side.
2. `POST /api/documents/upload` (`multipart file`) → server re-validates `MIME` + `ext` + `size`, sanitizes `re.sub`, `uuid`, `storage.save()`, dual-write `_IN_MEMORY_STORE` + `Mongo documents` → returns `DocumentResponse`.

**Preprocess:**
1. Frontend `Run Preprocess` → `POST /api/documents/{id}/preprocess?profile=UNKNOWN` (or `HANDWRITTEN`).
2. Backend `adaptive_preprocess_document()` → `analyze_image_quality()` → `generate_variants()` 5 → `score_variant()` → `select_best_variant()` → save `processed/*_processed.png` + `debug/*_*.png` → update `pages[]` with `selected_variant` + `variants[{name,score}]` + `quality` → return `PreprocessResponse`.

**Triage:**
1. `POST /api/documents/{id}/triage` → `triage_document()` loads first page, runs 5 detectors isolated, `_recommend_ocr()` → stores `triage_result`.

**OCR & Fusion:**
1. `POST /api/documents/{id}/ocr` → `run_ocr()` uses triage `language` + `recommended`, loads `processed` if exists, router picks engine, stores `ocr_result`.
2. `POST /api/documents/{id}/ocr/fuse` → `run_fusion()` runs `paddleocr`, `tesseract`, `handwritten`, `regional` per page, groups `IoU 0.4`, fuses with weighted confidence.

**Extraction:**
1. `POST /api/documents/{id}/extract` → `extract_land_record()` takes `fusion.fused_text` (fallback `ocr`), runs 11 regex/dict extractors, returns `fields{value,confidence,source,method}`.

---

# 8. All APIs

## 8.1 Health

**GET /api/health** — liveness

- **Request:** none
- **Response 200:**
```json
{"status":"ok","service":"land-record-digitization","version":"0.1.0","environment":"development"}
```
- **cURL:** `curl http://localhost:8000/api/health`
- **How:** `health.py:health_check()` returns `settings.app_version` + `app_env`. No DB check.

**GET /** — root
```json
{"message":"Land Record Digitization API","docs":"/docs","health":"/api/health"}
```

## 8.2 Documents

**POST /api/documents/upload** — `201`

- **Form:** `file: UploadFile` (PDF/JPG/PNG/TIFF, ≤20 MB)
- **Headers:** optional `X-User: alice`
- **Validation:** `ext` allowlist, `MIME` map (`application/pdf` ↔ `.pdf`, `image/jpeg` ↔ `.jpg` etc.), `octet-stream` allowed if ext ok, sanitized `uuid.ext`, `storage.save()`, `path traversal` blocked.
- **Response 201 `DocumentResponse`:**
```json
{"id":"abc123...","filename":"abc123.png","original_filename":"scan.png","file_type":".png","file_size":12345,"storage_path":"uploads/abc123.png","uploaded_at":"2026-09-23T06:11:54.316Z","status":"UPLOADED","created_by":"anonymous"}
```
- **Errors:** `400` unsupported/MIME mismatch/empty/no ext, `413` too large, `500` save fail.
- **cURL:** `curl -F file=@scan.png http://localhost:8000/api/documents/upload`

**GET /api/documents** — list

- **Response 200 `DocumentListResponse`:** `{"items":[DocumentResponse,...],"total":2}` sorted `uploaded_at desc`
- **How:** `_mongo_available()` → `db.documents.find().sort()` else `_IN_MEMORY_STORE` sorted.

**GET /api/documents/{id}** — one

- **Params:** `id` 32-hex `uuid` (validated `re.fullmatch`, block `..`/`/`)
- **Response 200 `DocumentResponse`**
- **Errors:** `400` invalid id, `404` not found

**DELETE /api/documents/{id}** — `204`

- **How:** `storage.delete(storage_path)` + `storage.delete("processed/{id}")` + `storage.delete("debug/{id}")` + `delete_one` from Mongo + `pop` memory. Idempotent.

**GET /api/documents/{id}/file** — download original

- **Response:** `FileResponse` with `media_type` by `file_type` map, `filename=original_filename`
- **Errors:** `404` file not found

## 8.3 Preprocessing (Adaptive)

**POST /api/documents/{id}/preprocess?profile=UNKNOWN** — `200 PreprocessResponse`

- **Query `profile`:** `PRINTED|HANDWRITTEN|MIXED|MAP|UNKNOWN` (default `UNKNOWN`, `HANDWRITTEN` disables `adaptive_threshold`)
- **How:** `adaptive_preprocess_document(profile)` → `analyze_image_quality()` → `deskew` only if `|skew|≥0.5°` → generate 5 variants → score → best. Saves `processed/{id}/page_xxx_processed.png` (best) + `processed/{id}/page_xxx_original.png` + `debug/{id}/page_xxx_{variant}.png` (5).
- **Response 200:**
```json
{
  "document_id":"abc123",
  "pages_processed":1,
  "status":"completed",
  "processed_images":["processed/abc/page_001_processed.png"],
  "original_images":["processed/abc/page_001_original.png"],
  "debug_images":["debug/abc/page_001_original.png","debug/abc/page_001_contrast.png", ...],
  "pages":[
    {
      "page":1,
      "selected_variant":"contrast",
      "variants":[
        {"name":"contrast","score":0.729},
        {"name":"original","score":0.715},
        {"name":"adaptive_threshold","score":0.643}
      ],
      "quality":{"width":800,"height":1000,"brightness":251.2,"contrast":31.1,"sharpness":1491,"noise":0,"skew_angle":0,"dynamic_range":255,"background_variation":2.4},
      "profile":"UNKNOWN",
      "logs":["analysis: ...","selected best contrast score 0.729"]
    }
  ],
  "logs":["page 1: original preserved", ...],
  "errors":[],
  "elapsed_seconds":0.64,
  "profile":"UNKNOWN"
}
```
- **cURL:** `curl -X POST http://localhost:8000/api/documents/{id}/preprocess?profile=HANDWRITTEN`

**GET /api/documents/{id}/image/{variant}/{page}** — serve PNG

- **Params:** `variant` `original|processed|grayscale|contrast|light_denoise|adaptive_threshold|illumination` (also `debug_*`), `page` 1-indexed 1-100
- **How:** tries `debug/{id}/page_xxx_{variant}.png` then `processed/{id}/...`, `storage._full()`, `FileResponse image/png`
- **Errors:** `400` bad variant/page, `404` not found (run preprocess first)

**GET /api/documents/{id}/images** — list

- **Response:** `{document_id, pages_processed, processed_images, original_images, files_on_disk[], file_type, storage_path}`

**GET /api/documents/{id}/preprocess/debug** — debug view

- **Response:** `{document_id, pages:[PagePreprocessResult...], files:[debug/...], file_type}`

## 8.4 Triage

**POST /api/documents/{id}/triage** — `200 TriageResponse`

- **How:** loads first page (PDF 200 DPI or image), runs 5 detectors isolated, `language` via filename hint `_kn`→`kn 0.85` else `en 0.52`, `handwriting` via `contour solidity/var` (printed `≤0.40` if `solidity>0.80 && var<0.9`, handwritten `≥0.70` if `var>1.8 || solidity<0.50` else `0.30-0.60`), `quality` `0.45*blur +0.30*contrast +0.20*brightness`, `docType` via `morphOpen 40×1/1×40` table grid, `orientation` via EXIF/minAreaRect, `recommended = handwritten if hw>0.75 else regional if lang in kn/hi… else printed`.
- **Response:**
```json
{
  "document_id":"abc123",
  "document_type":"land_record","document_type_confidence":0.96,"document_type_reason":"table grid h:0.006",
  "language":"kn","script":"Kannada","language_confidence":0.85,
  "handwriting_probability":0.08,"handwriting_reason":"printed (solidity 0.82)",
  "quality_score":0.68,"quality_reason":"blur 1963→1.00...",
  "orientation":0,"orientation_confidence":0.6,
  "recommended_ocr":"regional","elapsed_seconds":0.19
}
```
- **GET /api/documents/{id}/triage** — returns stored or re-runs

## 8.5 OCR

**POST /api/documents/{id}/ocr?force&language** — `200 OcrResponse`

- **Query:** `force` bool, `language` override `en/hi/kn…`
- **How:** `run_ocr()` determines `language`/`recommended` from triage (or quick `LanguageDetector` on first page), `pages = _load_pages_for_ocr(prefer processed)`, per page `router.recognize_with_router()` → `OcrRouter` picks `handwritten`→`HandwritingOcrAdapter(TrOCR)` else `regional`→`RegionalOcrAdapter(Paddle)` else `printed`→`PaddleOcrAdapter` → `tesseract` fallback → `FallbackOcrAdapter` mock, `page_text = " ".join(boxes.text)`, `mean_conf`, stores `ocr_result`.
- **Response:**
```json
{
  "document_id":"abc123","pages":1,"engine_used":"paddleocr","language":"en","script":"Latin","recommended_ocr":"printed",
  "results":[{"page":1,"text":"Survey No: 123/4A Test Owner 1","boxes":[{"text":"Survey No:","confidence":0.89,"bbox":[10,20,80,40],"page":1,"engine":"paddleocr","language":"en"}], "confidence":0.88,"engine":"paddleocr","language":"en"}],
  "raw_boxes":[...],"elapsed_seconds":1.2,"fallback_used":false
}
```
- **GET /api/documents/{id}/ocr** — cached or `404`

**Per-box:** `{text, confidence 0-1, bbox[4], page, engine, language}` — raw preserved, low → human review later.

## 8.6 Handwriting TrOCR

**POST /api/ocr/handwriting?language=en** — `200 {text, confidence, model, engine, language}`

- **Form:** `file` line crop `png/jpg/...` (≤20 MB)
- **How:** `HandwritingOCRService.recognize_line()` → `detect_text_lines()` dilate `40×3` → `TrOCRProcessor + VisionEncoderDecoderModel.from_pretrained(TROCR_MODEL_NAME)` `generate(max_length 64)` on `cpu/cuda auto` or mock `hash(crop)→snippets_en/kn/hi` if `torch` missing.
- **Response:** `{"text":"Handwritten text","confidence":0.51,"model":"trocr","engine":"handwritten","language":"en"}`
- **GET /api/ocr/handwriting/info** → `{"model_name":"microsoft/trocr-base-handwritten","device":"cpu","available":false,"fallback":true,"max_length":64}`

## 8.7 Fusion

**POST /api/documents/{id}/ocr/fuse?force&language** — `200 FusionResponse`

- **How:** runs `paddleocr`, `tesseract`, `handwritten`, `regional` per page (4×), groups boxes `IoU 0.4` by `sorted confidence` clustering, `text = most_common(normalized)`, `agreement = count`, `distinct = len(set)`, `fused_conf = wmean(weighted paddle 1.0/tesseract 0.9/handwritten 1.1) + agreement*0.05 - distinct*0.10` → `status HIGH (agree≥2 & conf≥0.80) / MEDIUM / LOW / CONFLICT`, `fused_bbox = mean`, `raw_texts/confidences` preserved.
- **Response:**
```json
{
  "document_id":"abc123","pages":1,"language":"en",
  "raw_results":{"paddleocr":[...],"tesseract":[...],"handwritten":[...],"regional":[...]},
  "fused":[
    {
      "page":1,
      "fused_text":"Test Owner 1",
      "boxes":[
        {
          "text":"Test Owner 1","confidence":0.88,"agreement":3,"engines":["paddleocr","tesseract","regional"],"status":"HIGH_CONFIDENCE","bbox":[10,20,80,40],"page":1,"language":"en",
          "raw_texts":{"paddleocr":"Test Owner 1","tesseract":"Test Owner 1","handwritten":"Ramesh"},
          "raw_confidences":{"paddleocr":0.91,"tesseract":0.89},
          "disagreement":true
        }
      ],
      "confidence":0.88,"status":"HIGH_CONFIDENCE"
    }
  ],
  "overall_confidence":0.88,"overall_status":"HIGH_CONFIDENCE","elapsed_seconds":1.1
}
```
- **GET /api/documents/{id}/ocr/fuse** — cached

## 8.8 Extraction (Stage 7)

**POST /api/documents/{id}/extract?force** — `200 ExtractionResponse`

- **How:** `extract_land_record()` takes `fusion.fused_text` (fallback `ocr.results.text` → `filename_fallback`), runs hybrid:
  - `SURVEY_REGEX` `survey keywords + ([0-9/]+)` → `0.97`, fallback `([0-9]{1,4}/[0-9]{1,4})`
  - `KHATA_REGEX`, `AREA_REGEX` `([0-9.]+)\s*(acre|gunta|hectare|cent|sq ft|bigha)` + `UNIT_ALIASES` → `value + unit`, `VILLAGE/TALUK/DISTRICT/STATE_REGEX`, `MUTATION_REGEX`, `MUTATION_DATE_REGEX` `DD/MM/YYYY`, `LAND_TYPE_REGEX` dict, `OWNER_REGEX` `Owner: + ([A-Z][a-z]+){1,3}` → `OWNER_REL` → `OWNER_SIMPLE` NLP, each `{value, confidence, source snippet, method: regex|dictionary|rule|nlp|fallback|none}`
  - `overall_confidence = mean(fields with value)`, `ocr_text[:2000]`, `language`
  - Stores `extraction_result`.
- **Response:**
```json
{
  "document_id":"abc123",
  "fields":{
    "owner_name":{"value":"Test Owner 1","confidence":0.91,"source":"Owner: Test Owner 1","method":"regex"},
    "survey_number":{"value":"123/4A","confidence":0.97,"source":"Survey No: 123/4A","method":"regex"},
    "area":{"value":2.45,"unit":"acre","confidence":0.88,"source":"Area: 2.45 Acre","method":"regex"},
    "village":{"value":"Test Village","confidence":0.80,"source":"Village: Test Village","method":"regex"},
    "taluk":{"value":"Test Taluk","confidence":0.80,"source":"Taluk: Test Taluk","method":"regex"},
    "district":{"value":null,"confidence":0,"source":"","method":"none"},
    "state":{"value":"Karnataka","confidence":0.88,"source":"State: Karnataka","method":"dictionary"},
    "mutation_number":{"value":null,"confidence":0,"source":"","method":"none"},
    "mutation_date":{"value":"15/08/2023","confidence":0.90,"source":"Mutation Date: 15/08/2023","method":"regex"},
    "land_type":{"value":"Agricultural","confidence":0.85,"source":"Agricultural","method":"dictionary"}
  },
  "overall_confidence":0.85,
  "ocr_text":"Survey No: 123/4A Owner: Test Owner 1 ...",
  "ocr_source":"fusion",
  "language":"en",
  "elapsed_seconds":0.12
}
```
- **GET /api/documents/{id}/extract** — cached

**All 11 fields:** `owner_name, survey_number, khata_number, area (value+unit), village, taluk, district, state, mutation_number, mutation_date, land_type` — each `confidence` independent, missing → `value:null, confidence 0`.

## 8.9 OpenAPI

- Swagger `http://localhost:8000/docs`, ReDoc `/redoc`, JSON `/openapi.json` — auto from Pydantic.

---

# 9. How It Works End-to-End (Example)

```bash
# 1. Upload
curl -F file=@land_record.pdf http://localhost:8000/api/documents/upload
# → {"id":"abc123","status":"UPLOADED"}

# 2. Preprocess (adaptive, try HANDWRITTEN for ink)
curl -X POST http://localhost:8000/api/documents/abc123/preprocess?profile=HANDWRITTEN
# → pages[0].selected_variant "contrast" score 0.729, debug 5 variants
# GET http://localhost:8000/api/documents/abc123/image/contrast/1 → PNG
# GET http://localhost:8000/api/documents/abc123/preprocess/debug → all variants

# 3. Triage
curl -X POST http://localhost:8000/api/documents/abc123/triage
# → language kn, handwriting 0.08 printed, quality 0.68, recommended regional

# 4. OCR (routed)
curl -X POST http://localhost:8000/api/documents/abc123/ocr
# → paddleocr, boxes with bbox

# 5. Handwriting single line (if needed)
curl -F file=@line.png "http://localhost:8000/api/ocr/handwriting?language=kn"
# → {"text":"ಪರೀಕ್ಷಾ ಮಾಲೀಕ","confidence":0.72,"model":"trocr"}

# 6. Fusion
curl -X POST http://localhost:8000/api/documents/abc123/ocr/fuse
# → overall_status HIGH, fused_text, per-engine comparison

# 7. Extraction
curl -X POST http://localhost:8000/api/documents/abc123/extract
# → fields with confidence, area.unit

# View in UI: http://localhost:3000/documents/abc123 → preprocess slider, triage flow, OCR boxes overlay, fusion Engine A/B/C, extraction table inspect OCR→field
# Debug: http://localhost:3000/documents/abc123/debug → 5 variants with scores
# Handwriting: http://localhost:3000/handwriting → upload crop → TrOCR
```

---

# 10. Configuration

All via `.env` (see `.env.example`):

```
APP_NAME, APP_ENV, APP_VERSION, LOG_LEVEL
API_V1_PREFIX=/api, BACKEND_PORT, FRONTEND_PORT, CORS_ORIGINS
MONGODB_URL, MONGODB_DB, MONGO_INITDB_*
STORAGE_BACKEND=local, STORAGE_PATH=./data, UPLOAD_MAX_SIZE_MB=20, ALLOWED_UPLOAD_EXTENSIONS
JWT_SECRET_KEY, JWT_ALGORITHM, JWT_EXPIRE_MINUTES
PREPROCESS_DPI=200, PREPROCESS_DESKEW_THRESHOLD=0.5, PREPROCESS_NOISE_THRESHOLD=0.08, PREPROCESS_CONTRAST_THRESHOLD=40
PREPROCESS_ORIENTATION_ENABLED, PREPROCESS_DESKEW_ENABLED, PREPROCESS_DENOISE_ENABLED, PREPROCESS_CLIP_LIMIT=2.0
OCR_ENGINE, OCR_TESSERACT_CMD, OCR_MAX_PAGES=5, TROCR_MODEL_NAME=microsoft/trocr-base-handwritten, TROCR_DEVICE=auto
```

Frontend `NEXT_PUBLIC_API_URL=http://localhost:8000` proxy in `next.config.mjs` rewrites `/api/*` to backend.

---

# 11. Security & Privacy

- Local only: files in `data/` (gitignored `uploads/*`, `processed/*`, `debug/*`, `outputs/*`), never sent to external API (Paddle/TrOCR run locally or fallback mock).
- `LocalStorage._full()` blocks `../` traversal, `sanitize_filename()` strips `[^a-zA-Z0-9._-]`, `uuid` prevents collisions.
- `CORS` allowlist, `JWT` stub `X-User` → `created_by` (now `anonymous`).
- Audit `extraction_at`, `fusion_at` timestamps, `status` (`UPLOADED→PROCESSING→COMPLETED`).

---

# 12. Setup & Run

```powershell
copy .env.example .env
# Backend
cd backend; python -m venv .venv; .\.venv\Scripts\Activate.ps1; pip install -r requirements.txt; uvicorn app.main:app --reload --port 8000
# Frontend
cd frontend; npm install; npm run dev
# Or Docker
docker compose up --build
# Health
curl http://localhost:8000/api/health
# Docs
http://localhost:8000/docs
```

---

# 13. Testing

Each stage isolated:

```powershell
cd backend; pytest -q          # 89 passed: 17 docs +12 handwriting +6 health +12 ocr +19 preprocess (adaptive) +11 triage +12 extraction +10 fusion
cd frontend; npm run lint; npm run build  # 6 routes: /, /documents, /documents/[id], /documents/[id]/debug, /handwriting, /_not-found
```

Realistic preprocess cases (10): `clean printed`, `faded` (low contrast), `handwritten` (thin strokes, HANDWRITTEN profile no threshold), `low-contrast`, `skewed 3°` (conservative deskew), `noisy` (light median not heavy NLM), `multilingual` (Kannada), `tables` (grid preserved), `stamps` (red seal), `survey numbers` (small digits). Selected variant never worse than original (`score ≥ original -0.05`).

---

# 14. Deployment

- `backend/Dockerfile` `python:3.12-slim` + `build-essential`, `frontend/Dockerfile` `node:22-alpine`
- `docker-compose.yml` healthchecks `mongosh ping`, `backend` depends `mongo`, `frontend` depends `backend`
- Prod: `uvicorn --host 0.0.0.0` + `next start`, `MONGODB_URL` Atlas, `STORAGE_BACKEND=s3` later.

---

# 15. Known Limitations (Prototype)

- Paddle/TrOCR models download on first run (need internet) else fallback mock (deterministic `hash` snippets, not real text).
- `LanguageDetector` filename hint + hash fallback (stage 3) → post-OCR unicode correction only for `kn/hi/ta…` if `≥5` chars.
- Handwriting `TrOCR` `torch` not in CI → mock `Handwritten text` `0.51`.
- No GIS (`GeoJSON`/`PostGIS` leaflet next), no validation engine yet.

---

# 16. Next Stages

- **Stage 8:** GIS/Cadastral `GeoJSON` + `PostGIS` `2dsphere` validation
- **Stage 9:** Human verification queue, approval, audit trail, role-based access

---

# 17. Contribution

- Branch `feature/*`, commit `feat:`, PR → `main` with `pytest` + `build` green, reviewer 1, squash merge.
- Keep AI models replaceable: `TROCR_MODEL_NAME` → `models/trocr-handwriting-landrecords` (trained via `scripts/train_trocr.py --validate-only` → `--dry-run` → `--epochs 5`), `dictionaries.py` configurable, `OcrAdapter` ABC.

---

*Generated for developers to share. Simple words, full detail. Run the commands above to try it locally.*
