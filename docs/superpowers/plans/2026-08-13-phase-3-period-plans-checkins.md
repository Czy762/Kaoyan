# Phase 3 Period Plans, Check-ins and Rolling Replanning Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add safe 3-day, 7-day and 30-day meal programs with per-meal locking, daily check-ins, versioned local replanning and transparent nutrition trends.

**Architecture:** Period plans are immutable versioned MongoDB documents. A rolling planner optimizes short windows, persists a constraint ledger, and emits local patches instead of replacing confirmed meals. Check-ins become recent-memory evidence only after explicit user confirmation.

**Tech Stack:** FastAPI, Pydantic 2, PyMongo Async, Redis, OR-Tools CP-SAT, Vue 3, Pinia, Element Plus, ECharts, pytest, Vitest.

## Global Constraints

- Supported horizons are exactly 3, 7 and 30 days in this phase.
- Every planned dish must pass the Phase 2 recipe allowlist and safety validator.
- Locked and completed meals are immutable unless the user explicitly unlocks them.
- Replanning changes the smallest feasible set of future meals and records why each change was necessary.
- Nutrition trends are calculated per person and preserve source/confidence metadata.
- A missed check-in is not interpreted as non-adherence or a health signal.
- Check-in observations require confirmation before becoming recent memory.
- The workspace currently lacks `.git`; defer commit steps until repository metadata is restored.

---

### Task 1: Define Period Plan, Version and Check-in Contracts

**Files:**
- Create: `backend/app/period_plans/__init__.py`
- Create: `backend/app/period_plans/models.py`
- Create: `backend/app/period_plans/repository.py`
- Create: `backend/tests/phase3/test_period_plan_models.py`
- Modify: `backend/app/repositories/mongo.py`

**Interfaces:**
- `PeriodPlan(id, user_id, horizon_days, start_date, participants, active_version, status)`
- `PlanVersion(plan_id, version, parent_version, days, locks, constraint_ledger, created_by_turn)`
- `MealCheckin(plan_id, date, meal_slot, status, actual_recipe_ids, notes, confirmed)`
- `PeriodPlanRepository.compare_and_append_version(plan_id, expected_version, patch) -> PlanVersion`

- [ ] **Step 1: Write failing validation and optimistic-lock tests**

```python
@pytest.mark.parametrize("days", [1, 5, 14])
def test_unsupported_horizon_is_rejected(days):
    with pytest.raises(ValidationError):
        PeriodPlanCreate(horizon_days=days, start_date=date.today(), participants=["p1"])

@pytest.mark.anyio
async def test_stale_plan_version_is_rejected(period_repo, saved_plan):
    with pytest.raises(VersionConflict):
        await period_repo.compare_and_append_version(saved_plan.id, expected_version=0, patch=[])
```

- [ ] **Step 2: Run the tests and confirm they fail**

Run: `python -m pytest backend/tests/phase3/test_period_plan_models.py -q`

Expected: period-plan modules are missing.

- [ ] **Step 3: Implement immutable version models and Mongo indexes**

Create unique indexes on `(plan_id, version)` and `(user_id, status)`, and a lookup index on `(plan_id, date, meal_slot)` for check-ins. Store user timezone and local dates explicitly.

- [ ] **Step 4: Implement optimistic version append**

Use a conditional update on `active_version`; a stale client receives HTTP `409` with the current version rather than silently overwriting another turn.

- [ ] **Step 5: Verify the task**

Run: `python -m pytest backend/tests/phase3/test_period_plan_models.py -q`

Expected: horizon, date, lock, version-conflict and index tests pass.

- [ ] **Step 6: Commit**

```powershell
git add backend/app/period_plans backend/app/repositories/mongo.py backend/tests/phase3/test_period_plan_models.py
git commit -m "feat: add versioned period plan contracts"
```

---

### Task 2: Implement Rolling 3-, 7- and 30-Day Planning

