from __future__ import annotations

from types import SimpleNamespace

import pytest
from httpx import ASGITransport, AsyncClient

from app.main import app


class FakeMongoClient:
    def __init__(self, *, healthy: bool = True) -> None:
        self.healthy = healthy
        self.closed = 0
        self.admin = self

    async def command(self, name: str) -> dict[str, int]:
        if name != "ping" or not self.healthy:
            raise RuntimeError("mongo unavailable")
        return {"ok": 1}

    def __getitem__(self, name: str) -> "FakeMongoClient":
        return self

    def get_collection(self, name: str) -> tuple[str, str]:
        return ("collection", name)

    async def close(self) -> None:
        self.closed += 1


class FakeMilvusClient:
    def __init__(self, *, healthy: bool = True) -> None:
        self.healthy = healthy
        self.closed = 0

    async def list_collections(self) -> list[str]:
        if not self.healthy:
            raise RuntimeError("milvus unavailable")
        return ["knowledge_embeddings"]

    async def close(self) -> None:
        self.closed += 1


class FakeRedisClient:
    def __init__(self, *, healthy: bool = True) -> None:
        self.healthy = healthy
        self.closed = 0

    async def ping(self) -> bool:
        if not self.healthy:
            raise RuntimeError("redis unavailable")
        return True

    async def aclose(self) -> None:
        self.closed += 1


def _factories(
    mongo: FakeMongoClient,
    milvus: FakeMilvusClient,
    redis: FakeRedisClient,
) -> SimpleNamespace:
    return SimpleNamespace(
        create_mongo=lambda _settings: mongo,
        create_milvus=lambda _settings: milvus,
        create_redis=lambda _settings: redis,
    )


@pytest.mark.anyio
async def test_lifespan_reuses_clients_and_closes_every_dependency_once():
    """Creating per-request clients or skipping shutdown would leak connections."""
    mongo = FakeMongoClient()
    milvus = FakeMilvusClient()
    redis = FakeRedisClient()
    app.state.service_factories = _factories(mongo, milvus, redis)
    app.state.skip_legacy_startup = True

    try:
        async with app.router.lifespan_context(app):
            assert app.state.services.mongo.client is mongo
            assert app.state.services.mongo.client is app.state.services.mongo.client
            assert app.state.services.milvus.client is milvus
            assert app.state.services.redis.client is redis
            assert (mongo.closed, milvus.closed, redis.closed) == (0, 0, 0)
    finally:
        del app.state.service_factories
        del app.state.skip_legacy_startup

    assert (mongo.closed, milvus.closed, redis.closed) == (1, 1, 1)


@pytest.mark.anyio
async def test_health_stays_available_while_ready_rejects_failed_dependency():
    """A failed required store must make readiness fail without hiding diagnostics."""
    mongo = FakeMongoClient()
    milvus = FakeMilvusClient(healthy=False)
    redis = FakeRedisClient()
    app.state.service_factories = _factories(mongo, milvus, redis)
    app.state.skip_legacy_startup = True

    try:
        async with app.router.lifespan_context(app):
            async with AsyncClient(
                transport=ASGITransport(app=app), base_url="http://testserver"
            ) as client:
                health = await client.get("/health")
                ready = await client.get("/ready")
    finally:
        del app.state.service_factories
        del app.state.skip_legacy_startup

    assert health.status_code == 200
    assert health.json()["dependencies"] == {
        "mongodb": "ok",
        "milvus": "unavailable",
        "redis": "ok",
    }
    assert health.json()["versions"] == {"api": "2.0.0", "search_index": "v1"}
    assert ready.status_code == 503
    assert ready.json() == {
        "status": "not_ready",
        "dependencies": {
            "mongodb": "ok",
            "milvus": "unavailable",
            "redis": "ok",
        },
    }
    assert "mongodb://" not in health.text
    assert "token" not in health.text.lower()


@pytest.mark.anyio
async def test_partial_client_creation_still_closes_created_dependencies():
    """One factory failure must not prevent cleanup of clients already created."""
    mongo = FakeMongoClient()
    redis = FakeRedisClient()

    def fail_milvus(_settings):
        raise RuntimeError("milvus construction failed")

    app.state.service_factories = SimpleNamespace(
        create_mongo=lambda _settings: mongo,
        create_milvus=fail_milvus,
        create_redis=lambda _settings: redis,
    )
    app.state.skip_legacy_startup = True

    try:
        async with app.router.lifespan_context(app):
            assert app.state.dependency_health == {
                "mongodb": "ok",
                "milvus": "unavailable",
                "redis": "ok",
            }
    finally:
        del app.state.service_factories
        del app.state.skip_legacy_startup

    assert mongo.closed == 1
    assert redis.closed == 1
