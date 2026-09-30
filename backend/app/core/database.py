"""MongoDB connection helper (Motor async + PyMongo sync fallback).

Stage 0: provides lazy client getters. No collections created yet.
Stage 1+ will initialize indexes for documents, land_records, etc.

Uses MONGODB_URL + MONGODB_DB from settings.
Supports both:
- Motor (async) for FastAPI async endpoints
- PyMongo (sync) for scripts/workers
"""

import logging
from functools import lru_cache

from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorDatabase
from pymongo import MongoClient
from pymongo.database import Database as SyncDatabase

from app.core.config import settings

logger = logging.getLogger("land_record.db")

# ---- async (Motor) ----

_async_client: AsyncIOMotorClient | None = None


def get_mongo_client() -> AsyncIOMotorClient:
    global _async_client
    if _async_client is None:
        url = settings.effective_mongodb_url
        logger.info("creating Motor client url=%s db=%s", url, settings.mongodb_db)
        _async_client = AsyncIOMotorClient(url, serverSelectionTimeoutMS=3000)
    return _async_client


def get_mongo_db() -> AsyncIOMotorDatabase:
    client = get_mongo_client()
    return client[settings.mongodb_db]


# ---- sync (PyMongo) ----

_sync_client: MongoClient | None = None


def get_sync_client() -> MongoClient:
    global _sync_client
    if _sync_client is None:
        url = settings.effective_mongodb_url
        logger.info("creating PyMongo client url=%s", url)
        _sync_client = MongoClient(url, serverSelectionTimeoutMS=3000)
    return _sync_client


def get_sync_db() -> SyncDatabase:
    return get_sync_client()[settings.mongodb_db]


async def ensure_indexes() -> None:
    """Ensure indexes for stage collections: documents, ocr_results, extracted_land_records, validation_results, cadastral_parcels (Stage 10)."""
    try:
        db = get_mongo_db()
        # documents
        try:
            await db["documents"].create_index("id", unique=True)
            await db["documents"].create_index("uploaded_at")
        except Exception:
            pass
        # ocr_results — stage spec: separate collection
        try:
            await db["ocr_results"].create_index("document_id", unique=True)
        except Exception:
            pass
        # extracted_land_records — stage spec
        try:
            await db["extracted_land_records"].create_index("document_id", unique=True)
            await db["extracted_land_records"].create_index("document_type.value")
        except Exception:
            pass
        # validation_results — placeholder for later stage
        try:
            await db["validation_results"].create_index("document_id")
        except Exception:
            pass
        # Stage 10: cadastral_parcels — GIS with 2dsphere
        try:
            await db["cadastral_parcels"].create_index("parcel_id", unique=True)
            await db["cadastral_parcels"].create_index("survey_number")
            await db["cadastral_parcels"].create_index("village")
            await db["cadastral_parcels"].create_index([("geometry", "2dsphere")])
            logger.info("cadastral_parcels indexes ensured (parcel_id unique, survey_number, village, geometry 2dsphere)")
        except Exception as e:
            logger.debug("cadastral_parcels index creation failed: %s", e)
        # gis_validations cache (optional)
        try:
            await db["gis_validations"].create_index("document_id")
            await db["gis_validations"].create_index("survey_number")
        except Exception:
            pass
    except Exception as e:
        logger.debug("ensure_indexes failed: %s", e)


async def ensure_cadastral_2dsphere_index() -> bool:
    """Explicitly ensure 2dsphere index exists on cadastral_parcels.geometry. Returns True if created/verified."""
    try:
        db = get_mongo_db()
        # Check existing indexes
        existing = await db["cadastral_parcels"].list_indexes().to_list(length=None)
        for idx in existing:
            key = idx.get("key", {})
            if "geometry" in key and key["geometry"] == "2dsphere":
                return True
        await db["cadastral_parcels"].create_index([("geometry", "2dsphere")])
        logger.info("Created 2dsphere index on cadastral_parcels.geometry")
        return True
    except Exception as e:
        logger.warning("2dsphere index verification/creation failed: %s", e)
        return False


async def ping_mongo() -> bool:
    """Lightweight health check. Returns True if MongoDB reachable."""
    try:
        client = get_mongo_client()
        await client.admin.command("ping")
        # Ensure indexes on first successful connect
        await ensure_indexes()
        return True
    except Exception as e:
        logger.warning("mongo ping failed: %s", e)
        return False