**Files:**
- Create: `backend/app/period_plans/planner.py`
- Create: `backend/app/period_plans/diversity.py`
- Create: `backend/tests/phase3/test_period_planner.py`
- Modify: `backend/app/planning/optimizer.py`
- Modify: `backend/app/nutrition/calculator.py`

**Interfaces:**
- `PeriodPlanner.create(request, profiles, candidates) -> PlanVersion`
- `RollingWindowPolicy.windows(horizon_days) -> tuple[PlanningWindow, ...]`
- `DiversityScorer.score(days) -> DiversitySummary`

- [ ] **Step 1: Write failing horizon and cross-day diversity tests**

```python
@pytest.mark.parametrize("days", [3, 7, 30])
def test_period_planner_returns_exact_number_of_days(period_planner, days):
    plan = period_planner.create(request(days), [profile()], candidate_recipes())
    assert len(plan.days) == days

def test_same_primary_recipe_is_not_repeated_on_adjacent_days(period_planner):
    plan = period_planner.create(request(7), [profile()], candidate_recipes())
    assert no_adjacent_primary_repeat(plan.days)
```

- [ ] **Step 2: Run the tests and confirm they fail**

Run: `python -m pytest backend/tests/phase3/test_period_planner.py -q`

Expected: rolling planner is missing.

- [ ] **Step 3: Implement bounded rolling windows**

Plan 3 days directly, 7 days in overlapping 3-day windows, and 30 days in overlapping 7-day windows. Carry locks, nutrition balance and recent recipe history into the next window. This keeps CP-SAT problems bounded and makes partial regeneration fast.

- [ ] **Step 4: Add cross-day objectives**

Penalize adjacent primary-dish repetition, repeated cooking methods, narrow food-group coverage and excessive daily energy swings. Treat these as soft objectives after hard safety and availability constraints.

- [ ] **Step 5: Aggregate per-person daily and period nutrition**

Return daily totals, rolling averages, target bands, missing-data counts and confidence. Never present a nutrient as exact when any contributing recipe is estimated.

- [ ] **Step 6: Verify the task**

Run: `python -m pytest backend/tests/phase3/test_period_planner.py -q`

Expected: all horizons, hard safety, cross-day diversity, rolling-window continuity and per-person aggregation pass.

- [ ] **Step 7: Commit**

```powershell
git add backend/app/period_plans/planner.py backend/app/period_plans/diversity.py backend/app/planning/optimizer.py backend/app/nutrition/calculator.py backend/tests/phase3/test_period_planner.py
git commit -m "feat: add rolling multi-day meal planning"
```

---

### Task 3: Add Locks and Minimal-Change Replanning

**Files:**
- Create: `backend/app/period_plans/replanner.py`
- Create: `backend/tests/phase3/test_period_replanner.py`
- Modify: `backend/app/period_plans/models.py`
- Modify: `backend/app/period_plans/repository.py`

**Interfaces:**
- `PeriodReplanner.replan(current, change, effective_profile) -> PlanPatch`
- `PeriodReplanner.lock(plan_id, version, paths) -> PlanVersion`
- `PeriodReplanner.unlock(plan_id, version, paths, user_confirmed) -> PlanVersion`

- [ ] **Step 1: Write failing preservation and safety-conflict tests**

```python
def test_replan_preserves_unaffected_and_locked_meals(replanner, seven_day_plan):
    patch = replanner.replan(seven_day_plan, change(day=4, slot="lunch", max_minutes=15), profile())
    assert all(op.path.startswith("/days/3/lunch") for op in patch.operations)

def test_new_allergy_flags_locked_conflict_without_replacing_it(replanner, locked_plan):
    result = replanner.replan(locked_plan, new_allergy("虾"), profile())
    assert result.requires_confirmation is True
    assert result.operations == []
```

- [ ] **Step 2: Run the tests and confirm they fail**

Run: `python -m pytest backend/tests/phase3/test_period_replanner.py -q`

