import json
from types import SimpleNamespace

import pytest


def _sse_events(body: str) -> list[tuple[str, dict]]:
    events = []
    for frame in body.strip().split("\n\n"):
        fields = dict(line.split(": ", 1) for line in frame.splitlines())
        events.append((fields["event"], json.loads(fields["data"])))
    return events


class _FakeCursor:
    def __init__(self, docs):
        self._docs = docs

    def skip(self, _n):
        return self

    def limit(self, _n):
        return self

    def sort(self, _k, _o=1):
        return self

    async def __aiter__(self):
        for doc in self._docs:
            yield doc


class _FakeCollection:
    def __init__(self):
        self.docs = []

    async def find_one(self, where):
        for doc in self.docs:
            if all(doc.get(k) == v for k, v in where.items()):
                return dict(doc)
        return None

    async def insert_one(self, doc):
        self.docs.append(dict(doc))

    async def update_one(self, where, update):
        for doc in self.docs:
            if all(doc.get(k) == v for k, v in where.items()):
                doc.update(update.get("$set", {}))
                if "$push" in update:
                    for key, value in update["$push"].items():
                        doc.setdefault(key, []).append(value)
                if "$inc" in update:
                    for key, value in update["$inc"].items():
                        doc[key] = doc.get(key, 0) + value
                return
        raise AssertionError(f"update_one target not found: {where}")

    def find(self, where=None, _projection=None):
        where = where or {}
        return _FakeCursor([doc for doc in self.docs if all(doc.get(k) == v for k, v in where.items())])


class _FakeMongo:
    def __init__(self):
        self.client = object()
        self._collections = {}

    def __getattr__(self, name):
        return self._collections.setdefault(name, _FakeCollection())


class _FakeOrchestrator:
    last_evidence = []
    last_warnings = []
    last_intent = None

    async def stream(self, _context):
        yield "这道题的答案是 1。"


class _FakeRedis:
    client = object()

    async def set_json(self, _key, _value, _ttl):
        return None


@pytest.mark.anyio
async def test_dialog_stream_is_authenticated_post_sse(app_client, auth_headers):
    """Removing the canonical POST stream or its terminal events breaks clients."""
    from app.main import app
    services = app.state.services
    originals = (services.mongo, services.orchestrator, services.model_client, services.redis)
    services.mongo = _FakeMongo()
    services.orchestrator = _FakeOrchestrator()
    services.model_client = None
    services.redis = _FakeRedis()
    try:
        response = await app_client.post(
            "/api/conversations/test-session/turns",
            headers=auth_headers,
            json={"message": "这道极限题怎么做：lim(x→0) sinx/x", "profile_ids": []},
        )
    finally:
        services.mongo, services.orchestrator, services.model_client, services.redis = originals

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/event-stream")
    events = _sse_events(response.text)
    assert events[0][0] == "accepted"
    assert events[0][1]["type"] == "accepted"
    assert events[0][1]["conversation_id"] == "test-session"
    assert events[-1][0] == "completed"
    assert events[-1][1]["type"] == "completed"
    assert events[-1][1]["conversation_id"] == "test-session"


@pytest.mark.anyio
async def test_dialog_stream_rejects_requests_without_bearer_auth(app_client):
    """Dropping the route dependency would expose conversation data anonymously."""
    response = await app_client.post(
        "/api/conversations/test-session/turns",
        json={"message": "这道极限题怎么做", "profile_ids": []},
    )

    assert response.status_code == 401


@pytest.mark.anyio
async def test_dialog_stream_rejects_blank_messages(app_client, auth_headers):
    """Accepting blank turns would create unusable conversation records."""
    response = await app_client.post(
        "/api/conversations/test-session/turns",
        headers=auth_headers,
        json={"message": "   ", "profile_ids": []},
    )

    assert response.status_code == 422


@pytest.mark.anyio
async def test_app_client_preserves_unrelated_dependency_overrides(unrelated_override, app_client):
    """Fixture cleanup must not discard isolation installed by another fixture."""
    response = await app_client.get("/health")

    assert response.status_code == 200
