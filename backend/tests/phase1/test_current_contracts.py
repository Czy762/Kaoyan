import json

import pytest


def _sse_events(body: str) -> list[tuple[str, dict]]:
    events = []
    for frame in body.strip().split("\n\n"):
        fields = dict(line.split(": ", 1) for line in frame.splitlines())
        events.append((fields["event"], json.loads(fields["data"])))
    return events


@pytest.mark.anyio
async def test_dialog_stream_is_authenticated_post_sse(app_client, auth_headers):
    """Removing the canonical POST stream or its terminal events breaks clients."""
    response = await app_client.post(
        "/api/conversations/test-session/turns",
        headers=auth_headers,
        json={"message": "午餐清淡一点", "profile_ids": []},
    )

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/event-stream")
    assert _sse_events(response.text) == [
        ("accepted", {"type": "accepted", "conversation_id": "test-session"}),
        ("completed", {"type": "completed", "conversation_id": "test-session"}),
    ]


@pytest.mark.anyio
async def test_dialog_stream_rejects_requests_without_bearer_auth(app_client):
    """Dropping the route dependency would expose conversation data anonymously."""
    response = await app_client.post(
        "/api/conversations/test-session/turns",
        json={"message": "午餐清淡一点", "profile_ids": []},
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