Expected: replanner is missing.

- [ ] **Step 3: Implement affected-subgraph calculation**

Map changed constraints to affected people, dates, meal slots and nutrition windows. Freeze every other variable before solving. Score candidate patches by count of changed meals first, then soft-quality loss.

- [ ] **Step 4: Handle locked safety conflicts explicitly**

Never serve a newly unsafe locked meal. Mark it `blocked_by_safety`, explain the conflict and request confirmation to replace or unlock it; do not mutate it behind the user's back.

- [ ] **Step 5: Persist patch provenance**

Store changed constraint IDs, unchanged paths, solver objective delta, previous version and originating conversation turn.

- [ ] **Step 6: Verify the task**

Run: `python -m pytest backend/tests/phase3/test_period_replanner.py -q`

Expected: local update, locked preservation, safety conflict, optimistic concurrency and provenance tests pass.

- [ ] **Step 7: Commit**

```powershell
git add backend/app/period_plans/replanner.py backend/app/period_plans/models.py backend/app/period_plans/repository.py backend/tests/phase3/test_period_replanner.py
git commit -m "feat: add minimal-change period replanning"
```

---

### Task 4: Add Check-ins and Confirmed Feedback to Recent Memory

**Files:**
- Create: `backend/app/period_plans/checkins.py`
- Create: `backend/tests/phase3/test_checkins.py`
- Modify: `backend/app/memory/service.py`
- Modify: `backend/app/period_plans/repository.py`

**Interfaces:**
- `CheckinService.record(command, user_id) -> MealCheckin`
- `CheckinService.propose_memory(checkin) -> list[MemoryCandidate]`
- `CheckinService.day_progress(plan_id, local_date) -> DayProgress`

- [ ] **Step 1: Write failing idempotency and confirmation tests**

```python
@pytest.mark.anyio
async def test_duplicate_checkin_request_is_idempotent(checkin_service):
    first = await checkin_service.record(command(key="k1"), "u1")
    second = await checkin_service.record(command(key="k1"), "u1")
    assert first.id == second.id

@pytest.mark.anyio
async def test_note_does_not_enter_memory_before_confirmation(checkin_service, memory_repo):
    checkin = await checkin_service.record(command(note="最近不想吃辣", confirmed=False), "u1")
    assert await memory_repo.find_by_source(checkin.id) == []
```

- [ ] **Step 2: Run the tests and confirm they fail**

Run: `python -m pytest backend/tests/phase3/test_checkins.py -q`

Expected: check-in service is missing.

- [ ] **Step 3: Implement idempotent check-ins**

Support `completed`, `partially_completed`, `replaced` and `skipped` without assigning intent to a skipped meal. Record actual recipe IDs and portions when supplied; validate replacements through the same recipe safety path.

- [ ] **Step 4: Create explicit memory proposals**

Extract preference or habit candidates from confirmed notes, show the interpreted fact to the user, and call `MemoryService.confirm` only after acceptance. Link the memory evidence to the check-in ID.

- [ ] **Step 5: Verify the task**

Run: `python -m pytest backend/tests/phase3/test_checkins.py -q`

Expected: idempotency, replacement safety, timezone, progress and confirmation-boundary tests pass.

- [ ] **Step 6: Commit**

```powershell
git add backend/app/period_plans/checkins.py backend/app/period_plans/repository.py backend/app/memory/service.py backend/tests/phase3/test_checkins.py
git commit -m "feat: add meal check-ins and memory feedback"
```

---

### Task 5: Expose Period-Plan APIs and Stream Replanning Progress

**Files:**
- Create: `backend/app/routers/period_plans.py`
- Create: `backend/tests/phase3/test_period_plan_api.py`
- Modify: `backend/app/main.py`
- Modify: `backend/app/conversation/models.py`

