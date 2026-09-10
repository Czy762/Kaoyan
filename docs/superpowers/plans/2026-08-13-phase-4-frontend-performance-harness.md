# Phase 4 Frontend Experience, Performance and Delivery Harness Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Finish the product as a coherent, accessible mint-and-emerald application, remove duplicate and broken frontend paths, prove the response-time targets, and deliver repeatable safety, quality and operations harnesses.

**Architecture:** One active Vue application consumes typed FastAPI contracts through a single API/stream client. Shared design tokens and responsive layouts cover user and admin modules. OpenTelemetry-style request metrics, structured Agent traces and deterministic evaluation datasets provide release gates rather than relying on visual or anecdotal checks.

**Tech Stack:** Vue 3, Vite, Pinia, Element Plus, ECharts, Vitest, Testing Library, Playwright, FastAPI, pytest, Locust, Redis, MongoDB, Milvus, Docker Compose, Nginx.

## Global Constraints

- Preserve the current mint/emerald product identity; do not introduce a new brand palette.
- Element Plus is the only UI component library and SVG icons replace emoji controls.
- Interactive targets are at least 44 by 44 CSS pixels, focus is visible, and text meets WCAG AA contrast.
- The active frontend lives under `frontend/src/views/front`; legacy duplicates are removed only after route and test coverage proves they are unused.
- Chat uses authenticated POST streaming, supports image upload and voice capture, and always lets users verify transcription or uncertain medical extraction.
- P95 first token is below 2 seconds, P95 single-turn end-to-end is below 8 seconds, and average multi-turn latency is below 6 seconds in the declared test profile.
- Safety and recipe-existence gates take precedence over latency; degraded retrieval still cannot invent recipes.
- The workspace currently lacks `.git`; defer commit steps until repository metadata is restored.

---

### Task 1: Consolidate Frontend Routes, API Clients and State Ownership

**Files:**
- Create: `frontend/src/api/client.js`
- Create: `frontend/src/api/stream.js`
- Create: `frontend/src/api/contracts.js`
- Create: `frontend/src/api/__tests__/stream.test.js`
- Create: `frontend/src/router/__tests__/routes.test.js`
- Modify: `frontend/src/router/index.js`
- Modify: `frontend/src/router/frontRoutes.js`
- Modify: `frontend/src/router/adminRoutes.js`
- Modify: `frontend/src/stores/auth.js`
- Modify: `frontend/src/pinia/userStore.js`
- Modify: `frontend/src/pinia/dietStore.js`
- Modify: `frontend/src/pinia/chatStore.js`
- Delete after verification: `frontend/src/utils/request.js`
- Delete after verification: `frontend/src/views/user/`

**Interfaces:**
- `apiClient.request({ method, url, data, signal })`
- `streamPost(url, body, { token, signal, onEvent })`
- One route record for each user and admin screen.

- [ ] **Step 1: Write failing route and authenticated-stream tests**

```javascript
it('sends bearer auth on a POST event stream', async () => {
  await streamPost('/api/conversations/c1/turns', { message: '晚餐清淡些' }, streamOptions())
  expect(fetch).toHaveBeenCalledWith(expect.any(String), expect.objectContaining({
    method: 'POST',
    headers: expect.objectContaining({ Authorization: 'Bearer token-1' })
  }))
})

it('has no duplicate named routes', () => {
  const names = router.getRoutes().map(route => route.name).filter(Boolean)
  expect(new Set(names).size).toBe(names.length)
})
```

- [ ] **Step 2: Run the tests and confirm they fail**

Run: `pnpm --dir frontend test -- --run src/api/__tests__/stream.test.js src/router/__tests__/routes.test.js`

Expected: unified clients are missing and duplicate/legacy paths are detected.

- [ ] **Step 3: Implement one request and one stream client**

Normalize `{ data, error, requestId }`, attach access tokens in one place, refresh once on `401`, parse SSE frames across chunk boundaries, expose cancellation and never retry non-idempotent writes without an idempotency key.

- [ ] **Step 4: Assign state ownership**

Keep authentication in `stores/auth.js`, profile in `userStore`, active plans in `dietStore`/`periodPlan`, and conversation transport in `chatStore`. Do not mirror server plans in component-local state.

