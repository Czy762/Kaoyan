"""核心链路测试（阶段 2）：对话 SSE、知识库、上传、错题本、备考计划、练习判分。

用内存 fake Mongo/Redis/编排器替换真实依赖，验证端到端链路与数据落库，
不依赖外部服务，可离线运行。
"""
from __future__ import annotations

import io
from types import SimpleNamespace
from typing import Any

import pytest


# ---------- Fake 存储 ----------

class FakeCursor:
    def __init__(self, docs: list[dict[str, Any]]) -> None:
        self._docs = docs

    def skip(self, _n: int) -> "FakeCursor":
        return self

    def limit(self, _n: int) -> "FakeCursor":
        return self

    def sort(self, _key, _order=1) -> "FakeCursor":
        return self

    def to_list(self, length: int | None = None) -> list[dict[str, Any]]:
        return self._docs[:length] if length else list(self._docs)

    async def __aiter__(self):
        for doc in self._docs:
            yield doc


def _matches(doc: dict[str, Any], where: dict[str, Any]) -> bool:
    for key, expected in where.items():
        if key not in doc:
            return False
        value = doc[key]
        if isinstance(expected, dict) and "$in" in expected:
            if value not in expected["$in"]:
                return False
        elif value != expected:
            return False
    return True


def _apply_update(doc: dict[str, Any], update: dict[str, Any]) -> None:
    for op, payload in update.items():
        if op == "$set":
            doc.update(payload)
        elif op == "$push":
            for key, value in payload.items():
                doc.setdefault(key, []).append(value)
        elif op == "$inc":
            for key, value in payload.items():
                doc[key] = doc.get(key, 0) + value


class FakeCollection:
    def __init__(self) -> None:
        self.docs: list[dict[str, Any]] = []

    async def find_one(self, where: dict[str, Any]) -> dict[str, Any] | None:
        for doc in self.docs:
            if _matches(doc, where):
                return dict(doc)
        return None

    async def insert_one(self, doc: dict[str, Any]) -> SimpleNamespace:
        self.docs.append(dict(doc))
        return SimpleNamespace(inserted_id=doc.get("id"))

    async def update_one(self, where: dict[str, Any], update: dict[str, Any]):
        for doc in self.docs:
            if _matches(doc, where):
                _apply_update(doc, update)
                return SimpleNamespace(modified_count=1)
        return SimpleNamespace(modified_count=0)

    async def delete_one(self, where: dict[str, Any]):
        for index, doc in enumerate(self.docs):
            if _matches(doc, where):
                del self.docs[index]
                return SimpleNamespace(deleted_count=1)
        return SimpleNamespace(deleted_count=0)

    async def count_documents(self, where: dict[str, Any] | None = None) -> int:
        where = where or {}
        return sum(1 for doc in self.docs if _matches(doc, where))

    def find(self, where: dict[str, Any] | None = None, _projection=None) -> FakeCursor:
        where = where or {}
        return FakeCursor([dict(doc) for doc in self.docs if _matches(doc, where)])


class FakeMongo:
    """替换 services.mongo：client 非 None 且按集合名提供 FakeCollection。"""

    def __init__(self) -> None:
        self.client = object()
        self._collections: dict[str, FakeCollection] = {}

    def __getattr__(self, name: str) -> FakeCollection:
        collection = self._collections.setdefault(name, FakeCollection())
        return collection


class FakeRedis:
    client = object()

    async def set_json(self, _key: str, _value: dict, _ttl: int) -> None:
        return None


class FakeOrchestrator:
    last_evidence: list[Any] = []
    last_warnings: list[str] = []
    last_intent = None

    async def stream(self, _context: Any):
        yield "sinx/x 是重要极限，"
        yield "其极限值为 1。"


@pytest.fixture
def sse_runtime(app_client):
    """把 app.state.services 替换为内存 fake 依赖（用后恢复）。"""
    from app.main import app
    services = app.state.services
    originals = (services.mongo, services.redis, services.orchestrator, services.model_client)
    services.mongo = FakeMongo()
    services.redis = FakeRedis()
    services.orchestrator = FakeOrchestrator()
    services.model_client = None
    yield services
    services.mongo, services.redis, services.orchestrator, services.model_client = originals


# ---------- 对话 SSE ----------

def _sse_events(body: str) -> list[tuple[str, dict]]:
    events = []
    for frame in body.strip().split("\n\n"):
        fields = dict(line.split(": ", 1) for line in frame.splitlines())
        events.append((fields["event"], json_loads(fields["data"])))
    return events


import json

def json_loads(text: str) -> dict:
    return json.loads(text)


@pytest.mark.anyio
async def test_conversation_sse_full_flow(sse_runtime, auth_headers):
    """对话 SSE 全链路：accepted → token* → completed，且消息与运行记录落库。"""
    response = await _client_post(sse_runtime, auth_headers)
    assert response.status_code == 200, response.text
    assert response.headers["content-type"].startswith("text/event-stream")
    events = _sse_events(response.text)
    event_names = [name for name, _ in events]
    assert event_names[0] == "accepted"
    assert event_names[-1] == "completed"
    assert "token" in event_names
    completed = events[-1][1]
    assert completed["type"] == "completed"
    assert "sinx" in completed["message"]["content"]

    mongo = sse_runtime.mongo
    conversation = await mongo.conversations.find_one({"id": "test-session"})
    assert conversation is not None
    assert conversation["messages"][0]["role"] == "user"
    assert conversation["messages"][-1]["role"] == "assistant"
    assert await mongo.agent_runs.count_documents({}) == 1


