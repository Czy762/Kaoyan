"""PyMongo Async persistence and Milvus/outbox migration adapter."""
from __future__ import annotations

import asyncio
import inspect
import json
from dataclasses import dataclass
from typing import Any, Protocol

from pymongo import ASCENDING, UpdateOne

from backend.app.infrastructure.milvus import MilvusSearchStore, create_milvus_client
from backend.app.infrastructure.mongo import MongoRepositories, create_mongo_client

from .config import MigrationConfig
from .models import CollectionReport
from .transformers import TRANSFORM_VERSION


async def _call(method, *args, **kwargs):
    if inspect.iscoroutinefunction(method):
        return await method(*args, **kwargs)
    result = method(*args, **kwargs)
    if inspect.isawaitable(result):
        return await result
    return result


async def _cursor_documents(cursor) -> list[dict[str, Any]]:
    if hasattr(cursor, "__aiter__"):
        return [document async for document in cursor]
    return await asyncio.to_thread(list, cursor)


class MigrationIndexAdapter(Protocol):
    async def stage_recipes(self, recipes: list[dict[str, Any]], dry_run: bool) -> int: ...

    async def indexed_recipe_ids(self, recipe_ids: list[str]) -> tuple[set[str], str]: ...

    async def pending_recipe_ids(self) -> set[str]: ...


@dataclass(slots=True)
class MongoMigrationStore:
    repositories: MongoRepositories
    collection_names: dict[str, str]

    def collection(self, logical_name: str):
        database = self.repositories.database
        if database is None:
            raise RuntimeError("MongoDB client is unavailable")
        return database.get_collection(self.collection_names[logical_name])

    async def ping(self) -> None:
        if not await self.repositories.health():
            raise ConnectionError("MongoDB ping failed")

    async def ensure_indexes(self, logical_names: list[str]) -> None:
        for logical_name in logical_names:
            await _call(
                self.collection(logical_name).create_index,
                [("_migration.key", ASCENDING)],
                unique=True,
                sparse=True,
                name="migration_key_unique",
            )
        await _call(
            self.collection("outbox").create_index,
            [("event_key", ASCENDING)],
            unique=True,
            name="event_key_unique",
        )

    async def upsert_many(
        self,
        logical_name: str,
        documents: list[dict[str, Any]],
        batch_size: int,
    ) -> CollectionReport:
        report = CollectionReport(discovered=len(documents), parsed=len(documents))
        collection = self.collection(logical_name)
        for offset in range(0, len(documents), batch_size):
            batch = documents[offset : offset + batch_size]
            keys = [document["_migration"]["key"] for document in batch]
            cursor = collection.find(
                {"_migration.key": {"$in": keys}},
                {"_migration.key": 1, "_migration.document_checksum": 1},
            )
            existing_documents = await _cursor_documents(cursor)
            existing = {
                document.get("_migration", {}).get("key"): document.get("_migration", {}).get(
                    "document_checksum"
                )
                for document in existing_documents
            }
            operations: list[UpdateOne] = []
            for document in batch:
                key = document["_migration"]["key"]
                checksum = document["_migration"]["document_checksum"]
                if key not in existing:
                    report.inserted += 1
                elif existing[key] == checksum:
                    report.unchanged += 1
                    continue
                else:
                    report.updated += 1
                operations.append(
                    UpdateOne({"_migration.key": key}, {"$set": document}, upsert=True)
                )
            if operations:
                await _call(collection.bulk_write, operations, ordered=False)
        return report

    async def migration_documents(self, logical_name: str) -> list[dict[str, Any]]:
        cursor = self.collection(logical_name).find(
            {"_migration.transform_version": TRANSFORM_VERSION}
        )
        return await _cursor_documents(cursor)

    async def migration_count(self, logical_name: str) -> int:
        return int(
            await _call(
                self.collection(logical_name).count_documents,
                {"_migration.transform_version": TRANSFORM_VERSION},
            )
        )