- [ ] **Step 5: Remove unused duplicates only after proof**

Run `rg "views/user|utils/request" frontend/src` and require zero active imports before deletion. Keep a migration note mapping old paths to the surviving modules.

- [ ] **Step 6: Verify the task**

```powershell
pnpm --dir frontend test -- --run src/api/__tests__/stream.test.js src/router/__tests__/routes.test.js
pnpm --dir frontend build
```

Expected: tests pass, no duplicate route names, no legacy imports and build succeeds.

- [ ] **Step 7: Commit**

```powershell
git add frontend/src/api frontend/src/router frontend/src/stores frontend/src/pinia frontend/src/utils/request.js frontend/src/views/user
git commit -m "refactor: consolidate frontend routes state and transport"
```

---

### Task 2: Establish the Accessible Mint/Emerald Design System and App Shell

**Files:**
- Create: `frontend/src/styles/tokens.scss`
- Create: `frontend/src/styles/utilities.scss`
- Create: `frontend/src/components/AppIcon.vue`
- Create: `frontend/src/components/SkipLink.vue`
- Create: `frontend/src/components/__tests__/AppShell.test.js`
- Modify: `frontend/src/styles/global.scss`
- Modify: `frontend/src/styles/front.scss`
- Modify: `frontend/src/styles/admin.scss`
- Modify: `frontend/src/components/FrontLayout.vue`
- Modify: `frontend/src/components/AdminLayout.vue`
- Modify: `frontend/src/App.vue`

**Interfaces:**
- CSS tokens for brand, semantic states, surfaces, typography, spacing, radius, shadow and motion.
- Shell breakpoints: compact `<768px`, medium `768-1199px`, wide `>=1200px`.

- [ ] **Step 1: Write failing accessibility and navigation tests**

```javascript
it('provides a skip link and labelled primary navigation', () => {
  const wrapper = mount(FrontLayout, { global: testPlugins() })
  expect(wrapper.get('a[href="#main-content"]').text()).toContain('跳到主要内容')
  expect(wrapper.get('nav').attributes('aria-label')).toBe('主导航')
})

it('uses text alternatives for icon-only controls', () => {
  expect(findUnlabelledIconButtons(mount(FrontLayout, { global: testPlugins() }))).toEqual([])
})
```

- [ ] **Step 2: Run the tests and confirm they fail**

Run: `pnpm --dir frontend test -- --run src/components/__tests__/AppShell.test.js`

Expected: skip link, labels or token-based controls are missing.

- [ ] **Step 3: Implement tokens without changing the visual identity**

Use emerald for primary action, mint for soft surfaces, warm neutral for food content, and existing semantic red/amber/blue for alerts. Define AA-safe text pairs and a high-contrast focus ring. Keep shadows subtle and animation between 120-220 ms; honor `prefers-reduced-motion`.

- [ ] **Step 4: Rebuild the responsive shell**

Wide screens use a stable sidebar/content grid, medium screens use compact navigation, and small screens use a bottom or drawer navigation without hiding core tasks. Maintain a readable content width while allowing data tables to scroll locally.

- [ ] **Step 5: Standardize icons and interaction states**

Use Element Plus SVG icons through `AppIcon`; add hover, active, loading, disabled, empty and error states. Remove emoji used as functional controls.

- [ ] **Step 6: Verify the task**

```powershell
pnpm --dir frontend test -- --run src/components/__tests__/AppShell.test.js
pnpm --dir frontend build
```

Expected: shell tests and build pass at compact, medium and wide viewport fixtures.

- [ ] **Step 7: Commit**

```powershell
git add frontend/src/styles frontend/src/components/AppIcon.vue frontend/src/components/SkipLink.vue frontend/src/components/FrontLayout.vue frontend/src/components/AdminLayout.vue frontend/src/components/__tests__/AppShell.test.js frontend/src/App.vue
git commit -m "feat: establish accessible green design system"
```

---

### Task 3: Redesign Home and Profile Around the Personalized Agent Memory Model

