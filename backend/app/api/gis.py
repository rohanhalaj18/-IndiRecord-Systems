"""GIS Validation API — Stage 10: $geoWithin / $geoIntersects / $near with 2dsphere."""

import logging
from typing import Optional

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel

from app.schemas.gis import GISValidateRequest, GISValidateResponse, GISValidationResult
from app.services.gis.validation_service import gis_validation_service
from app.services.gis.parcel_service import parcel_service

logger = logging.getLogger("land_record.api.gis")

router = APIRouter()


@router.post(
    "/validate",
    response_model=GISValidateResponse,
    summary="Spatial validate survey_number + point",
    description="POST /api/gis/validate {survey_number, latitude, longitude} → parcel_found, survey_number_match, location_inside_parcel. Uses $geoIntersects / 2dsphere, not PostGIS.",
)
async def validate_gis(payload: GISValidateRequest):
    try:
        result = await gis_validation_service.validate_gis_point(
            survey_number=payload.survey_number,
            latitude=payload.latitude,
            longitude=payload.longitude,
        )
        return GISValidateResponse(**result)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.exception("gis validate failed: %s", e)
        raise HTTPException(status_code=500, detail=str(e))


@router.post(
    "/validate/{document_id}",
    response_model=GISValidationResult,
    summary="Full GIS cadastral validation for document",
    description="Compares extracted survey_number/village/owner/area vs cadastral parcel. Supports ?latitude=&longitude=&tolerance= for spatial + area tolerance. Synthetic data only.",
)
async def validate_document_gis(
    document_id: str,
    latitude: Optional[float] = Query(default=None, ge=-90, le=90),
    longitude: Optional[float] = Query(default=None, ge=-180, le=180),
    tolerance: Optional[float] = Query(default=None, ge=0, le=100, description="Override AREA_TOLERANCE_PERCENT"),
):
    try:
        result = await gis_validation_service.validate_document(
            document_id=document_id,
            latitude=latitude,
            longitude=longitude,
            area_tolerance_percent=tolerance,
        )
        return result
    except HTTPException:
        raise
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.exception("document gis validation failed: %s", e)
        raise HTTPException(status_code=500, detail=str(e))


@router.get(
    "/validate/{document_id}",
    response_model=GISValidationResult,
    summary="Get GIS validation (alias for POST validate)",
)
async def get_document_gis_validation(
    document_id: str,
    latitude: Optional[float] = Query(default=None, ge=-90, le=90),
    longitude: Optional[float] = Query(default=None, ge=-180, le=180),
    tolerance: Optional[float] = Query(default=None, ge=0, le=100),
):
    return await validate_document_gis(document_id, latitude, longitude, tolerance)


# Additional spatial helpers for prototype
@router.get(
    "/point",
    summary="Find parcel containing point",
    description="GET /api/gis/point?latitude=&longitude= → parcel or 404. Uses $geoIntersects.",
)
async def find_parcel_by_point(
    latitude: float = Query(..., ge=-90, le=90),
    longitude: float = Query(..., ge=-180, le=180),
):
    try:
        parcel = await parcel_service.find_parcel_containing_point(longitude, latitude)
        if not parcel:
            raise HTTPException(status_code=404, detail=f"No parcel contains point [{longitude}, {latitude}]")
        return parcel
    except HTTPException:
        raise
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.exception("find parcel by point failed: %s", e)
        raise HTTPException(status_code=500, detail=str(e))


@router.post(
    "/intersects",
    summary="Find parcels intersecting geometry",
    description="POST /api/gis/intersects {geometry: Polygon GeoJSON} → list. Uses $geoIntersects.",
)
async def find_intersecting(payload: dict):
    geometry = payload.get("geometry")
    if not geometry:
        raise HTTPException(status_code=400, detail="Missing geometry field")
    try:
        parcels = await parcel_service.find_parcels_intersecting_geometry(geometry)
        return {"items": parcels, "total": len(parcels)}
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.exception("intersects failed: %s", e)
        raise HTTPException(status_code=500, detail=str(e))


@router.get(
    "/near",
    summary="Find nearby parcels",
    description="GET /api/gis/near?latitude=&longitude=&maxDistance=1000&limit=10 → $near with 2dsphere.",
)
async def find_near(
    latitude: float = Query(..., ge=-90, le=90),
    longitude: float = Query(..., ge=-180, le=180),
    maxDistance: int = Query(default=1000, ge=1, le=50000, description="Meters"),
    limit: int = Query(default=10, ge=1, le=50),
):
    try:
        parcels = await parcel_service.find_near_parcels(longitude, latitude, max_distance_meters=maxDistance, limit=limit)
        return {"items": parcels, "total": len(parcels), "maxDistance": maxDistance}
    except Exception as e:
        logger.exception("near failed: %s", e)
        raise HTTPException(status_code=500, detail=str(e))
