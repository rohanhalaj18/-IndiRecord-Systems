"""
Business logic services.

Each subpackage is a pipeline stage. Stages 1+ will populate:

- preprocessing/   Stage 1 — OpenCV pipeline
- ocr/             Stage 2 — triage, language/type detection, router, fusion, confidence
- extraction/      Stage 3 — land-record NER + normalization
- validation/      Stage 4 — rule engine, DB cross-check
- gis/             Stage 4 — PostGIS / GeoJSON
- review/          Stage 5 — human verification, approval, audit
"""
