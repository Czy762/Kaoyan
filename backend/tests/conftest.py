"""Deterministic application fixtures for migration-phase contract tests."""
from __future__ import annotations

import os
from collections.abc import AsyncIterator
from pathlib import Path
import sys

import pytest
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials
from httpx import ASGITransport, AsyncClient


_TEST_ENVIRONMENT = {
    "SQLITE_PATH": ":memory:",
    "REDIS_HOST": "",
    "FAISS_INDEX_PATH": "./.pytest-faiss",
    "OPENAI_API_KEY": "",
    "TESTING": "1",
}

BACKEND_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_ROOT))

for _name, _value in _TEST_ENVIRONMENT.items():
    os.environ[_name] = _value

from app.main import app
from app.routers.auth import get_current_user, security

_MISSING = object()


async def _test_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(security),
) -> dict[str, str]:
    if credentials is None or credentials.scheme.lower() != "bearer" or credentials.credentials != "test-token":
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid test token")
    return {"user_id": "test-user", "role": "user"}


async def _unrelated_dependency() -> None:
    """A stand-in dependency used to prove fixture isolation."""


@pytest.fixture
def unrelated_override():
    """Install an unrelated override and assert app_client preserves it."""
    previous = app.dependency_overrides.get(_unrelated_dependency, _MISSING)

    async def replacement() -> None:
        return None

    app.dependency_overrides[_unrelated_dependency] = replacement
    yield
    assert app.dependency_overrides.get(_unrelated_dependency) is replacement
    if previous is _MISSING:
        app.dependency_overrides.pop(_unrelated_dependency, None)
    else:
        app.dependency_overrides[_unrelated_dependency] = previous


@pytest.fixture
def auth_headers() -> dict[str, str]:
    return {"Authorization": "Bearer test-token"}


@pytest.fixture
async def app_client() -> AsyncIterator[AsyncClient]:
    """Serve the real FastAPI app with deterministic lifecycle state."""
    previous_auth_override = app.dependency_overrides.get(get_current_user, _MISSING)
    app.state.dependency_health = {
        "mongodb": "ok",
        "milvus": "ok",
        "redis": "ok",
    }
    app.state.skip_legacy_startup = True
    app.dependency_overrides[get_current_user] = _test_current_user
    try:
        async with app.router.lifespan_context(app):
            async with AsyncClient(transport=ASGITransport(app=app), base_url="http://testserver") as client:
                yield client
    finally:
        if previous_auth_override is _MISSING:
            app.dependency_overrides.pop(get_current_user, None)
        else:
            app.dependency_overrides[get_current_user] = previous_auth_override
        del app.state.dependency_health
        del app.state.skip_legacy_startup
