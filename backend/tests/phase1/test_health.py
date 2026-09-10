import pytest


@pytest.mark.anyio
async def test_health_exposes_storage_dependencies(app_client):
    """A missing or stale lifecycle health state must not be hidden from callers."""
    response = await app_client.get("/health")

    assert response.status_code == 200
    assert response.json()["dependencies"] == {
        "mongodb": "ok",
        "milvus": "ok",
        "redis": "ok",
    }