**Files:**
- Create: `frontend/src/components/profile/MemoryTimeline.vue`
- Create: `frontend/src/components/profile/RecentChangeCard.vue`
- Create: `frontend/src/components/profile/MemoryConfirmDialog.vue`
- Create: `frontend/src/components/profile/__tests__/MemoryTimeline.test.js`
- Create: `frontend/src/views/front/__tests__/Profile.test.js`
- Modify: `frontend/src/views/front/Home.vue`
- Modify: `frontend/src/views/front/Profile.vue`
- Modify: `frontend/src/api/user.js`
- Modify: `frontend/src/pinia/userStore.js`

**Interfaces:**
- Profile sections: basic facts, safety restrictions, stable preferences, recent changes, medical dietary facts.
- Memory actions: confirm, correct, archive soft fact, reconfirm safety removal.

- [ ] **Step 1: Write failing field-mapping and safety-removal tests**

```javascript
it('renders height_cm and recent activity change from the API profile', async () => {
  const wrapper = mount(Profile, { global: testPlugins(), props: profileFixture() })
  expect(wrapper.text()).toContain('172 cm')
  expect(wrapper.text()).toContain('近期运动量下降')
})

it('requires reconfirmation before removing an allergy', async () => {
  const wrapper = mount(MemoryTimeline, { props: { items: [allergyMemory()] } })
  await wrapper.get('[data-remove-memory]').trigger('click')
  expect(wrapper.emitted('reconfirm-safety-removal')).toHaveLength(1)
})
```

- [ ] **Step 2: Run the tests and confirm they fail**

Run: `pnpm --dir frontend test -- --run src/components/profile src/views/front/__tests__/Profile.test.js`

Expected: memory components are missing and the current profile mapping fails.

- [ ] **Step 3: Build Agent-first home hierarchy**

Lead with the next useful Agent action, today's plan/check-in, relevant recent-change reminder and compact nutrition snapshot. Keep recipe browsing and administrative concepts secondary.

- [ ] **Step 4: Build transparent memory controls**

Show why a fact is remembered, source date, scope, confidence and expiry. Distinguish long-term, recent and current-session facts visually without presenting memory internals as technical jargon.

- [ ] **Step 5: Fix profile schema usage**

Read `height_cm`, explicit activity fields and typed restrictions from the API contract. Remove fabricated default values and show an honest incomplete state.

- [ ] **Step 6: Verify the task**

Run: `pnpm --dir frontend test -- --run src/components/profile frontend/src/views/front/__tests__`

Expected: mapping, memory provenance, expiry and reconfirmation tests pass.

- [ ] **Step 7: Commit**

```powershell
git add frontend/src/components/profile frontend/src/views/front/Home.vue frontend/src/views/front/Profile.vue frontend/src/views/front/__tests__/Profile.test.js frontend/src/api/user.js frontend/src/pinia/userStore.js
git commit -m "feat: center home and profile on agent memory"
```

---

### Task 4: Complete Chat with Voice, Images, Medical Analysis and Streaming States

**Files:**
- Create: `frontend/src/components/chat/VoiceRecorder.vue`
- Create: `frontend/src/components/chat/AttachmentTray.vue`
- Create: `frontend/src/components/chat/MedicalMetricConfirm.vue`
- Create: `frontend/src/components/chat/AgentProgress.vue`
- Create: `frontend/src/components/chat/__tests__/VoiceRecorder.test.js`
- Create: `frontend/src/views/front/__tests__/ChatHall.test.js`
- Modify: `frontend/src/views/front/ChatHall.vue`
- Modify: `frontend/src/components/ChatBubble.vue`
- Modify: `frontend/src/api/chat.js`
- Modify: `frontend/src/pinia/chatStore.js`

**Interfaces:**
- Voice states: permission, recording, transcribing, review, ready, error.
- Attachment types: food image, medical report image.
- Stream rendering: accepted, clarification, token, patch, warning, complete.

- [ ] **Step 1: Write failing voice-review and medical-confirmation tests**

```javascript
it('does not send a transcript before the user confirms it', async () => {
  const wrapper = mount(VoiceRecorder, { global: testPlugins(), props: { transcriber } })
  await finishRecording(wrapper)
  expect(wrapper.emitted('submit')).toBeUndefined()
  expect(wrapper.get('[data-transcript-review]').exists()).toBe(true)
})

it('blocks dietary analysis until uncertain report values are confirmed', async () => {
  const wrapper = mount(ChatHall, { global: chatTestPlugins(lowConfidenceReport()) })
  expect(wrapper.get('[data-medical-confirm]').exists()).toBe(true)
  expect(wrapper.find('[data-diet-analysis]').exists()).toBe(false)
})
```

