# Phase 1 Baseline Repair and Data Migration Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace the split SQLite/JSON/FAISS runtime with tested MongoDB, Milvus and Redis foundations while fixing the known broken API and frontend paths.

**Architecture:** Introduce typed domain models and repository interfaces before switching storage. Run an idempotent migration with validation and retain the original data as read-only rollback input.

**Tech Stack:** FastAPI, Pydantic 2, PyMongo Async, PyMilvus, Redis asyncio client, pytest, Vue 3, Axios fetch streaming, Vitest, Docker Compose.

## Global Constraints

- No business feature may read SQLite or recipe JSON after the storage cutover.
- Do not delete or rewrite legacy source data.
- All repository methods are asynchronous.
- Application services depend on repository protocols, not concrete database clients.
- Use one frontend request client and one set of active user pages.
- Every known defect receives a regression test before its fix.
- The workspace currently lacks `.git`; defer commits until repository metadata is restored.

---

### Task 1: Establish a Reproducible Test Baseline

**Files:**
- Create: `backend/tests/conftest.py`
- Create: `backend/tests/phase1/test_health.py`
- Create: `backend/tests/phase1/test_current_contracts.py`
- Create: `backend/pytest.ini`
- Create: `backend/app/routers/conversation.py`
- Modify: `backend/app/main.py`
- Modify: `backend/app/requirements.txt`
- Modify: `frontend/package.json`

**Interfaces:**
- Produces: `app_client` pytest fixture and deterministic environment overrides.
- Produces: frontend `test` and `test:e2e` commands used by all later tasks.

- [ ] **Step 1: Add failing health and contract tests**

```python
@pytest.mark.anyio
async def test_health_exposes_storage_dependencies(app_client):
    response = await app_client.get("/health")
    assert response.status_code == 200
    assert response.json()["dependencies"] == {
        "mongodb": "ok",
        "milvus": "ok",
        "redis": "ok",
    }

@pytest.mark.anyio
async def test_dialog_stream_is_authenticated_post_sse(app_client, auth_headers):
    response = await app_client.post(
        "/api/conversations/test-session/turns",
        headers=auth_headers,
        json={"message": "午餐清淡一些", "profile_ids": []},
    )
    assert response.status_code != 404
```

- [ ] **Step 2: Run the tests and capture the expected failures**

Run: `python -m pytest backend/tests/phase1/test_health.py backend/tests/phase1/test_current_contracts.py -v`

Expected: failure because dependency health and the new conversation route do not exist.

- [ ] **Step 3: Add test dependencies and deterministic fixtures**

Add `pytest`, `pytest-asyncio`, `httpx`, `testcontainers`, and `respx` to backend test dependencies. Configure `asyncio_mode = auto`, isolate environment variables, and override authentication through FastAPI dependencies.

- [ ] **Step 4: Implement the minimum green baseline contracts**

Make `/health` read dependency health from lifespan-scoped application state with deterministic test overrides. Add an authenticated `POST /api/conversations/{conversation_id}/turns` SSE route that validates the request, emits typed `accepted` and `completed` events, and does not yet perform Agent reasoning. Later tasks replace its minimal service without changing the public route.

- [ ] **Step 5: Verify the test runner and baseline contracts are green**

Run: `python -m pytest backend/tests/phase1 -q`

Expected: tests collect without fixture errors and pass with deterministic fake dependency health and authentication overrides.

- [ ] **Step 6: Commit**

```powershell
git add backend/tests backend/pytest.ini backend/app/requirements.txt backend/app/main.py backend/app/routers/conversation.py frontend/package.json
git commit -m "test: establish migration baseline"
```

### Task 2: Add Canonical Domain Models and Repository Protocols

**Files:**
- Create: `backend/app/domain/models.py`
- Create: `backend/app/domain/repositories.py`
- Create: `backend/app/domain/errors.py`
- Create: `backend/tests/phase1/test_domain_models.py`
- Modify: `backend/app/schemas/__init__.py`

**Interfaces:**
- Produces: `Recipe`, `Profile`, `MemoryItem`, `ConversationState`, `MealPlan`, `MedicalReport`.
- Produces: `RecipeRepository`, `ProfileRepository`, `PlanRepository`, `ConversationRepository` protocols.

