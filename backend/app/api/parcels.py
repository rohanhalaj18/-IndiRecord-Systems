"""Parcels API — Stage 10: MongoDB GeoJSON cadastral parcels."""

import logging
from typing import Optional

from fastapi import APIRouter, HTTPException, Query

from app.schemas.gis import CadastralParcelResponse
from app.services.gis.parcel_service import parcel_service

logger = logging.getLogger("land_record.api.parcels")

router = APIRouter()


@router.get(
    "",
    summary="List cadastral parcels with optional filters",
    description="GET /api/parcels?village=&taluk=&district=&owner=&survey_number=&limit=&offset= — synthetic demo data, not government records.",
)
async def list_parcels(
    village: Optional[str] = Query(default=None, description="Filter by village (exact, case-insensitive)"),
    taluk: Optional[str] = Query(default=None, description="Filter by taluk"),
    district: Optional[str] = Query(default=None, description="Filter by district"),
    owner: Optional[str] = Query(default=None, description="Filter by owner substring"),
    survey_number: Optional[str] = Query(default=None, description="Filter by survey number (normalized)"),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
):
    filters = {
        "village": village,
        "taluk": taluk,
        "district": district,
        "owner": owner,
        "survey_number": survey_number,
    }
    # Remove None
    filters = {k: v for k, v in filters.items() if v is not None}
    try:
        parcels = await parcel_service.query_parcels(filters, limit=limit, offset=offset)
        return {
            "items": parcels,
            "total": len(parcels),
            "filters": filters,
            "limit": limit,
            "offset": offset,
        }
    except Exception as e:
        logger.exception("list_parcels failed: %s", e)
        raise HTTPException(status_code=500, detail=str(e))


@router.get(
    "/{survey_number:path}",
    response_model=CadastralParcelResponse,
    summary="Get parcel by survey number",
    description="Returns cadastral parcel for survey_number (normalized). GeoJSON [lon, lat]. Supports slashes: use encodeURIComponent or pass as path.",
)
async def get_parcel_by_survey(survey_number: str):
    try:
        parcel = await parcel_service.get_by_survey_number(survey_number)
        if not parcel:
            raise HTTPException(status_code=404, detail=f"Parcel not found for survey_number {survey_number}")
        return parcel
    except HTTPException:
        raise
    except Exception as e:
        logger.exception("get_parcel_by_survey failed: %s", e)
        raise HTTPException(status_code=500, detail=str(e))
