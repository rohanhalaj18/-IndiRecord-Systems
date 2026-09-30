# API Contracts — Stage 0

Base URL: `http://localhost:8000`
Prefix: `/api` (configurable via `API_V1_PREFIX`)

## Health

### GET /api/health

Liveness probe. No auth required.

**Response 200**
```json
{
  "status": "ok",
  "service": "land-record-digitization",
  "version": "0.1.0",
  "environment": "development"
}
```

**Schema** `backend/app/schemas/health.py:HealthResponse`

| Field | Type | Notes |
|-------|------|-------|
| status | `"ok"` | literal |
| service | string | slug, always `land-record-digitization` |
| version | string | from `APP_VERSION` |
| environment | string | `development` \| `staging` \| `production` |

**Error envelope (all endpoints, future)**
```json
{ "detail": "message", "code": "ERROR_CODE" }
```

**cURL**
```powershell
curl http://localhost:8000/api/health
Invoke-RestMethod http://localhost:8000/api/health
```

## OpenAPI

- Swagger UI: `http://localhost:8000/docs`
- ReDoc: `http://localhost:8000/redoc`
- OpenAPI JSON: `http://localhost:8000/openapi.json`

## Future Contracts (stubs for Stage 1+)

These are planned, not implemented in Stage 0:

- `POST /api/documents/upload` — multipart upload, returns `{ id, filename, status }`
- `GET /api/documents/{id}` — fetch metadata + preview URLs
- `GET /api/documents` — list with pagination
- `GET /api/validations/{id}` — rule + DB + GIS results
- `POST /api/reviews/{id}/approve` — human verification action
- `GET /api/audit` — audit trail

Each future endpoint will have its own Pydantic schema in `backend/app/schemas/` and matching TypeScript type in `frontend/types/`.
