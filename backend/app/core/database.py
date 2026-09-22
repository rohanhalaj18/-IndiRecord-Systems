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


async def ping_mongo() -> bool:
    """Lightweight health check. Returns True if MongoDB reachable."""
    try:
        client = get_mongo_client()
        await client.admin.command("ping")
        return True
    except Exception as e:
        logger.warning("mongo ping failed: %s", e)
        return False