- [ ] **Step 1: Write validation tests for canonical IDs and nutrition basis**

```python
def test_recipe_requires_canonical_id_and_nutrition_basis():
    with pytest.raises(ValidationError):
        Recipe.model_validate({"name": "清蒸鱼", "nutrition": {"protein_g": 20}})

def test_profile_uses_height_cm_not_height():
    profile = Profile.model_validate({
        "id": "profile-1", "owner_id": "user-1", "name": "测试用户",
        "height_cm": 170, "weight_kg": 65,
    })
    assert profile.height_cm == 170
    assert "height" not in profile.model_dump()
```

- [ ] **Step 2: Run the focused tests**

Run: `python -m pytest backend/tests/phase1/test_domain_models.py -v`

Expected: import failure for `backend.app.domain.models`.

- [ ] **Step 3: Implement focused Pydantic models**

Use `Field(default_factory=list)` and `Field(default_factory=dict)` for mutable values. Define `NutritionBasis` with `basis_type`, `basis_amount_g`, `source`, `confidence`, and nutrient fields. Use `recipe_id` consistently at API boundaries.

- [ ] **Step 4: Define asynchronous repository protocols**

```python
class RecipeRepository(Protocol):
    async def get(self, recipe_id: str) -> Recipe | None: ...
    async def get_enabled(self, recipe_ids: Sequence[str]) -> list[Recipe]: ...
    async def upsert_many(self, recipes: Sequence[Recipe]) -> int: ...

class ProfileRepository(Protocol):
    async def get_owned(self, profile_id: str, owner_id: str) -> Profile | None: ...
    async def list_owned(self, owner_id: str, page: int, page_size: int) -> tuple[list[Profile], int]: ...
```

- [ ] **Step 5: Run domain tests**

Run: `python -m pytest backend/tests/phase1/test_domain_models.py -q`

Expected: PASS.

- [ ] **Step 6: Commit**

```powershell
git add backend/app/domain backend/app/schemas backend/tests/phase1/test_domain_models.py
git commit -m "feat: define canonical diet domain models"
```

### Task 3: Connect MongoDB, Milvus and Redis Through Application Lifespan

**Files:**
- Create: `backend/app/infrastructure/mongo.py`
- Create: `backend/app/infrastructure/milvus.py`
- Create: `backend/app/infrastructure/redis_state.py`
- Create: `backend/app/infrastructure/repositories.py`
- Create: `backend/tests/phase1/test_infrastructure_health.py`
- Modify: `backend/app/core/config.py`
- Modify: `backend/app/main.py`
- Modify: `.env.example`
- Modify: `backend/app/requirements.txt`

**Interfaces:**
- Produces: `MongoRepositories` container.
- Produces: `MilvusSearchStore.health() -> bool`.
- Produces: `RedisStateStore.health() -> bool`.
- Produces: `app.state.services` with one event-loop-bound client per dependency.

- [ ] **Step 1: Write lifespan health tests with fake clients**

```python
@pytest.mark.anyio
async def test_lifespan_reuses_single_async_mongo_client(app):
    async with LifespanManager(app):
        first = app.state.services.mongo.client
        second = app.state.services.mongo.client
        assert first is second
```

- [ ] **Step 2: Run the test to verify missing infrastructure**

Run: `python -m pytest backend/tests/phase1/test_infrastructure_health.py -v`

Expected: failure because `app.state.services` is absent.

- [ ] **Step 3: Add exact configuration fields**

Add `MONGODB_URI`, `MONGODB_DATABASE`, `MILVUS_URI`, `MILVUS_TOKEN`, `REDIS_URL`, connection timeouts, collection names, and index version. Remove duplicate `settings = Settings()` assignment.

- [ ] **Step 4: Implement lifecycle-managed clients**

Create `AsyncMongoClient` once in lifespan, connect Redis with `redis.asyncio.from_url`, connect Milvus through a small adapter, ping all dependencies, and close them on shutdown.

- [ ] **Step 5: Expose dependency health without leaking credentials**

Return dependency states and versions under `/health`; return `503` from `/ready` when a required store is unavailable.

- [ ] **Step 6: Run the infrastructure tests**

