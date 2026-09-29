#!/usr/bin/env python3
"""
GeoJSON Import Script — Stage 10.

Reads a GeoJSON FeatureCollection, validates geometries, converts properties
into MongoDB cadastral_parcels schema, upserts, and creates 2dsphere index.

Usage:
  python scripts/import_cadastral_data.py --file data/cadastral_demo.geojson
  python scripts/import_cadastral_data.py --file data/custom.geojson --drop
  python scripts/import_cadastral_data.py --help

Do not use real sensitive land records; synthetic/demo only.
"""

import argparse
import json
import sys
import pathlib
import logging
from typing import List, Dict

# Setup logging
logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
logger = logging.getLogger("import_cadastral")

# Ensure backend app is importable
ROOT = pathlib.Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))

from app.core.config import settings

# Import geo utils for validation
try:
    from app.services.gis.geo_utils import validate_geojson_geometry
except Exception:
    validate_geojson_geometry = None


def load_geojson(path: pathlib.Path) -> dict:
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
    if data.get("type") != "FeatureCollection":
        raise ValueError(f"Expected FeatureCollection, got {data.get('type')}")
    features = data.get("features", [])
    if not isinstance(features, list):
        raise ValueError("features must be list")
    return data


def validate_and_convert(feature: dict, index: int) -> dict:
    """Validate single Feature and convert to cadastral_parcels schema."""
    if feature.get("type") != "Feature":
        raise ValueError(f"Feature {index}: type must be Feature")
    props = feature.get("properties", {})
    geom = feature.get("geometry")

    if not geom:
        raise ValueError(f"Feature {index}: missing geometry")
    if validate_geojson_geometry:
        valid, reason = validate_geojson_geometry(geom)
        if not valid:
            raise ValueError(f"Feature {index}: invalid geometry: {reason}")
    else:
        # Fallback basic check
        if geom.get("type") not in ("Polygon", "MultiPolygon", "Point"):
            raise ValueError(f"Feature {index}: unsupported geometry type {geom.get('type')}")

    # Required properties
    required = ["parcel_id", "survey_number", "village", "taluk", "district", "owner_name", "area"]
    for field in required:
        if field not in props or props[field] is None:
            raise ValueError(f"Feature {index} ({props.get('parcel_id','?')}): missing required property '{field}'")

    # Validate area
    area = props["area"]
    if not isinstance(area, dict) or "value" not in area:
        raise ValueError(f"Feature {index}: area must be dict with value, got {area}")
    try:
        area_val = float(area["value"])
    except Exception:
        raise ValueError(f"Feature {index}: area.value must be numeric, got {area['value']}")
    area_unit = area.get("unit", "acre")
    if not isinstance(area_unit, str):
        raise ValueError(f"Feature {index}: area.unit must be string")

    # Build MongoDB document
    doc = {
        "parcel_id": str(props["parcel_id"]),
        "survey_number": str(props["survey_number"]),
        "village": str(props["village"]),
        "taluk": str(props["taluk"]),
        "district": str(props["district"]),
        "owner_name": str(props["owner_name"]),
        "area": {"value": area_val, "unit": area_unit},
        "geometry": geom,
    }
    # Optional: keep original properties for audit
    # Add disclaimer
    doc["_source"] = "synthetic-demo"
    return doc


