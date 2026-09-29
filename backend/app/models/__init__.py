"""MongoDB models.

Stage 0: placeholder. Stage 4+ will define collections:
- documents
- land_records
- validation_results
- audit_logs
- users / roles

Uses MongoDB via Motor (async) + Pydantic models.
No SQLAlchemy / PostGIS dependency after migration to MongoDB.
"""

# Example future document schema (placeholder, not active in Stage 0):
# from pydantic import BaseModel, Field
# from typing import Optional
# from datetime import datetime
#
# class LandRecordDocument(BaseModel):
#     owner_name: Optional[str] = None
#     survey_number: Optional[str] = None
#     khata_number: Optional[str] = None
#     area: Optional[str] = None
#     village: Optional[str] = None
#     district: Optional[str] = None
#     # ... GeoJSON for GIS stored as native MongoDB GeoJSON
#     geometry: Optional[dict] = None
#     created_at: datetime = Field(default_factory=datetime.utcnow)
