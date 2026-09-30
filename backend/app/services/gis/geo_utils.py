"""GIS utilities — normalization, area conversion, GeoJSON validation, point-in-polygon."""

import re
import logging
from typing import Tuple, Optional

logger = logging.getLogger("land_record.gis.geo_utils")

# Area unit conversion to acres
UNIT_TO_ACRE = {
    "acre": 1.0,
    "acres": 1.0,
    "ac": 1.0,
    "hectare": 2.47105,
    "hectares": 2.47105,
    "ha": 2.47105,
    "hect": 2.47105,
    "gunta": 0.025,
    "gunte": 0.025,
    "guntas": 0.025,
    "cent": 0.01,
    "cents": 0.01,
    "sq ft": 2.29568e-05,
    "sqft": 2.29568e-05,
    "bigha": 0.619,  # varies, use Karnataka bigha approx
}

def normalize_survey_number(value: Optional[str]) -> Optional[str]:
    """Normalize survey number for comparison. Never modifies original beyond return."""
    if value is None:
        return None
    s = value.strip()
    # Uppercase
    s = s.upper()
    # Replace hyphens and spaces around slashes with single /
    # Examples: "123 / 4A" -> "123/4A", "123-4A" -> "123/4A", "123 - 4A" -> "123/4A"
    # First, normalize separators to /
    s = re.sub(r'\s*[-–—]\s*', '/', s)  # hyphen variants to /
    s = re.sub(r'\s*/\s*', '/', s)  # spaces around /
    # Remove spaces
    s = s.replace(" ", "")
    # Remove leading zeros in numeric parts? Keep as is for now, but normalize 001 -> 1?
    # Collapse multiple slashes
    s = re.sub(r'/+', '/', s)
    return s


def normalize_name(name: Optional[str]) -> Optional[str]:
    """Normalize owner/village name: case, whitespace, punctuation."""
    if name is None:
        return None
    s = name.strip().lower()
    # Remove punctuation except spaces
    s = re.sub(r'[^\w\s\u0C80-\u0CFF\u0900-\u097F]', ' ', s)  # keep Indic unicode, remove punctuation
    s = re.sub(r'\s+', ' ', s).strip()
    return s


def compare_owner(document: Optional[str], cadastral: Optional[str]) -> Tuple[str, Optional[str], Optional[str]]:
    """Compare owner names. Returns (status, normalized_document, normalized_cadastral)."""
    if document is None or cadastral is None:
        return "MISSING", normalize_name(document), normalize_name(cadastral)
    if document == cadastral:
        return "EXACT_MATCH", normalize_name(document), normalize_name(cadastral)
    nd = normalize_name(document)
    nc = normalize_name(cadastral)
    if nd == nc:
        return "NORMALIZED_MATCH", nd, nc
    # Possible match via fuzzy (SequenceMatcher ratio >0.85)
    try:
        import difflib
        ratio = difflib.SequenceMatcher(None, nd or "", nc or "").ratio()
        if ratio >= 0.85:
            return "POSSIBLE_MATCH", nd, nc
        # Also check if one is substring of other (e.g., "Ramesh Kumar" vs "Ramesh")
        if nd and nc and (nd in nc or nc in nd):
            return "POSSIBLE_MATCH", nd, nc
    except Exception:
        pass
        
    # Phonetic Match via Soundex (helps with transliteration errors)
    try:
        import jellyfish
        if nd and nc and jellyfish.soundex(nd) == jellyfish.soundex(nc):
            return "PHONETIC_MATCH", nd, nc
    except ImportError:
        pass
    
    return "MISMATCH", nd, nc


def convert_area_to_acres(value: float, unit: str) -> float:
    """Convert area value to acres for comparison."""
    unit = unit.lower().strip()
    factor = UNIT_TO_ACRE.get(unit)
    if factor is None:
        # Unknown unit, assume acres with warning
        logger.warning("Unknown area unit %s, assuming acres", unit)
        factor = 1.0
    # UNIT_TO_ACRE is defined as acres per unit? Actually we defined 1 hectare = 2.471 acres, so to convert hectare to acres multiply by 2.471
    # But our dict is value: unit -> acres, so 2 hectare *2.471 = 4.942 acres
    return float(value) * factor