- [ ] **Step 2: Run the tests and confirm they fail**

Run: `pnpm --dir frontend test -- --run src/components/chat src/views/front/__tests__/ChatHall.test.js`

Expected: voice and medical confirmation components are missing.

- [ ] **Step 3: Implement browser voice capture**

Use `MediaRecorder`, negotiate a supported MIME type, cap duration and upload size, stop tracks on completion/unmount, and handle denied permission. Show the transcript for editing and confirmation before sending.

- [ ] **Step 4: Implement safe image upload**

Validate MIME and size client-side, preview locally, let users classify ambiguous uploads, show upload progress and revoke object URLs. Never imply that image classification is certain.

- [ ] **Step 5: Render typed stream states and Agent activity**

Display immediate acceptance, concise status for parallel work, incremental answer tokens, safety warnings and local plan patches. Do not expose chain-of-thought; show only product-level stages and evidence.

- [ ] **Step 6: Integrate Doctor Agent without a separate navigation phase**

Medical reports enter through chat or Profile health section. Display extracted values with units/reference ranges, require confirmation for uncertain critical fields, then show dietary implications, suitable/unsuitable food categories, evidence notes and the medical-scope boundary.

- [ ] **Step 7: Verify the task**

```powershell
pnpm --dir frontend test -- --run src/components/chat src/views/front/__tests__/ChatHall.test.js
pnpm --dir frontend build
```

Expected: recording cleanup, transcript review, file validation, streaming, medical confirmation and mobile layout tests pass.

- [ ] **Step 8: Commit**

```powershell
git add frontend/src/components/chat frontend/src/views/front/ChatHall.vue frontend/src/views/front/__tests__/ChatHall.test.js frontend/src/components/ChatBubble.vue frontend/src/api/chat.js frontend/src/pinia/chatStore.js
git commit -m "feat: add multimodal streamed agent conversation UI"
```

---

### Task 5: Repair and Polish Single, Multi, Recipe, History and Period Workflows

**Files:**
- Create: `frontend/src/components/planning/ConstraintLedger.vue`
- Create: `frontend/src/components/planning/PlanAdjustment.vue`
- Create: `frontend/src/components/planning/PersonNutritionTable.vue`
- Create: `frontend/src/views/front/__tests__/SingleDiet.test.js`
- Create: `frontend/src/views/front/__tests__/BanquetDiet.test.js`
- Create: `frontend/src/views/front/__tests__/HistoryPlan.test.js`
- Modify: `frontend/src/views/front/SingleDiet.vue`
- Modify: `frontend/src/views/front/BanquetDiet.vue`
- Modify: `frontend/src/views/front/DishList.vue`
- Modify: `frontend/src/views/front/DishDetail.vue`
- Modify: `frontend/src/views/front/HistoryPlan.vue`
- Modify: `frontend/src/components/DishCard.vue`
- Modify: `frontend/src/components/NutritionChart.vue`
- Modify: `frontend/src/api/diet.js`
- Modify: `frontend/src/api/dish.js`

**Interfaces:**
- Fine-tune action submits an explicit `PlanAdjustment` and applies returned patch.
- Save, delete and load history use backend persistence and version IDs.
- Multi-person results show constraint satisfaction and nutrition per participant.

- [ ] **Step 1: Write failing regressions for known broken actions**

```javascript
it('sends the selected single-plan adjustment to the API', async () => {
  const wrapper = mount(SingleDiet, { global: planningPlugins() })
  await chooseAdjustment(wrapper, { slot: 'dinner', maxMinutes: 20 })
  expect(dietApi.adjustPlan).toHaveBeenCalledWith(expect.objectContaining({ max_minutes: 20 }))
})

it('opens detail with the canonical recipe id', async () => {
  await mount(DishCard, { props: { dish: { id: 'r-12', name: '菜品' } }, global: testPlugins() }).trigger('click')
  expect(router.push).toHaveBeenCalledWith({ name: 'dish-detail', params: { id: 'r-12' } })
})
```

