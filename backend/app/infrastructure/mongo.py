"""MongoDB repository container backed by one asynchronous client."""
from __future__ import annotations

import inspect
from dataclasses import dataclass, field
from typing import Any


async def _call(method, *args, **kwargs):
    result = method(*args, **kwargs)
    if inspect.isawaitable(result):
        return await result
    return result


@dataclass
class MongoRepositories:
    client: Any | None
    database_name: str
    recipes_collection: str
    profiles_collection: str
    plans_collection: str
    conversations_collection: str
    collection_names: dict[str, str] = field(default_factory=dict)

    @property
    def database(self) -> Any | None:
        return None if self.client is None else self.client[self.database_name]

    def _collection(self, name: str) -> Any | None:
        database = self.database
        return None if database is None else database.get_collection(name)

    @property
    def recipes(self) -> Any | None:
        return self._collection(self.recipes_collection)

    @property
    def profiles(self) -> Any | None:
        return self._collection(self.profiles_collection)

    @property
    def plans(self) -> Any | None:
        return self._collection(self.plans_collection)

    @property
    def conversations(self) -> Any | None:
        return self._collection(self.conversations_collection)

    def named(self, logical_name: str) -> Any | None:
        """Return a configured collection without leaking database construction to routes."""
        return self._collection(self.collection_names.get(logical_name, logical_name))

    def __getattr__(self, name: str) -> Any | None:
        if name in self.collection_names:
            return self.named(name)
        raise AttributeError(name)

    async def ensure_indexes(self) -> None:
        if self.client is None:
            return
        specs = {
            "users": [([("username", 1)], {"unique": True})],
            "profiles": [([("owner_id", 1), ("updated_at", -1)], {})],
            "memory_items": [([("owner_id", 1), ("profile_id", 1), ("created_at", -1)], {})],
            "conversations": [([("owner_id", 1), ("updated_at", -1)], {})],
            "recipes": [([("recipe_id", 1)], {"unique": True}), ([('is_enabled', 1)], {})],
            "knowledge_documents": [([("document_id", 1), ("index_version", 1)], {"unique": True})],
            "meal_plans": [([("owner_id", 1), ("updated_at", -1)], {})],
            "plan_versions": [([("plan_id", 1), ("version", 1)], {"unique": True})],
            "checkins": [([("plan_id", 1), ("owner_id", 1), ("date", 1)], {})],
            "medical_reports": [([("owner_id", 1), ("profile_id", 1), ("created_at", -1)], {})],
            "agent_runs": [([("conversation_id", 1), ("turn_id", 1)], {})],
            "audit_logs": [([("owner_id", 1), ("created_at", -1)], {})],
            "outbox_events": [([("status", 1), ("created_at", 1)], {})],
            "uploads": [([("owner_id", 1), ("created_at", -1)], {})],
            "period_plans": [([("owner_id", 1), ("updated_at", -1)], {})],
        }
        for logical_name, indexes in specs.items():
            collection = self.named(logical_name)
            for keys, kwargs in indexes:
                await _call(collection.create_index, keys, **kwargs)

    async def health(self) -> bool:
        if self.client is None:
            return False
        try:
            response = await _call(self.client.admin.command, "ping")
            return bool(response and response.get("ok"))
        except Exception:
            return False

    async def close(self) -> None:
        if self.client is not None:
            await _call(self.client.close)


def create_mongo_client(settings) -> Any:
    """Create PyMongo's event-loop-bound async client without import side effects."""
    from pymongo import AsyncMongoClient

    return AsyncMongoClient(
        settings.MONGODB_URI,
        connectTimeoutMS=settings.MONGODB_CONNECT_TIMEOUT_MS,
        serverSelectionTimeoutMS=settings.MONGODB_SERVER_SELECTION_TIMEOUT_MS,
        socketTimeoutMS=settings.MONGODB_SOCKET_TIMEOUT_MS,
        uuidRepresentation="standard",
    )