**Interfaces:**
- `POST /api/period-plans`
- `GET /api/period-plans/{plan_id}`
- `POST /api/period-plans/{plan_id}/replan`
- `POST /api/period-plans/{plan_id}/locks`
- `POST /api/period-plans/{plan_id}/checkins`
- `GET /api/period-plans/{plan_id}/nutrition`

- [ ] **Step 1: Write failing authorization and API contract tests**

```python
@pytest.mark.anyio
async def test_user_cannot_read_another_users_plan(app_client, user_token, other_plan):
    response = await app_client.get(
        f"/api/period-plans/{other_plan.id}", headers={"Authorization": f"Bearer {user_token}"}
    )
    assert response.status_code == 404

@pytest.mark.anyio
async def test_replan_requires_expected_version(app_client, auth_headers, plan):
    response = await app_client.post(f"/api/period-plans/{plan.id}/replan", headers=auth_headers, json={})
    assert response.status_code == 422
```

- [ ] **Step 2: Run the tests and confirm they fail**

Run: `python -m pytest backend/tests/phase3/test_period_plan_api.py -q`

Expected: period-plan router is missing.

- [ ] **Step 3: Implement owner-scoped endpoints**

Resolve ownership from the access token, not request JSON. Use `202 Accepted` plus a stream URL for long 30-day jobs; 3- and 7-day requests may finish inline when within the latency budget.

- [ ] **Step 4: Reuse typed conversation events**

Emit `accepted`, window progress, `plan_patch`, warning and `completed` events. Persist the final version before completion and support idempotency keys on create, replan and check-in writes.

- [ ] **Step 5: Verify the task**

Run: `python -m pytest backend/tests/phase3/test_period_plan_api.py -q`

Expected: owner isolation, validation, idempotency, streaming and version-conflict tests pass.

- [ ] **Step 6: Commit**

```powershell
git add backend/app/routers/period_plans.py backend/app/main.py backend/app/conversation/models.py backend/tests/phase3/test_period_plan_api.py
git commit -m "feat: expose period planning and check-in APIs"
```

---

### Task 6: Build the Period Planning and Check-in Frontend Module

**Files:**
- Create: `frontend/src/views/front/PeriodPlan.vue`
- Create: `frontend/src/components/period/PeriodToolbar.vue`
- Create: `frontend/src/components/period/PlanCalendar.vue`
- Create: `frontend/src/components/period/MealCheckinDialog.vue`
- Create: `frontend/src/components/period/NutritionTrend.vue`
- Create: `frontend/src/stores/periodPlan.js`
- Create: `frontend/src/api/periodPlans.js`
- Create: `frontend/src/components/period/__tests__/PlanCalendar.test.js`
- Create: `frontend/src/views/front/__tests__/PeriodPlan.test.js`
- Modify: `frontend/src/router/frontRoutes.js`
- Modify: `frontend/src/components/FrontLayout.vue`

**Interfaces:**
- Route: `/period-plan`
- Store actions: `createPlan`, `loadPlan`, `lockMeals`, `replan`, `checkin`
- UI modes: horizon selection, calendar/list view, nutrition view, version-conflict recovery.

- [ ] **Step 1: Write failing interaction tests**

```javascript
it('offers only 3, 7 and 30 day horizons', () => {
  const wrapper = mount(PeriodToolbar)
  expect(wrapper.findAll('[data-horizon]').map(x => x.attributes('data-horizon'))).toEqual(['3', '7', '30'])
})

it('keeps locked meal cards unchanged after a patch', async () => {
  const wrapper = mount(PeriodPlan, { global: testPlugins() })
  await applyServerPatch(wrapper, localLunchOnlyPatch)
  expect(wrapper.get('[data-meal="locked-dinner"]').text()).toContain('已锁定')
})
```

- [ ] **Step 2: Run the tests and confirm they fail**

Run: `pnpm --dir frontend test -- --run src/components/period src/views/front/__tests__/PeriodPlan.test.js`

Expected: period components and route are missing.

- [ ] **Step 3: Build horizon and calendar views**