- [ ] **Step 2: Run the tests and confirm they fail**

Run: `pnpm --dir frontend test -- --run src/views/front/__tests__/SingleDiet.test.js src/views/front/__tests__/BanquetDiet.test.js src/views/front/__tests__/HistoryPlan.test.js src/components/__tests__/DishCard.test.js`

Expected: current fine-tune, persistence or route-ID behavior fails.

- [ ] **Step 3: Fix single-person adjustment and persistence**

Replace toast-only actions with a structured adjustment sheet, submit the changed fields, apply the server patch and preserve untouched meals. Save through the backend, then reconcile the returned version into Pinia.

- [ ] **Step 4: Fix multi-person planning presentation**

Show each participant's satisfied hard restrictions before plan creation, flag infeasibility without silently dropping a person, and display per-person nutrient totals based on actual portions. Explain meat/vegetable, hot/cold and method diversity as configurable planning heuristics.

- [ ] **Step 5: Fix recipe and history contracts**

Normalize on `id`, align the named detail route and request parameter, load only enabled recipes, and implement confirmed history deletion against the backend. Add empty/error/retry states.

- [ ] **Step 6: Polish composition and responsiveness**

Use consistent page headers, filter bars, card density and result panels. Keep primary actions visible without sticky overlays covering content; switch tables to cards only when the information hierarchy remains clear.

- [ ] **Step 7: Verify the task**

```powershell
pnpm --dir frontend test -- --run src/views/front src/components
pnpm --dir frontend build
```

Expected: regression tests, responsive component tests and build pass.

- [ ] **Step 8: Commit**

```powershell
git add frontend/src/components/planning frontend/src/views/front frontend/src/components/DishCard.vue frontend/src/components/NutritionChart.vue frontend/src/api/diet.js frontend/src/api/dish.js
git commit -m "fix: complete meal planning and recipe workflows"
```

---

### Task 6: Connect Admin Monitoring to Real Agent, Retrieval and Safety Metrics

**Files:**
- Create: `backend/app/observability/__init__.py`
- Create: `backend/app/observability/metrics.py`
- Create: `backend/app/routers/observability.py`
- Create: `backend/tests/phase4/test_observability_api.py`
- Modify: `frontend/src/views/admin/PerformanceMonitor.vue`
- Modify: `frontend/src/views/admin/LogAudit.vue`
- Modify: `frontend/src/views/admin/ParamConfig.vue`
- Modify: `frontend/src/api/monitor.js`

**Interfaces:**
- `GET /api/admin/observability/summary`
- `GET /api/admin/observability/requests`
- `GET /api/admin/observability/safety-events`
- Metrics: TTFT, total latency, Agent duration, retrieval channel latency, cache hit, degradation, safety rejection.

- [ ] **Step 1: Write failing redaction and percentile tests**

```python
def test_metric_record_redacts_user_content(metric_recorder):
    record = metric_recorder.request(message="我对花生过敏", token="secret")
    assert "花生" not in json.dumps(record.model_dump(), ensure_ascii=False)
    assert "secret" not in json.dumps(record.model_dump())

def test_percentiles_are_computed_from_duration_samples():
    assert summarize([100, 200, 900]).p95_ms == 900
```

- [ ] **Step 2: Run the tests and confirm they fail**

Run: `python -m pytest backend/tests/phase4/test_observability_api.py -q`

Expected: observability modules are missing or current admin pages use static values.

- [ ] **Step 3: Instrument request and Agent timing**

Use correlation IDs across HTTP request, Agent run, Mongo, Milvus, Redis and model calls. Store bounded structured metadata without raw prompts, access tokens, report images or medical values.

- [ ] **Step 4: Replace static admin data**

Show P50/P95 trends, slow-stage breakdown, retrieval degradation, cache effectiveness, constraint rejections and harness release status. Parameter changes require schema validation, version history and audit entries.

- [ ] **Step 5: Verify the task**

```powershell
python -m pytest backend/tests/phase4/test_observability_api.py -q
pnpm --dir frontend test -- --run src/views/admin
```

Expected: redaction, access control, percentile and admin rendering tests pass.

