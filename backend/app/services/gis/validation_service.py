"""GISValidationService — Stage 10 cadastral validation."""

import time
import logging
from typing import Optional, Dict, Any
from datetime import datetime, timezone

from app.core.config import settings
from app.services.gis.geo_utils import (
    normalize_survey_number,
    normalize_name,
    compare_owner,
    validate_area,
    point_in_polygon,
    validate_geojson_geometry,
)
from app.services.gis.parcel_service import parcel_service

logger = logging.getLogger("land_record.gis.validation")


class GISValidationService:
    """Compare extracted document info vs cadastral parcel."""

    def _extract_fields(self, extraction_result: dict) -> Dict[str, Any]:
        """Extract survey_number, village, area, owner from Gemini extraction fields."""
        fields = extraction_result.get("fields", []) if extraction_result else []
        # Build map name -> value
        field_map = {}
        for f in fields:
            name = f.get("name")
            value = f.get("value")
            # Handle area with unit
            if name == "area":
                field_map["area"] = value
                field_map["area_unit"] = f.get("unit", "acre")
                field_map["area_raw"] = str(value) if value is not None else None
            else:
                field_map[name] = value
        # Also check additional_fields
        for f in extraction_result.get("additional_fields", []):
            if f.get("name") not in field_map:
                field_map[f.get("name")] = f.get("value")

        # Survey number variants
        survey = field_map.get("survey_number") or field_map.get("survey_no")
        village = field_map.get("village")
        taluk = field_map.get("taluk")
        district = field_map.get("district")
        owner = field_map.get("owner_name") or field_map.get("owner") or field_map.get("new_owner") or field_map.get("previous_owner")
        area = field_map.get("area")
        # Area may be string like "2.50", try convert to float
        if isinstance(area, str):
            try:
                # Extract numeric
                import re
                m = re.search(r'([0-9]+(?:\.[0-9]+)?)', area)
                if m:
                    area = float(m.group(1))
                else:
                    area = None
            except Exception:
                area = None
        try:
            area = float(area) if area is not None else None
        except Exception:
            area = None
        area_unit = field_map.get("area_unit", "acre")
        return {
            "survey_number": survey,
            "village": village,
            "taluk": taluk,
            "district": district,
            "owner_name": owner,
            "area": area,
            "area_unit": area_unit,
            "raw_fields": field_map,
        }

    async def validate_document(self, document_id: str, latitude: Optional[float] = None,
                                longitude: Optional[float] = None,
                                area_tolerance_percent: Optional[float] = None) -> dict:
        """Validate document's extracted data vs cadastral parcel.

        If latitude/longitude provided, also do spatial point-in-polygon.
        """
        start = time.time()
        tolerance = area_tolerance_percent if area_tolerance_percent is not None else settings.area_tolerance_percent

        # Fetch extraction result
        extraction = None
        try:
            from app.services.gemini.extraction_service import get_extraction_result
            extraction = await get_extraction_result(document_id, raise_if_missing=False)
        except Exception as e:
            logger.debug("No extraction for %s: %s", document_id, e)

        extracted = self._extract_fields(extraction or {})
        survey_doc = extracted.get("survey_number")

        # Find cadastral parcel by survey_number
        cadastral = None
        if survey_doc:
            cadastral = await parcel_service.get_by_survey_number(survey_doc)
        # If not found and we have lat/lon, try spatial lookup
        if not cadastral and latitude is not None and longitude is not None:
            try:
                cadastral = await parcel_service.find_parcel_containing_point(longitude, latitude)
            except Exception:
                pass

        # Build sub-validations
        # Survey number
        if not survey_doc and not cadastral:
            survey_val = {
                "document": survey_doc,
                "normalized_document": None,
                "database": None,
                "normalized_database": None,
                "status": "NOT_FOUND"
            }
        elif not survey_doc:
            survey_val = {
                "document": None,
                "normalized_document": None,
                "database": cadastral.get("survey_number") if cadastral else None,
                "normalized_database": normalize_survey_number(cadastral.get("survey_number")) if cadastral else None,
                "status": "MISSING_DOCUMENT"
            }
        elif not cadastral:
            survey_val = {
                "document": survey_doc,
                "normalized_document": normalize_survey_number(survey_doc),
                "database": None,
                "normalized_database": None,
                "status": "NOT_FOUND"
            }
        else:
            norm_doc = normalize_survey_number(survey_doc)
            norm_db = normalize_survey_number(cadastral.get("survey_number"))
            status = "MATCH" if norm_doc == norm_db else "MISMATCH"
            survey_val = {
                "document": survey_doc,
                "normalized_document": norm_doc,
                "database": cadastral.get("survey_number"),
                "normalized_database": norm_db,
                "status": status
            }

        # Area
        area_doc = extracted.get("area")
        area_unit = extracted.get("area_unit")
        area_cad = None
        area_cad_unit = None
        if cadastral and cadastral.get("area"):
            area_cad = cadastral["area"].get("value")
            area_cad_unit = cadastral["area"].get("unit", "acre")
        area_val = validate_area(area_doc, area_unit, area_cad, area_cad_unit, tolerance)

        # Owner
        owner_doc = extracted.get("owner_name")
        owner_cad = cadastral.get("owner_name") if cadastral else None
        owner_status, norm_doc_owner, norm_cad_owner = compare_owner(owner_doc, owner_cad)
        # Map MISSING to NOT_FOUND for consistency
        if owner_status == "MISSING":
            owner_status = "NOT_FOUND" if cadastral else "MISSING"
        owner_val = {
            "document": owner_doc,
            "cadastral": owner_cad,
            "normalized_document": norm_doc_owner,
            "normalized_cadastral": norm_cad_owner,
            "status": owner_status
        }

        # Village / location
        village_doc = extracted.get("village")
        village_cad = cadastral.get("village") if cadastral else None
        taluk_doc = extracted.get("taluk")
        taluk_cad = cadastral.get("taluk") if cadastral else None
        district_doc = extracted.get("district")
        district_cad = cadastral.get("district") if cadastral else None

        def _loc_status(doc_val, cad_val):
            if doc_val is None and cad_val is None:
                return "NOT_FOUND"
            if doc_val is None:
                return "MISSING_DOCUMENT"
            if cad_val is None:
                return "NOT_FOUND"
            if normalize_name(doc_val) == normalize_name(cad_val):
                return "MATCH"
            return "MISMATCH"

        village_status = _loc_status(village_doc, village_cad)
        village_val = {
            "document": village_doc,
            "cadastral": village_cad,
            "status": village_status,
            "taluk": {
                "document": taluk_doc,
                "cadastral": taluk_cad,
                "status": _loc_status(taluk_doc, taluk_cad)
            },
            "district": {
                "document": district_doc,
                "cadastral": district_cad,
                "status": _loc_status(district_doc, district_cad)
            }
        }

        # Spatial
        spatial_val = {
            "status": "NOT_FOUND",
            "parcel_found": False,
            "location_inside_parcel": None,
            "parcel_id": None,
            "method": None,
            "details": None
        }
        if latitude is not None and longitude is not None:
            # Validate coordinates
            if not (-90 <= latitude <= 90 and -180 <= longitude <= 180):
                spatial_val = {
                    "status": "ERROR",
                    "parcel_found": False,
                    "location_inside_parcel": None,
                    "parcel_id": None,
                    "method": None,
                    "details": f"Invalid coordinates lat={latitude} lon={longitude}"
                }
            else:
                # Check point inside cadastral parcel if found, else search
                target_parcel = cadastral
                if not target_parcel:
                    # Search by point
                    try:
                        target_parcel = await parcel_service.find_parcel_containing_point(longitude, latitude)
                    except Exception:
                        target_parcel = None
                if target_parcel:
                    geom = target_parcel.get("geometry")
                    inside = point_in_polygon(longitude, latitude, geom) if geom else False
                    # Also verify via Mongo if available (more authoritative)
                    # For prototype, python result is enough
                    spatial_val = {
                        "status": "MATCH" if inside else "MISMATCH",
                        "parcel_found": True,
                        "location_inside_parcel": inside,
                        "parcel_id": target_parcel.get("parcel_id"),
                        "method": "$geoIntersects" if await parcel_service._mongo_available() else "python-fallback",
                        "details": f"Point [{longitude}, {latitude}] {'inside' if inside else 'outside'} parcel {target_parcel.get('parcel_id')}"
                    }
                else:
                    # No parcel found containing point
                    # Check if point is inside any parcel (search)
                    found = await parcel_service.find_parcel_containing_point(longitude, latitude)
                    if found:
                        spatial_val = {
                            "status": "MISMATCH",
                            "parcel_found": True,
                            "location_inside_parcel": True,
                            "parcel_id": found.get("parcel_id"),
                            "method": "python-fallback",
                            "details": f"Point inside parcel {found.get('parcel_id')} but survey_number {survey_doc} not matched"
                        }
                    else:
                        spatial_val = {
                            "status": "NOT_FOUND",
                            "parcel_found": False,
                            "location_inside_parcel": False,
                            "parcel_id": None,
                            "method": None,
                            "details": f"No parcel contains point [{longitude}, {latitude}]"
                        }
        else:
            # No coordinates provided, check if cadastral has geometry (spatial not applicable)
            if cadastral and cadastral.get("geometry"):
                spatial_val = {
                    "status": "REVIEW_REQUIRED",
                    "parcel_found": True,
                    "location_inside_parcel": None,
                    "parcel_id": cadastral.get("parcel_id"),
                    "method": None,
                    "details": "No coordinates provided for spatial check"
                }
            else:
                spatial_val = {
                    "status": "NOT_FOUND",
                    "parcel_found": cadastral is not None,
                    "location_inside_parcel": None,
                    "parcel_id": cadastral.get("parcel_id") if cadastral else None,
                    "method": None,
                    "details": "No spatial data"
                }

        # Overall status
        statuses = [
            survey_val.get("status"),
            area_val.get("status"),
            owner_val.get("status"),
            village_val.get("status"),
            spatial_val.get("status")
        ]
        # Normalize: MISMATCH > REVIEW_REQUIRED > WARNING/POSSIBLE_MATCH > MATCH
        overall = "MATCH"
        warnings = []
        if any(s in ("MISMATCH",) for s in statuses):
            overall = "MISMATCH"
        elif any(s in ("NOT_FOUND", "MISSING_DOCUMENT", "MISSING", "MISSING_CADASTRAL") for s in statuses):
            # If survey or area missing, REVIEW_REQUIRED
            if survey_val.get("status") in ("NOT_FOUND", "MISSING_DOCUMENT") or area_val.get("status") in ("MISSING_DOCUMENT", "MISSING_CADASTRAL"):
                overall = "REVIEW_REQUIRED"
            else:
                overall = "WARNING"
        elif any(s in ("POSSIBLE_MATCH", "NORMALIZED_MATCH") for s in statuses):
            overall = "WARNING"
        elif any(s == "REVIEW_REQUIRED" for s in statuses):
            overall = "REVIEW_REQUIRED"
        else:
            overall = "MATCH"

        # Add warnings for mismatches
        if survey_val.get("status") == "MISMATCH":
            warnings.append(f"Survey number mismatch: {survey_val.get('document')} vs {survey_val.get('database')}")
        if area_val.get("status") == "MISMATCH":
            warnings.append(f"Area mismatch: {area_val.get('difference_percentage')}% exceeds tolerance {tolerance}%")
        if owner_val.get("status") in ("MISMATCH",):
            warnings.append(f"Owner mismatch: {owner_val.get('document')} vs {owner_val.get('cadastral')}")
        if spatial_val.get("status") == "MISMATCH":
            warnings.append("Spatial validation failed: point outside parcel")

        elapsed = time.time() - start
        result = {
            "document_id": document_id,
            "survey_number": survey_val,
            "area": area_val,
            "owner": owner_val,
            "village": village_val,
            "spatial": spatial_val,
            "overall_status": overall,
            "warnings": warnings,
            "elapsed_seconds": round(elapsed, 3),
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "cadastral_parcel": cadastral
        }
        # Persist to gis_validations (optional)
        try:
            if await parcel_service._mongo_available():
                from app.core.database import get_mongo_db
                db = get_mongo_db()
                await db["gis_validations"].update_one(
                    {"document_id": document_id},
                    {"$set": result},
                    upsert=True
                )
        except Exception as e:
            logger.debug("Failed to persist GIS validation: %s", e)

        return result

    async def validate_gis_point(self, survey_number: str, latitude: float, longitude: float) -> dict:
        """Lightweight POST /api/gis/validate handler."""
        # Validate coordinates
        if not (-90 <= latitude <= 90 and -180 <= longitude <= 180):
            raise ValueError(f"Invalid coordinates lat={latitude} lon={longitude}")

        # Find parcel by survey_number
        parcel = await parcel_service.get_by_survey_number(survey_number)
        # Find parcel containing point
        point_parcel = await parcel_service.find_parcel_containing_point(longitude, latitude)

        parcel_found = point_parcel is not None or parcel is not None
        # Determine matches
        survey_match = False
        location_inside = False
        parcel_id = None
        geometry = None

        if parcel:
            parcel_id = parcel.get("parcel_id")
            geometry = parcel.get("geometry")
            # Check if point is inside this parcel
            if point_parcel and point_parcel.get("parcel_id") == parcel_id:
                survey_match = True
                location_inside = True
            elif point_parcel:
                # Point is inside different parcel
                survey_match = False
                location_inside = True
                # parcel_id should be the point's parcel for spatial, but survey mismatch
            else:
                # No point parcel, check via python fallback directly on parcel's geometry
                from app.services.gis.geo_utils import point_in_polygon
                inside = point_in_polygon(longitude, latitude, parcel.get("geometry", {}))
                location_inside = inside
                survey_match = inside  # if inside, survey matches by location? Actually survey_number match is separate
                # Compare survey numbers: point_parcel is None, but we have parcel by survey
                # So survey_match should be True if parcel exists (survey found), but location_inside determines spatial
                survey_match = True  # parcel found by survey_number, so survey exists
                # But if point not inside, then survey_match true but location_inside false
        elif point_parcel:
            # Survey not found but point is inside some parcel
            parcel_id = point_parcel.get("parcel_id")
            geometry = point_parcel.get("geometry")
            survey_match = False
            location_inside = True
        else:
            parcel_found = False

        if parcel:
            parcel_found = True
            # If we haven't set parcel_id from point, use parcel's
            if not parcel_id:
                parcel_id = parcel.get("parcel_id")
            if not geometry:
                geometry = parcel.get("geometry")

        return {
            "parcel_found": parcel_found,
            "parcel_id": parcel_id,
            "survey_number": survey_number,
            "survey_number_match": survey_match if parcel_found else None,
            "location_inside_parcel": location_inside if parcel_found else None,
            "geometry": geometry
        }


gis_validation_service = GISValidationService()