def validate_area(document_value: Optional[float], document_unit: Optional[str],
                  cadastral_value: Optional[float], cadastral_unit: Optional[str],
                  tolerance_percent: float) -> dict:
    """Validate area with tolerance. Returns dict with difference, percentage, status."""
    if document_value is None:
        return {
            "document": None,
            "document_unit": document_unit,
            "cadastral": cadastral_value,
            "cadastral_unit": cadastral_unit,
            "difference": None,
            "difference_percentage": None,
            "tolerance_percent": tolerance_percent,
            "status": "MISSING_DOCUMENT"
        }
    if cadastral_value is None:
        return {
            "document": document_value,
            "document_unit": document_unit,
            "cadastral": None,
            "cadastral_unit": cadastral_unit,
            "difference": None,
            "difference_percentage": None,
            "tolerance_percent": tolerance_percent,
            "status": "MISSING_CADASTRAL"
        }
    # Convert both to acres for fair comparison if units differ
    try:
        doc_acres = convert_area_to_acres(document_value, document_unit or "acre")
        cad_acres = convert_area_to_acres(cadastral_value, cadastral_unit or "acre")
    except Exception:
        doc_acres = float(document_value)
        cad_acres = float(cadastral_value)

    diff = abs(doc_acres - cad_acres)
    # Percentage difference relative to cadastral
    if cad_acres != 0:
        pct = (diff / abs(cad_acres)) * 100
    else:
        pct = 100.0 if diff != 0 else 0.0

    status = "MATCH" if pct <= tolerance_percent else "MISMATCH"
    return {
        "document": document_value,
        "document_unit": document_unit,
        "cadastral": cadastral_value,
        "cadastral_unit": cadastral_unit,
        "difference": round(diff, 4),
        "difference_percentage": round(pct, 2),
        "tolerance_percent": tolerance_percent,
        "status": status
    }


def validate_geojson_geometry(geometry: dict) -> Tuple[bool, str]:
    """Validate GeoJSON geometry (Polygon/MultiPolygon). Returns (valid, reason)."""
    if not isinstance(geometry, dict):
        return False, "geometry must be dict"
    gtype = geometry.get("type")
    coords = geometry.get("coordinates")
    if gtype not in ("Polygon", "MultiPolygon", "Point"):
        return False, f"unsupported type {gtype}, expected Polygon/MultiPolygon/Point"
    if coords is None:
        return False, "coordinates missing"
    # Basic structure checks
    try:
        if gtype == "Polygon":
            # coordinates: [[[lon, lat], ...]]
            if not isinstance(coords, list) or len(coords) == 0:
                return False, "Polygon coordinates must be non-empty list of rings"
            for ring in coords:
                if not isinstance(ring, list) or len(ring) < 4:
                    return False, "Polygon ring must have at least 4 positions"
                for pos in ring:
                    if not isinstance(pos, list) or len(pos) < 2:
                        return False, f"position {pos} must be [lon, lat]"
                    lon, lat = pos[0], pos[1]
                    if not (-180 <= lon <= 180 and -90 <= lat <= 90):
                        return False, f"coordinate out of range lon={lon} lat={lat}"
                    # Check lon,lat order: lon should be 77.x for India, lat 15.x
                    # If someone swapped, lat would be 77 -> invalid lat >90 would be caught
                # Check ring closure
                if ring[0] != ring[-1]:
                    return False, "Polygon ring must be closed (first == last)"
        elif gtype == "MultiPolygon":
            if not isinstance(coords, list):
                return False, "MultiPolygon coordinates must be list"
            for poly in coords:
                for ring in poly:
                    if len(ring) < 4:
                        return False, "MultiPolygon ring too small"
                    if ring[0] != ring[-1]:
                        return False, "MultiPolygon ring must be closed"
        elif gtype == "Point":
            if not isinstance(coords, list) or len(coords) != 2:
                return False, "Point coordinates must be [lon, lat]"
            lon, lat = coords
            if not (-180 <= lon <= 180 and -90 <= lat <= 90):
                return False, f"Point out of range lon={lon} lat={lat}"
    except Exception as e:
        return False, f"validation error: {e}"
    return True, "valid"


def point_in_polygon(lon: float, lat: float, geometry: dict) -> bool:
    """Python fallback for point-in-polygon (ray casting). Supports Polygon and MultiPolygon."""
    try:
        # Use shapely if available
        try:
            from shapely.geometry import shape, Point
            geom_shape = shape(geometry)
            pt = Point(lon, lat)
            # Use within or intersects (boundary counts as inside)
            return bool(geom_shape.contains(pt) or geom_shape.intersects(pt))
        except ImportError:
            pass

        # Pure python ray casting for Polygon
        gtype = geometry.get("type")
        coords = geometry.get("coordinates")
        if gtype == "Point":
            return False  # point not inside point
        # For MultiPolygon, check any polygon contains point
        polygons = []
        if gtype == "Polygon":
            polygons = [coords]
        elif gtype == "MultiPolygon":
            polygons = coords
        # Ray casting algorithm
        def point_in_ring(point, ring):
            x, y = point
            inside = False
            n = len(ring)
            for i in range(n):
                x1, y1 = ring[i]
                x2, y2 = ring[(i + 1) % n]
                # Check if point is on edge (treat as inside)
                # Ray casting: count intersections
                if ((y1 > y) != (y2 > y)):
                    xinters = (x2 - x1) * (y - y1) / (y2 - y1 + 1e-12) + x1
                    if x < xinters or abs(x - xinters) < 1e-9:
                        inside = not inside
            return inside

        pt = (lon, lat)
        for poly in polygons:
            # poly is list of rings, first is exterior, rest are holes
            exterior = poly[0]
            if point_in_ring(pt, exterior):
                # Check holes
                inside_hole = False
                for hole in poly[1:]:
                    if point_in_ring(pt, hole):
                        inside_hole = True
                        break
                if not inside_hole:
                    return True
        return False
    except Exception as e:
        logger.warning("point_in_polygon error: %s", e)
        return False