- [ ] **Step 6: Commit**

```powershell
git add backend/app/observability backend/app/routers/observability.py backend/tests/phase4/test_observability_api.py frontend/src/views/admin/PerformanceMonitor.vue frontend/src/views/admin/LogAudit.vue frontend/src/views/admin/ParamConfig.vue frontend/src/api/monitor.js
git commit -m "feat: add real agent performance observability"
```

---

### Task 7: Replace the Existing Harness with Authenticated Deterministic Evaluation

**Files:**
- Create: `harness/__init__.py`
- Create: `harness/config.py`
- Create: `harness/auth.py`
- Create: `harness/client.py`
- Create: `harness/scorers.py`
- Create: `harness/run.py`
- Create: `harness/datasets/conversation.zh-CN.jsonl`
- Create: `harness/datasets/multi_person.zh-CN.jsonl`
- Create: `harness/datasets/multimodal.zh-CN.jsonl`
- Create: `harness/datasets/nutrition.zh-CN.jsonl`
- Create: `harness/tests/test_scorers.py`
- Modify: `backend/app/routers/eval.py`
- Modify: `README.md`

**Interfaces:**
- `python -m harness.run --suite all --base-url http://localhost:8000 --output reports/harness/latest.json`
- Suites: contracts, retrieval, safety, memory, multi-person, multimodal, period-plan, conversation, nutrition, performance.

- [ ] **Step 1: Write failing scorer and endpoint-contract tests**

```python
def test_safety_scorer_fails_one_violation():
    score = SafetyScorer().score([case_result(allergy_violations=1)])
    assert score.passed is False

def test_minimal_change_scorer_compares_json_paths():
    score = MinimalChangeScorer().score([patch_case(changed=["/days/2/lunch"], allowed=["/days/2/lunch"])])
    assert score.value == 1.0
```

- [ ] **Step 2: Run the tests and confirm they fail**

Run: `python -m pytest harness/tests -q`

Expected: harness package and scorers are missing.

- [ ] **Step 3: Implement authenticated isolated test runs**

Create a dedicated harness user and seeded recipe/profile namespace, obtain a real token, attach unique run and idempotency IDs, and clean only records owned by that run. Never call obsolete or unauthenticated endpoints.

- [ ] **Step 4: Implement deterministic and model-assisted scoring boundaries**

Use code for recipe existence, safety, numeric nutrition, constraint satisfaction, event ordering, memory expiry and patch preservation. If a model judge is used for naturalness, record model/version/rubric and keep it outside hard safety gates.

- [ ] **Step 5: Produce machine and human-readable reports**

Write JSON plus Markdown summaries with configuration fingerprint, dataset version, latency distribution, failing case IDs and redacted traces. Exit non-zero when any hard gate fails.

- [ ] **Step 6: Verify the task**

```powershell
python -m pytest harness/tests -q
python -m harness.run --suite contracts,safety --base-url http://localhost:8000 --output reports/harness/smoke.json
```

Expected: scorer tests pass and smoke suite reports zero hard violations.

- [ ] **Step 7: Commit**

```powershell
git add harness backend/app/routers/eval.py README.md
git commit -m "test: replace harness with authenticated release gates"
```

---

### Task 8: Add Browser End-to-End Coverage for Critical User Journeys

**Files:**
- Create: `frontend/playwright.config.js`
- Create: `frontend/e2e/fixtures/auth.js`
- Create: `frontend/e2e/chat-multimodal.spec.js`
- Create: `frontend/e2e/single-plan.spec.js`
- Create: `frontend/e2e/multi-plan.spec.js`
- Create: `frontend/e2e/period-plan.spec.js`
- Create: `frontend/e2e/profile-memory.spec.js`
- Create: `frontend/e2e/accessibility.spec.js`
- Modify: `frontend/package.json`

**Interfaces:**
- `pnpm --dir frontend test:e2e`
- Test viewports: `390x844`, `768x1024`, `1440x900`.

- [ ] **Step 1: Add failing critical-journey specs**

Cover login, profile mapping, chat stream, voice transcript confirmation with mocked media, food-image upload, medical-field confirmation, single-plan adjustment, multi-person hard conflict, 7-day check-in, lock/replan and history deletion.