async def import_features(features: List[dict], drop: bool = False) -> int:
    """Upsert features into MongoDB + memory. Returns count inserted."""
    # Import here to avoid event loop issues at import time
    from app.core.database import get_mongo_db
    from app.services.gis.parcel_service import parcel_service

    docs = []
    for idx, feat in enumerate(features):
        try:
            doc = validate_and_convert(feat, idx)
            docs.append(doc)
        except Exception as e:
            logger.error("Skipping feature %d: %s", idx, e)
            raise

    # Optional drop
    if drop:
        logger.warning("Dropping existing cadastral_parcels collection (--drop)")
        try:
            db = get_mongo_db()
            await db["cadastral_parcels"].delete_many({})
            # Clear memory
            from app.services.gis.parcel_service import _IN_MEMORY_PARCELS
            _IN_MEMORY_PARCELS.clear()
        except Exception as e:
            logger.warning("Drop failed (maybe no Mongo): %s", e)

    # Bulk upsert via parcel_service (handles both Mongo and memory + 2dsphere)
    count = await parcel_service.bulk_upsert(docs)
    logger.info("Upserted %d parcels", count)

    # Verify 2dsphere index
    try:
        from app.core.database import ensure_cadastral_2dsphere_index, ensure_indexes
        await ensure_indexes()
        ok = await ensure_cadastral_2dsphere_index()
        if ok:
            logger.info("Verified 2dsphere index on geometry")
        else:
            logger.warning("2dsphere index not verified (Mongo may be unavailable, using in-memory fallback)")
    except Exception as e:
        logger.warning("Index verification failed: %s", e)

    return count


def main():
    parser = argparse.ArgumentParser(description="Import GeoJSON cadastral data into MongoDB (synthetic demo)")
    parser.add_argument("--file", "-f", default="data/cadastral_demo.geojson", help="Path to GeoJSON FeatureCollection")
    parser.add_argument("--drop", action="store_true", help="Drop existing collection before import")
    parser.add_argument("--dry-run", action="store_true", help="Validate only, do not write to DB")
    args = parser.parse_args()

    path = pathlib.Path(args.file)
    if not path.is_absolute():
        path = ROOT / path
    if not path.exists():
        logger.error("File not found: %s", path)
        sys.exit(1)

    logger.info("Loading GeoJSON from %s", path)
    data = load_geojson(path)
    features = data["features"]
    logger.info("Found %d features", len(features))

    # Validate all first (dry-run)
    docs = []
    errors = []
    for idx, feat in enumerate(features):
        try:
            doc = validate_and_convert(feat, idx)
            docs.append(doc)
        except Exception as e:
            errors.append(str(e))
            logger.error("Validation failed feature %d: %s", idx, e)

    if errors:
        logger.error("Validation failed with %d errors", len(errors))
        for err in errors:
            print(f"  - {err}")
        sys.exit(1)

    logger.info("All %d features validated successfully", len(docs))
    for doc in docs:
        # Check coordinate order: lon,lat (lon 70-80 for India)
        geom = doc["geometry"]
        coords = geom["coordinates"]
        # Sample first position
        try:
            if geom["type"] == "Polygon":
                lon, lat = coords[0][0]
            elif geom["type"] == "MultiPolygon":
                lon, lat = coords[0][0][0]
            else:
                lon, lat = coords
            if not (60 <= lon <= 90 and 8 <= lat <= 35):
                logger.warning("Feature %s has unusual India coordinates lon=%s lat=%s (expected lon 65-90, lat 8-35) — check [lon, lat] order!", doc["parcel_id"], lon, lat)
        except Exception:
            pass

    if args.dry_run:
        logger.info("Dry-run: validation passed, not writing to DB")
        print(f"Dry-run OK: {len(docs)} parcels validated")
        print("Sample:", json.dumps(docs[0], indent=2)[:800])
        return

    # Async import
    import asyncio

    async def run():
        count = await import_features(features, drop=args.drop)
        print(f"Imported {count} parcels from {path}")
        # List indexes
        try:
            from app.core.database import get_mongo_db
            db = get_mongo_db()
            indexes = await db["cadastral_parcels"].list_indexes().to_list(length=None)
            print("Indexes on cadastral_parcels:")
            for idx in indexes:
                print(f"  - {idx['name']}: {idx['key']}")
        except Exception as e:
            print(f"Could not list indexes (Mongo unavailable): {e}")
            print("In-memory fallback active; 2dsphere queries will use Python point_in_polygon")

    asyncio.run(run())


if __name__ == "__main__":
    main()
