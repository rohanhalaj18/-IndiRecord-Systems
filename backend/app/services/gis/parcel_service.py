"""Cadastral Parcel Service — MongoDB GeoJSON + 2dsphere + in-memory fallback."""

import logging
from typing import Optional, List, Dict, Any

from app.core.config import settings
from app.core.database import get_mongo_db, get_sync_db

logger = logging.getLogger("land_record.gis.parcel")

# In-memory fallback for tests/offline when Mongo unavailable
_IN_MEMORY_PARCELS: Dict[str, Dict[str, Any]] = {}
_DEMO_SEEDED = False


def _parcel_from_doc(doc: dict) -> dict:
    """Normalize Mongo doc to response format."""
    if not doc:
        return None
    out = dict(doc)
    if "_id" in out:
        # Convert ObjectId to string and keep as id, remove raw ObjectId for JSON serialization
        try:
            out["id"] = str(out["_id"])
        except Exception:
            out["id"] = str(out["_id"])
        # Remove _id to avoid Pydantic serialization error (ObjectId not serializable)
        out.pop("_id", None)
        # Also handle any other ObjectId fields if present
        for k, v in list(out.items()):
            try:
                # Check if value is ObjectId
                if v.__class__.__name__ == "ObjectId":
                    out[k] = str(v)
            except Exception:
                pass
    return out


