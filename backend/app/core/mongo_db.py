"""MongoDB async database setup using Motor."""
from __future__ import annotations

from motor.motor_asyncio import AsyncIOMotorClient
from .config import settings

_mongo_client: AsyncIOMotorClient | None = None
_db = None


async def get_mongo():
    """Yield MongoDB database instance."""
    global _mongo_client, _db
    if _mongo_client is None:
        _mongo_client = AsyncIOMotorClient(settings.MONGODB_URI)
        _db = _mongo_client[settings.MONGODB_DATABASE]
        # Create indexes
        await _ensure_indexes()
    try:
        yield _db
    finally:
        pass


async def get_collection(collection_name: str):
    """Get a specific MongoDB collection."""
    mongo = await get_mongo().__anext__()
    return mongo[collection_name]


async def _ensure_indexes():
    """Create indexes for commonly queried fields."""
    if _db is None:
        return
    # Users
    await _db["users"].create_index("username", unique=True)
    await _db["users"].create_index("role")
    # Profiles
    await _db["profiles"].create_index("owner_id")
    # Meal plans
    await _db["meal_plans"].create_index("owner_id")
    await _db["meal_plans"].create_index("created_at")
    # Sessions log
    await _db["sessions_log"].create_index("user_id")
    await _db["sessions_log"].create_index("session_key")
    # Audit logs
    await _db["audit_logs"].create_index("category")
    await _db["audit_logs"].create_index("created_at")