Run: `python -m pytest backend/tests/phase1/test_infrastructure_health.py backend/tests/phase1/test_health.py -q`

Expected: PASS.

- [ ] **Step 7: Commit**

```powershell
git add backend/app/infrastructure backend/app/core/config.py backend/app/main.py backend/tests/phase1 .env.example backend/app/requirements.txt
git commit -m "feat: add mongo milvus redis infrastructure"
```

### Task 4: Build Idempotent Migration, Validation and Rollback Commands

**Files:**
- Create: `scripts/migrate_to_mongo.py`
- Create: `scripts/validate_migration.py`
- Create: `scripts/rollback_storage_config.py`
- Create: `backend/app/migration/legacy_reader.py`
- Create: `backend/app/migration/transformers.py`
- Create: `backend/tests/phase1/test_migration.py`
- Create: `docs/migration-guide.md`

**Interfaces:**
- Produces: `migrate(dry_run: bool, batch_size: int) -> MigrationReport`.
- Produces: `validate_migration() -> ValidationReport`.
- Produces: explicit rollback environment file without deleting migrated data.

- [ ] **Step 1: Write idempotency and encoding tests**

```python
@pytest.mark.anyio
async def test_migration_is_idempotent(migration_runner):
    first = await migration_runner.run()
    second = await migration_runner.run()
    assert first.users_written > 0
    assert second.users_written == 0
    assert second.users_unchanged == first.users_written

def test_transformer_preserves_chinese_recipe_name(sample_legacy_recipe):
    recipe = transform_recipe(sample_legacy_recipe)
    assert recipe.name == "番茄炒蛋"
```

- [ ] **Step 2: Run migration tests**

Run: `python -m pytest backend/tests/phase1/test_migration.py -v`

Expected: failure because migration modules do not exist.

- [ ] **Step 3: Implement legacy readers and deterministic transforms**

Read SQLite in read-only mode and JSON with explicit UTF-8. Normalize `id` to `recipe_id`, preserve original IDs, calculate BMI only from valid values, and mark incomplete nutrition as estimated rather than inventing values.

- [ ] **Step 4: Implement dry-run and idempotent upserts**

Use source ID plus version checksum as the unique migration key. `--dry-run` performs all parsing and validation without writes.

- [ ] **Step 5: Implement migration validation**

Compare record counts, unique IDs, owner references, recipe checksums, sampled Chinese text, plan references, and Milvus index counts. Exit nonzero on fatal mismatch.

- [ ] **Step 6: Implement rollback configuration**

Write a reviewed environment override that points the old container definition to legacy paths. Do not delete MongoDB or Milvus data.

- [ ] **Step 7: Run tests and dry-run**

Run: `python -m pytest backend/tests/phase1/test_migration.py -q`

Run: `python scripts/migrate_to_mongo.py --dry-run --batch-size 200`

Expected: PASS and a report with zero fatal errors.

- [ ] **Step 8: Commit**

```powershell
git add scripts backend/app/migration backend/tests/phase1/test_migration.py docs/migration-guide.md
git commit -m "feat: add idempotent storage migration"
```

### Task 5: Repair API Contracts and Remove Runtime Duplication

**Files:**
- Modify: `backend/app/routers/profile.py`
- Modify: `backend/app/routers/recommendation.py`
- Modify: `backend/app/routers/meals.py`
- Modify: `backend/app/routers/multimodal.py`
- Modify: `frontend/src/utils/request.js`
- Modify: `frontend/src/api/archive.js`
- Modify: `frontend/src/api/diet.js`
- Modify: `frontend/src/api/chat.js`
- Modify: `frontend/src/router/frontRoutes.js`
- Modify: `frontend/src/views/front/ChatHall.vue`
- Modify: `frontend/src/views/front/SingleDiet.vue`
- Modify: `frontend/src/components/DishCard.vue`
- Create: `frontend/src/api/__tests__/contracts.test.js`
- Create: `frontend/src/views/front/__tests__/known-bugs.test.js`
- Archive from runtime imports: `frontend/src/views/user/*`

**Interfaces:**
- Produces: one Axios client for JSON and `postEventStream(path, body, handlers)` for SSE.
- Produces: canonical frontend `recipe_id` usage.
- Produces: real plan-save and plan-delete API calls.