@dataclass(slots=True)
class OutboxMilvusAdapter:
    mongo: MongoMigrationStore
    milvus: MilvusSearchStore

    async def stage_recipes(self, recipes: list[dict[str, Any]], dry_run: bool) -> int:
        if dry_run:
            return len(recipes)
        collection = self.mongo.collection("outbox")
        operations = []
        for recipe in recipes:
            migration = recipe["_migration"]
            event_key = f"migration:index_recipe:{migration['key']}"
            operations.append(
                UpdateOne(
                    {"event_key": event_key},
                    {
                        "$setOnInsert": {
                            "event_key": event_key,
                            "event_type": "index_recipe",
                            "status": "pending",
                            "payload": {
                                "recipe_id": recipe["recipe_id"],
                                "document_checksum": migration["document_checksum"],
                                "transform_version": TRANSFORM_VERSION,
                            },
                        }
                    },
                    upsert=True,
                )
            )
        if operations:
            await _call(collection.bulk_write, operations, ordered=False)
        return len(recipes)

    async def pending_recipe_ids(self) -> set[str]:
        cursor = self.mongo.collection("outbox").find(
            {
                "event_type": "index_recipe",
                "status": {"$in": ["pending", "processing", "retry"]},
                "payload.transform_version": TRANSFORM_VERSION,
            },
            {"payload.recipe_id": 1},
        )
        documents = await _cursor_documents(cursor)
        return {
            str(document.get("payload", {}).get("recipe_id"))
            for document in documents
            if document.get("payload", {}).get("recipe_id") is not None
        }

    async def indexed_recipe_ids(self, recipe_ids: list[str]) -> tuple[set[str], str]:
        client = self.milvus.client
        if client is None:
            return set(), "unavailable"
        try:
            has_collection = await _call(
                client.has_collection, collection_name=self.milvus.collection_name
            )
            if not has_collection:
                return set(), "collection_missing"
            found: set[str] = set()
            for offset in range(0, len(recipe_ids), 500):
                batch = recipe_ids[offset : offset + 500]
                if not batch:
                    continue
                expression = "recipe_id in " + json.dumps(batch, ensure_ascii=False)
                rows = await _call(
                    client.query,
                    collection_name=self.milvus.collection_name,
                    filter=expression,
                    output_fields=["recipe_id"],
                    limit=max(len(batch), 1),
                )
                found.update(
                    str(row["recipe_id"])
                    for row in rows or []
                    if isinstance(row, dict) and row.get("recipe_id") is not None
                )
            return found, "ok"
        except Exception as exc:
            return set(), f"unavailable:{type(exc).__name__}"


@dataclass(slots=True)
class TargetStores:
    mongo: MongoMigrationStore
    index: OutboxMilvusAdapter

    @classmethod
    async def open(cls, config: MigrationConfig) -> "TargetStores":
        class MongoSettings:
            MONGODB_URI = config.mongodb_uri
            MONGODB_CONNECT_TIMEOUT_MS = config.mongo_connect_timeout_ms
            MONGODB_SERVER_SELECTION_TIMEOUT_MS = config.mongo_server_selection_timeout_ms

        class MilvusSettings:
            MILVUS_URI = config.milvus_uri
            MILVUS_TOKEN = config.milvus_token
            MILVUS_CONNECT_TIMEOUT_SECONDS = config.milvus_timeout_seconds

        mongo_client = create_mongo_client(MongoSettings)
        repositories = MongoRepositories(
            client=mongo_client,
            database_name=config.mongodb_database,
            recipes_collection=config.collection_names["recipes"],
            profiles_collection=config.collection_names["profiles"],
            plans_collection=config.collection_names["meal_plans"],
            conversations_collection=config.collection_names["conversations"],
        )
        milvus_client = None
        try:
            milvus_client = await create_milvus_client(MilvusSettings)
        except Exception:
            # Mongo outbox remains the durable and honest index handoff if Milvus is offline.
            milvus_client = None
        mongo = MongoMigrationStore(repositories, config.collection_names)
        milvus = MilvusSearchStore(
            client=milvus_client,
            collection_name=config.milvus_recipe_collection,
            index_version=TRANSFORM_VERSION,
        )
        return cls(mongo=mongo, index=OutboxMilvusAdapter(mongo=mongo, milvus=milvus))

    async def close(self) -> None:
        await self.index.milvus.close()
        await self.mongo.repositories.close()