class ParcelService:
    """CRUD + geospatial queries for cadastral_parcels."""

    async def _mongo_available(self) -> bool:
        try:
            from app.core.database import get_mongo_client
            client = get_mongo_client()
            await client.admin.command("ping")
            return True
        except Exception:
            return False

    async def _ensure_demo_data(self):
        """Auto-seed synthetic demo parcels if DB/memory empty."""
        global _DEMO_SEEDED
        if _DEMO_SEEDED:
            return
        try:
            if await self._mongo_available():
                db = get_mongo_db()
                count = await db["cadastral_parcels"].count_documents({})
                if count > 0:
                    _DEMO_SEEDED = True
                    return
            if len(_IN_MEMORY_PARCELS) > 0:
                _DEMO_SEEDED = True
                return
        except Exception:
            pass
        try:
            import json
            import pathlib
            candidates = [
                pathlib.Path("data/cadastral_demo.geojson"),
                pathlib.Path("backend/../data/cadastral_demo.geojson"),
                pathlib.Path(__file__).resolve().parents[4] / "data" / "cadastral_demo.geojson",
                pathlib.Path(__file__).resolve().parents[3] / "data" / "cadastral_demo.geojson",
                pathlib.Path(__file__).resolve().parents[2] / "data" / "cadastral_demo.geojson",
            ]
            geo_path = None
            for p in candidates:
                if p.exists():
                    geo_path = p
                    break
            if not geo_path:
                _DEMO_SEEDED = True
                return
            with open(geo_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            features = data.get("features", [])
            for feat in features:
                props = feat.get("properties", {})
                geom = feat.get("geometry")
                doc = {
                    "parcel_id": str(props["parcel_id"]),
                    "survey_number": str(props["survey_number"]),
                    "village": str(props["village"]),
                    "taluk": str(props["taluk"]),
                    "district": str(props["district"]),
                    "owner_name": str(props["owner_name"]),
                    "area": props["area"],
                    "geometry": geom,
                    "_source": "synthetic-demo-auto",
                }
                from app.services.gis.geo_utils import validate_geojson_geometry
                valid, _ = validate_geojson_geometry(geom)
                if not valid:
                    continue
                _IN_MEMORY_PARCELS[doc["parcel_id"]] = doc
                if await self._mongo_available():
                    try:
                        db = get_mongo_db()
                        await db["cadastral_parcels"].update_one({"parcel_id": doc["parcel_id"]}, {"$set": doc}, upsert=True)
                    except Exception:
                        pass
            logger.info("Auto-seeded %d demo parcels from %s", len(features), geo_path)
        except Exception as e:
            logger.debug("Auto-seed failed: %s", e)
        finally:
            _DEMO_SEEDED = True

    async def upsert_parcel(self, parcel: dict) -> dict:
        from app.services.gis.geo_utils import validate_geojson_geometry
        geom = parcel.get("geometry")
        valid, reason = validate_geojson_geometry(geom)
        if not valid:
            raise ValueError(f"Invalid GeoJSON geometry: {reason}")
        parcel_id = parcel["parcel_id"]
        _IN_MEMORY_PARCELS[parcel_id] = parcel.copy()
        if await self._mongo_available():
            try:
                db = get_mongo_db()
                await db["cadastral_parcels"].update_one({"parcel_id": parcel_id}, {"$set": parcel}, upsert=True)
                try:
                    await db["cadastral_parcels"].create_index([("geometry", "2dsphere")])
                except Exception:
                    pass
            except Exception as e:
                logger.warning("Mongo upsert failed, using memory only: %s", e)
        return parcel

    async def bulk_upsert(self, parcels: List[dict]) -> int:
        count = 0
        for p in parcels:
            try:
                await self.upsert_parcel(p)
                count += 1
            except Exception as e:
                logger.warning("bulk upsert failed for %s: %s", p.get("parcel_id"), e)
        return count

    async def get_by_survey_number(self, survey_number: str) -> Optional[dict]:
        await self._ensure_demo_data()
        from app.services.gis.geo_utils import normalize_survey_number
        norm = normalize_survey_number(survey_number)
        if await self._mongo_available():
            try:
                db = get_mongo_db()
                doc = await db["cadastral_parcels"].find_one({"survey_number": survey_number})
                if doc:
                    return _parcel_from_doc(doc)
                if norm:
                    cursor = db["cadastral_parcels"].find({})
                    async for d in cursor:
                        if normalize_survey_number(d.get("survey_number")) == norm:
                            return _parcel_from_doc(d)
            except Exception as e:
                logger.debug("Mongo get_by_survey_number failed: %s", e)
        if survey_number in [p.get("survey_number") for p in _IN_MEMORY_PARCELS.values()]:
            for p in _IN_MEMORY_PARCELS.values():
                if p.get("survey_number") == survey_number:
                    return p
        if norm:
            for p in _IN_MEMORY_PARCELS.values():
                if normalize_survey_number(p.get("survey_number")) == norm:
                    return p
        if survey_number in _IN_MEMORY_PARCELS:
            return _IN_MEMORY_PARCELS[survey_number]
        return None

    async def get_by_parcel_id(self, parcel_id: str) -> Optional[dict]:
        await self._ensure_demo_data()
        if await self._mongo_available():
            try:
                db = get_mongo_db()
                doc = await db["cadastral_parcels"].find_one({"parcel_id": parcel_id})
                if doc:
                    return _parcel_from_doc(doc)
            except Exception:
                pass
        return _IN_MEMORY_PARCELS.get(parcel_id)

    async def query_parcels(self, filters: Dict[str, Any], limit: int = 50, offset: int = 0) -> List[dict]:
        await self._ensure_demo_data()
        mongo_query = {}
        if filters.get("village"):
            mongo_query["village"] = {"$regex": f"^{filters['village']}$", "$options": "i"}
        if filters.get("taluk"):
            mongo_query["taluk"] = {"$regex": f"^{filters['taluk']}$", "$options": "i"}
        if filters.get("district"):
            mongo_query["district"] = {"$regex": f"^{filters['district']}$", "$options": "i"}
        if filters.get("owner"):
            mongo_query["owner_name"] = {"$regex": filters["owner"], "$options": "i"}
        if filters.get("survey_number"):
            mongo_query["survey_number"] = filters["survey_number"]
        if await self._mongo_available():
            try:
                db = get_mongo_db()
                cursor = db["cadastral_parcels"].find(mongo_query).skip(offset).limit(limit)
                results = []
                async for doc in cursor:
                    results.append(_parcel_from_doc(doc))
                if not results and filters.get("survey_number"):
                    from app.services.gis.geo_utils import normalize_survey_number
                    norm = normalize_survey_number(filters["survey_number"])
                    cursor2 = db["cadastral_parcels"].find({}).skip(0).limit(200)
                    async for doc in cursor2:
                        if normalize_survey_number(doc.get("survey_number")) == norm:
                            match = True
                            if filters.get("village") and doc.get("village", "").lower() != filters["village"].lower():
                                match = False
                            if match:
                                results.append(_parcel_from_doc(doc))
                    results = results[offset:offset+limit]
                return results
            except Exception as e:
                logger.warning("Mongo query_parcels failed: %s", e)
        results = list(_IN_MEMORY_PARCELS.values())
        def match(p):
            if filters.get("village") and p.get("village", "").lower() != filters["village"].lower():
                return False
            if filters.get("taluk") and p.get("taluk", "").lower() != filters["taluk"].lower():
                return False
            if filters.get("district") and p.get("district", "").lower() != filters["district"].lower():
                return False
            if filters.get("owner") and filters["owner"].lower() not in p.get("owner_name", "").lower():
                return False
            if filters.get("survey_number"):
                from app.services.gis.geo_utils import normalize_survey_number
                if normalize_survey_number(p.get("survey_number")) != normalize_survey_number(filters["survey_number"]):
                    return False
            return True
        filtered = [p for p in results if match(p)]
        return filtered[offset:offset+limit]

    async def count_parcels(self, filters: Dict[str, Any] = None) -> int:
        await self._ensure_demo_data()
        filters = filters or {}
        if await self._mongo_available():
            try:
                db = get_mongo_db()
                return await db["cadastral_parcels"].count_documents({})
            except Exception:
                pass
        return len(_IN_MEMORY_PARCELS)

    async def find_parcel_containing_point(self, longitude: float, latitude: float) -> Optional[dict]:
        await self._ensure_demo_data()
        if not (-180 <= longitude <= 180 and -90 <= latitude <= 90):
            raise ValueError(f"Invalid coordinates lon={longitude} lat={latitude}")
        if await self._mongo_available():
            try:
                db = get_mongo_db()
                query = {"geometry": {"$geoIntersects": {"$geometry": {"type": "Point", "coordinates": [longitude, latitude]}}}}
                doc = await db["cadastral_parcels"].find_one(query)
                if doc:
                    return _parcel_from_doc(doc)
            except Exception as e:
                logger.debug("geoIntersects query failed: %s", e)
        from app.services.gis.geo_utils import point_in_polygon
        for p in _IN_MEMORY_PARCELS.values():
            geom = p.get("geometry")
            if geom and point_in_polygon(longitude, latitude, geom):
                return p
        return None

    async def find_parcels_intersecting_geometry(self, geometry: dict) -> List[dict]:
        await self._ensure_demo_data()
        from app.services.gis.geo_utils import validate_geojson_geometry
        valid, reason = validate_geojson_geometry(geometry)
        if not valid:
            raise ValueError(f"Invalid query geometry: {reason}")
        if await self._mongo_available():
            try:
                db = get_mongo_db()
                query = {"geometry": {"$geoIntersects": {"$geometry": geometry}}}
                cursor = db["cadastral_parcels"].find(query)
                results = []
                async for doc in cursor:
                    results.append(_parcel_from_doc(doc))
                return results
            except Exception as e:
                logger.warning("geoIntersects geometry query failed: %s", e)
        return []

    async def find_near_parcels(self, longitude: float, latitude: float, max_distance_meters: int = 1000, limit: int = 10) -> List[dict]:
        await self._ensure_demo_data()
        if await self._mongo_available():
            try:
                db = get_mongo_db()
                query = {"geometry": {"$near": {"$geometry": {"type": "Point", "coordinates": [longitude, latitude]}, "$maxDistance": max_distance_meters}}}
                cursor = db["cadastral_parcels"].find(query).limit(limit)
                results = []
                async for doc in cursor:
                    results.append(_parcel_from_doc(doc))
                return results
            except Exception as e:
                logger.debug("$near query failed: %s", e)
        return []

    async def clear_all(self):
        _IN_MEMORY_PARCELS.clear()
        global _DEMO_SEEDED
        _DEMO_SEEDED = False
        if await self._mongo_available():
            try:
                db = get_mongo_db()
                await db["cadastral_parcels"].delete_many({})
            except Exception:
                pass

    async def get_all(self) -> List[dict]:
        await self._ensure_demo_data()
        if await self._mongo_available():
            try:
                db = get_mongo_db()
                cursor = db["cadastral_parcels"].find({})
                results = []
                async for doc in cursor:
                    results.append(_parcel_from_doc(doc))
                if results:
                    return results
            except Exception:
                pass
        return list(_IN_MEMORY_PARCELS.values())

parcel_service = ParcelService()