- [ ] **Step 1: Write frontend regression tests**

```javascript
it('posts authenticated SSE instead of constructing EventSource GET', async () => {
  await streamConversation('session-1', { message: '少盐' }, handlers)
  expect(fetch).toHaveBeenCalledWith(
    '/api/conversations/session-1/turns',
    expect.objectContaining({ method: 'POST' })
  )
})

it('renders height_cm without a fabricated activity value', () => {
  const wrapper = mountProfileSummary({ height_cm: 168 })
  expect(wrapper.text()).toContain('168 cm')
  expect(wrapper.text()).not.toContain('中等')
})
```

- [ ] **Step 2: Run focused frontend tests**

Run: `pnpm --dir frontend test -- --run src/api/__tests__/contracts.test.js src/views/front/__tests__/known-bugs.test.js`

Expected: failures for GET SSE, field mismatch and missing endpoints.

- [ ] **Step 3: Implement authenticated POST SSE parsing**

Use `fetch`, read `response.body.getReader()`, split SSE frames on blank lines, dispatch typed events, and abort through `AbortController` when the view unmounts.

- [ ] **Step 4: Standardize IDs and routes**

Use `recipe_id` throughout UI data. Route details through `/front/dish-detail/:id`. Map API documents once at the client boundary.

- [ ] **Step 5: Replace simulated actions with API calls**

Pass fine-tune intent to a plan patch endpoint, persist saved plans in MongoDB, and call the history delete endpoint. Disable controls while requests are pending.

- [ ] **Step 6: Remove inactive duplicate imports**

Keep `frontend/src/views/front` as the supported user page tree and ensure router imports cannot resolve legacy `views/user` pages.

- [ ] **Step 7: Run backend and frontend regression tests**

Run: `python -m pytest backend/tests/phase1/test_current_contracts.py -q`

Run: `pnpm --dir frontend test -- --run`

Expected: PASS.

- [ ] **Step 8: Commit**

```powershell
git add backend/app/routers frontend/src
git commit -m "fix: repair user api and streaming contracts"
```

### Task 6: Add Docker Services and Phase 1 Gate

**Files:**
- Modify: `docker-compose.yml`
- Modify: `Dockerfile.backend`
- Modify: `README.md`
- Create: `scripts/bootstrap_mongodb.ps1`
- Create: `backend/tests/phase1/test_compose_contract.py`
- Create: `docs/phase-reports/phase-1-report.md`

**Interfaces:**
- Produces: services `mongodb`, `milvus`, `etcd`, `minio`, `redis`, `worker`, `backend`, `nginx`.
- Produces: deterministic health and readiness checks.

- [ ] **Step 1: Write a Compose contract test**

Parse `docker-compose.yml` and assert required services, named volumes, health checks, dependency conditions, and no SQLite/FAISS runtime environment variables on the backend.

- [ ] **Step 2: Run the contract test**

Run: `python -m pytest backend/tests/phase1/test_compose_contract.py -v`

Expected: failure because MongoDB and Milvus services are absent.

- [ ] **Step 3: Add standalone Milvus and MongoDB services**

Use pinned images, named volumes and health checks. Configure a single-node MongoDB replica set so transactions and future change-stream diagnostics are available. Do not expose database ports publicly unless development profile is enabled.

- [ ] **Step 4: Add worker startup and dependency ordering**

Start the outbox worker only after MongoDB, Milvus and Redis are healthy. Backend readiness depends on required stores rather than container start order alone.

- [ ] **Step 5: Run the complete Phase 1 gate**

```powershell
python -m pytest backend/tests/phase1 -q
pnpm --dir frontend test -- --run
python scripts/migrate_to_mongo.py --dry-run
python scripts/validate_migration.py
```

Expected: all tests pass and migration reports contain zero fatal issues.

- [ ] **Step 6: Record evidence**

Write exact command output summaries, migrated counts, known nonfatal data-quality warnings and rollback command to `docs/phase-reports/phase-1-report.md`.

- [ ] **Step 7: Commit**

```powershell
git add docker-compose.yml Dockerfile.backend README.md scripts/bootstrap_mongodb.ps1 backend/tests/phase1 docs/phase-reports/phase-1-report.md
git commit -m "feat: complete storage migration foundation"
```
