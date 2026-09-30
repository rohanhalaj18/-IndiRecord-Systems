"""GIS / Cadastral Validation Services — Stage 10."""

from app.services.gis.validation_service import GISValidationService, gis_validation_service
from app.services.gis.parcel_service import parcel_service

__all__ = ["GISValidationService", "gis_validation_service", "parcel_service"]