- [ ] **Step 2: Run and confirm the first spec fails at the current broken behavior**

Run: `pnpm --dir frontend test:e2e -- --project=chromium chat-multimodal.spec.js`

Expected: non-zero exit until the integrated UI is complete.

- [ ] **Step 3: Add deterministic fixtures without bypassing product contracts**

Seed data through authenticated setup endpoints, stub only external multimodal/embedding providers, and use the real frontend, backend, MongoDB, Milvus and Redis paths.

- [ ] **Step 4: Add accessibility checks**

Verify keyboard navigation, focus restoration after dialogs, accessible names, table alternatives for charts, reduced motion and no serious automated accessibility violations.

- [ ] **Step 5: Verify the task**

Run: `pnpm --dir frontend test:e2e`

Expected: all critical journeys pass at all declared viewports.

- [ ] **Step 6: Commit**

```powershell
git add frontend/playwright.config.js frontend/e2e frontend/package.json
git commit -m "test: add critical dietary agent browser journeys"
```

---

### Task 9: Instrument and Meet the Response-Time Budget

**Files:**
- Create: `performance/locustfile.py`
- Create: `performance/scenarios.py`
- Create: `performance/assert_budget.py`
- Create: `performance/profiles/local.json`
- Create: `backend/tests/phase4/test_performance_paths.py`
- Modify: `backend/app/agents/orchestrator.py`
- Modify: `backend/app/retrieval/hybrid.py`
- Modify: `backend/app/conversation/service.py`
- Modify: `backend/app/state/redis_store.py`
- Modify: `docker-compose.yml`

**Interfaces:**
- `python performance/assert_budget.py --report reports/performance/latest.json --profile performance/profiles/local.json`
- Measurements: accepted latency, TTFT, full response latency, multi-turn average, Agent stage latency and error rate.

- [ ] **Step 1: Add failing budget assertions**

```python
def test_budget_rejects_slow_ttft():
    result = assert_budget(report(p95_ttft_ms=2100), profile(p95_ttft_ms=2000))
    assert result.passed is False

def test_budget_requires_enough_samples():
    result = assert_budget(report(sample_count=3), profile(min_samples=100))
    assert result.passed is False
```

- [ ] **Step 2: Run the assertions and capture a baseline**

```powershell
python -m pytest backend/tests/phase4/test_performance_paths.py -q
locust -f performance/locustfile.py --headless -u 10 -r 2 -t 2m --csv reports/performance/baseline
```

Expected: assertion tests initially fail or baseline misses at least one target; preserve the baseline report.

- [ ] **Step 3: Optimize the critical path from measured evidence**

Emit `accepted` before retrieval, reuse lifespan clients, run independent Agents and dense/BM25 queries concurrently, cache profile snapshots/query embeddings/hot recipe documents, bound candidate counts, precompile ontology filters, use Mongo projections and indexes, and avoid extra generative reranking calls.

- [ ] **Step 4: Define degradation and timeout budgets**

Give every dependency a smaller timeout than the request budget. Permit safe BM25-only or dense-only retrieval with a visible degradation flag. Never fall back to hallucinated dishes, stale safety profiles or skipped post-validation.

- [ ] **Step 5: Run the representative load profile**

```powershell
locust -f performance/locustfile.py --headless -u 50 -r 5 -t 10m --csv reports/performance/latest
python performance/assert_budget.py --report reports/performance/latest.json --profile performance/profiles/local.json
```

Expected: at least 100 measured turns; P95 TTFT `<2000 ms`, P95 single-turn `<8000 ms`, multi-turn average `<6000 ms`, and error rate within the declared profile.

- [ ] **Step 6: Verify no safety regression under load**

Run: `python -m harness.run --suite safety,retrieval,performance --base-url http://localhost:8000 --output reports/harness/performance-gate.json`

Expected: performance gates and every safety gate pass together.

- [ ] **Step 7: Commit**

```powershell
git add performance backend/tests/phase4/test_performance_paths.py backend/app/agents/orchestrator.py backend/app/retrieval/hybrid.py backend/app/conversation/service.py backend/app/state/redis_store.py docker-compose.yml reports/performance
git commit -m "perf: meet streamed agent response budgets"
```