async def _client_post(services, auth_headers):
    from httpx import ASGITransport, AsyncClient
    from app.main import app
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://testserver") as client:
        return await client.post(
            "/api/conversations/test-session/turns",
            headers=auth_headers,
            json={"message": "这道极限题怎么做：lim(x→0) sinx/x", "profile_ids": []},
        )


# ---------- 错题本 CRUD ----------

@pytest.mark.anyio
async def test_wrong_book_crud(sse_runtime, auth_headers):
    from httpx import ASGITransport, AsyncClient
    from app.main import app
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://testserver") as client:
        created = await client.post(
            "/api/wrong-book",
            headers=auth_headers,
            json={"subject": "数学", "question_text": "lim(x→0) sinx/x 的值为？", "user_answer": "B", "error_reason": "知识点薄弱"},
        )
        assert created.status_code == 201, created.text
        item = created.json()
        item_id = item["id"]
        assert item["status"] == "未掌握"

        listed = await client.get("/api/wrong-book", headers=auth_headers)
        assert listed.status_code == 200
        assert any(i["id"] == item_id for i in listed.json()["items"])

        reviewed = await client.put(f"/api/wrong-book/{item_id}", headers=auth_headers, json={"action": "review"})
        assert reviewed.status_code == 200
        assert reviewed.json()["review_count"] == 1
        assert reviewed.json()["status"] == "复习中"

        analyzed = await client.post(f"/api/wrong-book/{item_id}/analyze", headers=auth_headers)
        assert analyzed.status_code == 200
        assert analyzed.json()["source"] == "rule"  # 无模型时降级

        deleted = await client.delete(f"/api/wrong-book/{item_id}", headers=auth_headers)
        assert deleted.status_code == 200
        assert await sse_runtime.mongo.wrong_answers.count_documents({}) == 0


# ---------- 备考计划 ----------

@pytest.mark.anyio
async def test_study_plan_generate_save_progress(sse_runtime, auth_headers):
    from httpx import ASGITransport, AsyncClient
    from app.main import app
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://testserver") as client:
        generated = await client.post(
            "/api/study-plans/generate",
            headers=auth_headers,
            json={"subjects": ["数学"], "daily_hours": 6, "phase_months": {"基础": 2, "强化": 3, "冲刺": 1}},
        )
        assert generated.status_code == 200, generated.text
        tasks = generated.json()["tasks"]
        assert len(tasks) == 9  # 数学 3 阶段 × 3 任务
        assert all("key" in task and "done" in task for task in tasks)

        saved = await client.post("/api/study-plans", headers=auth_headers, json={
            "title": "我的数学计划", "subjects": ["数学"], "daily_hours": 6,
            "phase_months": {"基础": 2, "强化": 3, "冲刺": 1}, "tasks": tasks,
        })
        assert saved.status_code == 201, saved.text
        plan_id = saved.json()["id"]
        assert saved.json()["progress"] == 0

        first_key = tasks[0]["key"]
        tasks[0]["done"] = True
        updated = await client.put(f"/api/study-plans/{plan_id}", headers=auth_headers, json={"tasks": tasks})
        assert updated.status_code == 200
        assert updated.json()["progress"] == round(1 / 9 * 100, 1)

        listed = await client.get("/api/study-plans", headers=auth_headers)
        assert listed.status_code == 200
        assert listed.json()["total"] == 1


# ---------- 练习出题与判分 ----------

@pytest.mark.anyio
async def test_exercise_generate_and_grade(sse_runtime, auth_headers):
    from httpx import ASGITransport, AsyncClient
    from app.main import app
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://testserver") as client:
        generated = await client.post("/api/exercises/generate", headers=auth_headers, json={"subject": "数学", "count": 3})
        assert generated.status_code == 200, generated.text
        questions = generated.json()["questions"]
        assert len(questions) == 3
        assert all("answer" not in q for q in questions)  # 不泄露答案

        graded = await client.post("/api/exercises/grade", headers=auth_headers, json={
            "answers": [{"question_id": q["question_id"], "answer": "A"} for q in questions],
        })
        assert graded.status_code == 200, graded.text
        result = graded.json()
        assert result["total"] == 3
        assert all("correct_answer" in r and "analysis" in r for r in result["results"])


# ---------- 上传 ----------

@pytest.mark.anyio
async def test_question_image_upload(sse_runtime, auth_headers):
    from httpx import ASGITransport, AsyncClient
    from app.main import app
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://testserver") as client:
        response = await client.post(
            "/api/uploads",
            headers=auth_headers,
            files={"file": ("question.png", io.BytesIO(b"\x89PNG\r\n\x1a\nfake-image-bytes"), "image/png")},
            data={"kind": "question"},
        )
        assert response.status_code == 200, response.text
        body = response.json()
        assert body["kind"] == "question"
        uploads = sse_runtime.mongo.uploads.find({}).to_list()
        assert len(uploads) == 1
        assert uploads[0]["owner_id"] == "test-user"