Use the approved mint/emerald tokens and Element Plus. Show seven days at a time for 30-day plans, with keyboard-accessible week navigation. Each meal card shows dish, portion, safety status, nutrition-confidence badge, lock and check-in action.

- [ ] **Step 4: Apply server patches without resetting view state**

Update only paths listed in the patch, preserve expanded days and scroll position, and surface version conflicts with a reload/compare prompt.

- [ ] **Step 5: Add nutrition trends and check-in dialog**

Chart per-person values separately, distinguish estimates visually and include a table alternative for accessibility. Confirm interpreted memory candidates after check-in instead of silently saving them.

- [ ] **Step 6: Verify the task**

```powershell
pnpm --dir frontend test -- --run src/components/period src/views/front/__tests__/PeriodPlan.test.js
pnpm --dir frontend build
```

Expected: tests and production build pass without route or accessibility warnings.

- [ ] **Step 7: Commit**

```powershell
git add frontend/src/views/front/PeriodPlan.vue frontend/src/components/period frontend/src/stores/periodPlan.js frontend/src/api/periodPlans.js frontend/src/router/frontRoutes.js frontend/src/components/FrontLayout.vue
git commit -m "feat: add period planning and check-in interface"
```

---

### Task 7: Gate Phase 3 with Rolling-Plan and Check-in Harnesses

**Files:**
- Create: `harness/datasets/period_plans.zh-CN.jsonl`
- Create: `harness/run_phase3.py`
- Create: `backend/tests/phase3/test_phase3_acceptance.py`
- Create: `reports/phase3/.gitkeep`

**Interfaces:**
- `python harness/run_phase3.py --base-url http://localhost:8000 --output reports/phase3/latest.json`

- [ ] **Step 1: Add failing end-to-end cases**

Cover all horizons, an allergy introduced after planning, a locked meal conflict, a one-slot time-budget change, unequal participant portions, duplicate check-in, replacement dish validation and an unconfirmed preference note.

- [ ] **Step 2: Run and record the expected pre-integration failure**

Run: `python harness/run_phase3.py --base-url http://localhost:8000 --output reports/phase3/pre-integration.json`

Expected: non-zero exit with stable failing case IDs.

- [ ] **Step 3: Implement scoring gates**

Require horizon completeness `100%`, recipe existence `100%`, hard safety `100%`, unaffected-meal preservation `100%`, locked-meal preservation `100%` except explicit safety blocking, duplicate write count `0`, and per-person nutrition availability `100%` with confidence labels.

- [ ] **Step 4: Run the complete Phase 3 gate**

```powershell
python -m pytest backend/tests/phase3 -q
pnpm --dir frontend test -- --run src/components/period src/views/front/__tests__/PeriodPlan.test.js
python harness/run_phase3.py --base-url http://localhost:8000 --output reports/phase3/latest.json
```

Expected: tests pass and harness exits `0`.

- [ ] **Step 5: Commit**

```powershell
git add harness/datasets/period_plans.zh-CN.jsonl harness/run_phase3.py backend/tests/phase3/test_phase3_acceptance.py reports/phase3/.gitkeep
git commit -m "test: add period planning acceptance harness"
```

---

## Phase 3 Completion Gate

Run:

```powershell
python -m pytest backend/tests/phase3 -q
pnpm --dir frontend test -- --run src/components/period src/views/front/__tests__/PeriodPlan.test.js
pnpm --dir frontend build
python harness/run_phase3.py --base-url http://localhost:8000 --output reports/phase3/latest.json
```

Expected outcomes:

- Users can create complete 3-, 7- and 30-day plans from safe database recipes.
- Locks, completed meals and unrelated days survive replanning.
- Check-ins are idempotent and feed memory only through explicit confirmation.
- Nutrition is visible per person, per day and across the selected period with confidence metadata.
- Thirty-day planning remains responsive through bounded rolling windows and asynchronous progress.