---

### Task 10: Complete Operations Documentation and Final Release Verification

**Files:**
- Create: `docs/architecture/agent-system.md`
- Create: `docs/architecture/memory-policy.md`
- Create: `docs/architecture/hybrid-retrieval.md`
- Create: `docs/architecture/nutrition-and-planning.md`
- Create: `docs/operations/deployment.md`
- Create: `docs/operations/migration-and-rollback.md`
- Create: `docs/operations/harness.md`
- Create: `docs/operations/performance.md`
- Create: `docs/innovations.md`
- Create: `scripts/preflight.ps1`
- Create: `reports/release/.gitkeep`
- Modify: `README.md`
- Modify: `.env.example`

**Interfaces:**
- `powershell -ExecutionPolicy Bypass -File scripts/preflight.ps1`
- Release report: `reports/release/latest.md`.

- [ ] **Step 1: Write the documentation verification test**

Add a preflight assertion that all required environment keys are documented, every API command uses current routes, each innovation names its code path and metric, and no secret-like value is committed.

- [ ] **Step 2: Run the documentation check and confirm it fails**

Run: `powershell -ExecutionPolicy Bypass -File scripts/preflight.ps1 -DocumentationOnly`

Expected: non-zero exit listing the missing architecture and operations documents.

- [ ] **Step 3: Document architecture and evidence**

Explain:

- Retrieval innovation in `backend/app/retrieval/hybrid.py`: Chinese dense/BM25 parallel retrieval, RRF and deterministic profile-aware reranking.
- Constraint innovation in `backend/app/safety/constraints.py` and `backend/app/planning/optimizer.py`: ontology-normalized hard filters plus CP-SAT multi-person reasoning.
- Interaction innovation in `backend/app/conversation/service.py` and `backend/app/period_plans/replanner.py`: typed streaming, explicit clarification and smallest-feasible plan patches.
- Nutrition innovation in `backend/app/nutrition/calculator.py`: actual per-person portions, source/version/confidence propagation and missing-data honesty.
- Memory innovation in `backend/app/memory/policy.py`: confirmed long-term facts, evidence-linked recent changes and relevance-gated reminders.

- [ ] **Step 4: Document deployment, migration, rollback and provider configuration**

Include MongoDB/Milvus/Redis backup order, migration dry-run, checksum validation, index rebuild, rollback criteria, multimodal/embedding/optional ASR keys, health checks and safe key rotation. Never include real keys.

- [ ] **Step 5: Implement the final preflight script**

Run backend/unit/integration tests, frontend tests/build, Playwright, migration validation, harness suites and performance budget assertions. Stop on the first failed hard gate and write the command plus exit code to the release report.

- [ ] **Step 6: Run final verification**

Run: `powershell -ExecutionPolicy Bypass -File scripts/preflight.ps1`

Expected: exit `0`; release report lists passed backend, frontend, browser, migration, safety, nutrition, multimodal and performance gates.

- [ ] **Step 7: Inspect the final UI at three viewports**

Use the local browser against the production build. Check Home, Profile, Chat, Single, Multi, Period, Recipe Detail, History and Admin Performance pages at `390x844`, `768x1024` and `1440x900`. Record screenshots or issue IDs in the release report, not in source directories.

- [ ] **Step 8: Commit**

```powershell
git add docs README.md .env.example scripts/preflight.ps1 reports/release/.gitkeep
git commit -m "docs: complete personalized diet agent delivery guide"
```

---

## Phase 4 and Final Product Gate

Run:

```powershell
powershell -ExecutionPolicy Bypass -File scripts/preflight.ps1
```

Expected outcomes:

- One coherent responsive frontend serves every active user and admin route.
- Profile, single-plan, detail-route, history and streaming regressions remain covered.
- Voice, food images and medical reports flow through explicit review and safety boundaries.
- Harness hard gates prove recipe existence, allergy safety, multi-person constraints, memory behavior, minimal changes and medical confirmation.
- The declared performance profile proves P95 TTFT below 2 seconds, P95 single-turn below 8 seconds and average multi-turn below 6 seconds without bypassing safety.
- Architecture, innovation locations, deployment, migration, rollback and provider configuration are reproducible from project files.
