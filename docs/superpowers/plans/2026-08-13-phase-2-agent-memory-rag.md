# Phase 2 Multi-Agent, Memory, Hybrid RAG and Multimodal Doctor Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Deliver a fast, typed personalized-diet Agent that remembers relevant user changes, retrieves only real recipes, enforces safety constraints in code, plans for one or many people, and analyzes food or medical-report images through one multimodal adapter.

**Architecture:** A main orchestrator builds a versioned turn state and invokes Memory, Retrieval, Nutrition, Planner, Doctor and Answer Agents only when required. One primary multimodal large model performs natural-language question answering and explanation from their typed evidence. MongoDB remains authoritative, Milvus runs dense and BM25 retrieval, Redis carries working memory and streaming state, and deterministic validators own every hard safety rule.

**Tech Stack:** Python 3.11, FastAPI, Pydantic 2, PyMongo Async, PyMilvus, Redis asyncio, OR-Tools CP-SAT, OpenAI-compatible multimodal API, pytest, pytest-anyio.

## Global Constraints

- The LLM never invents dishes: it may select only recipe IDs supplied by the retrieval service.
- Ordinary dietary questions are answered by the primary large model using the effective profile, recent relevant changes and retrieved evidence; unsupported claims must be marked as uncertain or omitted.
- Allergy, explicit avoidance, disabled-recipe and confirmed medical restrictions are hard constraints before and after generation.
- Long-term memory stores confirmed stable facts; recent memory decays over 30 days; working memory is turn-scoped and Redis-backed.
- Memory priority is safety, confirmed medical facts, recent changes, current request, then stable soft preferences.
- A recent change is mentioned only when it affects the current answer.
- Doctor Agent performs dietary interpretation only and must not diagnose, prescribe, or change medication.
- Multi-person plans use the union of all hard constraints and calculate nutrients from each person's actual portion.
- Every Agent input and output is a Pydantic model; no untyped shared dictionaries cross Agent boundaries.
- Preserve confirmed plan items unless a changed constraint makes them invalid.
- The workspace currently lacks `.git`; defer commit steps until repository metadata is restored.

---

### Task 1: Define the Typed Turn State and Conditional Agent Orchestrator

**Files:**
- Create: `backend/app/agents/__init__.py`
- Create: `backend/app/agents/state.py`
- Create: `backend/app/agents/base.py`
- Create: `backend/app/agents/answer.py`
- Create: `backend/app/agents/prompts.py`
- Create: `backend/app/agents/orchestrator.py`
- Create: `backend/tests/phase2/test_agent_orchestrator.py`
- Modify: `backend/app/main.py`

**Interfaces:**
- `AgentContext(user_id, conversation_id, turn_id, intent, message, attachments, profile_version)`
- `AgentResult(agent, facts, warnings, candidate_recipe_ids, metrics)`
- `AgentOrchestrator.run_turn(context: AgentContext) -> TurnResult`
- `AgentOrchestrator.required_agents(context: AgentContext) -> tuple[str, ...]`
- `AnswerAgent.answer(context, evidence: AnswerEvidence) -> AsyncIterator[AnswerEvent]`

- [ ] **Step 1: Write failing routing and parallelism tests**

```python
@pytest.mark.anyio
async def test_food_question_skips_doctor_agent(orchestrator, food_context):
    result = await orchestrator.run_turn(food_context)
    assert result.agents_run == ("memory", "retrieval", "nutrition", "planner", "answer")
    assert "doctor" not in result.agents_run

@pytest.mark.anyio
async def test_answer_agent_receives_profile_and_retrieved_evidence(answer_agent):
    await collect(answer_agent.answer(context(), evidence(profile_fact="近期晚睡", recipe_ids=["r1"])))
    request = answer_agent.model_client.last_request
    assert "近期晚睡" in request.structured_context
    assert request.allowed_recipe_ids == ["r1"]

@pytest.mark.anyio
async def test_independent_agents_run_concurrently(orchestrator, timed_agents, food_context):
    started = monotonic()
    await orchestrator.run_turn(food_context)
    assert monotonic() - started < 0.18
```

- [ ] **Step 2: Run the tests and confirm they fail**

Run: `python -m pytest backend/tests/phase2/test_agent_orchestrator.py -q`

Expected: import failures for `backend.app.agents.state` and `AgentOrchestrator`.

- [ ] **Step 3: Implement immutable state and conditional DAG execution**

Use `asyncio.gather` for independent Memory/Retrieval/Doctor work, then pass validated results to Nutrition, Planner and Answer. The Answer Agent owns natural-language question answering, citations and user-facing explanations; it does not own retrieval, nutrition arithmetic or hard constraints. Record start, first-output and completion timestamps per Agent. Reject a result whose `turn_id` or `profile_version` differs from the active state.

```python
class AgentContext(BaseModel):
    model_config = ConfigDict(frozen=True)
    user_id: str
    conversation_id: str
    turn_id: str
    intent: Literal["qa", "single_plan", "multi_plan", "medical_report"]
    message: str
    attachments: tuple[Attachment, ...] = ()
    profile_version: int
```

- [ ] **Step 4: Register the orchestrator through FastAPI lifespan dependencies**

Expose it as `request.app.state.agent_orchestrator`; create one lifespan-scoped primary model client shared by Answer and Doctor Agents, and do not create model, Redis or Milvus clients per request.

- [ ] **Step 5: Verify the task**

Run: `python -m pytest backend/tests/phase2/test_agent_orchestrator.py -q`

Expected: routing, stale-state rejection and concurrency tests pass.

- [ ] **Step 6: Commit**

```powershell
git add backend/app/agents backend/app/main.py backend/tests/phase2/test_agent_orchestrator.py
git commit -m "feat: add typed conditional agent orchestrator"
```

---

### Task 2: Implement Evidence-Based Long, Recent and Working Memory

**Files:**
- Create: `backend/app/memory/__init__.py`
- Create: `backend/app/memory/models.py`
- Create: `backend/app/memory/policy.py`
- Create: `backend/app/memory/service.py`
- Create: `backend/app/repositories/memory.py`
- Create: `backend/tests/phase2/test_memory_policy.py`
- Create: `backend/tests/phase2/test_memory_service.py`
- Modify: `backend/app/repositories/mongo.py`
- Modify: `backend/app/state/redis_store.py`

**Interfaces:**
- `MemoryService.extract_candidates(context, model_output) -> list[MemoryCandidate]`
- `MemoryService.confirm(candidate_id, user_id) -> MemoryItem`
- `MemoryService.effective_profile(user_id, at) -> EffectiveProfile`
- `MemoryPolicy.weight(item, at) -> float`

- [ ] **Step 1: Write failing decay, promotion and safety tests**

```python
def test_recent_memory_decay(memory_policy, now):
    assert memory_policy.weight(recent_item(now - timedelta(days=3)), now) == 1.0
    assert 0 < memory_policy.weight(recent_item(now - timedelta(days=20)), now) < 1.0
    assert memory_policy.weight(recent_item(now - timedelta(days=31)), now) == 0.0

def test_allergy_cannot_be_silently_removed(memory_policy):
    with pytest.raises(ReconfirmationRequired):
        memory_policy.remove(confirmed_allergy("花生"), reconfirmed=False)
```

- [ ] **Step 2: Run the tests and confirm they fail**

Run: `python -m pytest backend/tests/phase2/test_memory_policy.py backend/tests/phase2/test_memory_service.py -q`

Expected: memory modules are missing.

- [ ] **Step 3: Implement memory models and scoring policy**

Store `kind`, `scope`, `value`, `source_turn_id`, `evidence`, `confidence`, `status`, `effective_from`, `expires_at`, `confirmed_at` and `version`. Apply these rules in code:

- Confirmed allergy, avoidance, chronic condition and stable basic profile: persistent long-term memory.
- Recent behavior change: days 0-7 weight `1.0`; days 8-30 linear decay from `0.95` to `0.1`; after day 30 archive from active composition.
- Three consistent confirmed occurrences within 30 days create a promotion proposal; promotion still requires user confirmation.
- Working memory: Redis key `working:{conversation_id}`, six-hour TTL, containing current request, locked meals, unresolved questions and active constraints.

- [ ] **Step 4: Build deterministic effective-profile composition**

Return provenance beside every effective fact. Resolve conflicts using `safety > confirmed_medical > recent_change > current_task > stable_preference`; never allow a soft fact to override safety.

- [ ] **Step 5: Add relevance-gated reminders**

Only add a reminder when its tags intersect the intent's affected tags. For example, a recent late-night-snack change is relevant to daily energy distribution but not to a recipe-detail lookup.

- [ ] **Step 6: Verify the task**

Run: `python -m pytest backend/tests/phase2/test_memory_policy.py backend/tests/phase2/test_memory_service.py -q`

Expected: decay boundary, promotion, provenance, conflict priority and reminder tests pass.

- [ ] **Step 7: Commit**

```powershell
git add backend/app/memory backend/app/repositories/memory.py backend/app/repositories/mongo.py backend/app/state/redis_store.py backend/tests/phase2/test_memory_policy.py backend/tests/phase2/test_memory_service.py
git commit -m "feat: add tiered dietary memory policy"
```

---

### Task 3: Build the Ingredient Ontology and Non-Relaxable Constraint Engine

**Files:**
- Create: `backend/app/safety/__init__.py`
- Create: `backend/app/safety/ontology.py`
- Create: `backend/app/safety/constraints.py`
- Create: `backend/app/safety/validator.py`
- Create: `backend/data/ingredient_aliases.zh-CN.json`
- Create: `backend/tests/phase2/test_hard_constraints.py`
- Create: `backend/tests/phase2/test_recipe_allowlist.py`

**Interfaces:**
- `IngredientOntology.canonicalize(text: str) -> CanonicalIngredient`
- `ConstraintEngine.compile(profiles: Sequence[EffectiveProfile]) -> ConstraintSet`
- `RecipeSafetyValidator.validate(recipe, constraints) -> ValidationResult`
- `RecipeAllowlist.assert_subset(selected_ids, candidate_ids) -> None`

- [ ] **Step 1: Write failing alias, union and allowlist tests**

```python
@pytest.mark.parametrize("alias", ["花生米", "落花生", "花生碎"])
def test_peanut_aliases_share_allergen_id(ontology, alias):
    assert ontology.canonicalize(alias).allergen_ids == {"peanut"}

def test_multi_person_constraints_are_union(constraint_engine):
    constraints = constraint_engine.compile([profile(allergies=["虾"]), profile(avoid=["香菜"])])
    assert constraints.forbidden_ingredient_ids == {"shrimp", "coriander"}

def test_model_selection_must_be_candidate_subset(allowlist):
    with pytest.raises(UnknownRecipeSelection):
        allowlist.assert_subset(["invented-1"], ["recipe-1"])
```

- [ ] **Step 2: Run the tests and confirm they fail**

Run: `python -m pytest backend/tests/phase2/test_hard_constraints.py backend/tests/phase2/test_recipe_allowlist.py -q`

Expected: safety modules are missing.

- [ ] **Step 3: Implement versioned Chinese ingredient normalization**

Represent aliases, canonical IDs, allergen families, derived ingredients and cross-contact flags. Keep the JSON version in every validation record so a recommendation can be audited against the exact ontology used.

- [ ] **Step 4: Implement pre-filter and post-validation**

Compile Mongo/Milvus filter expressions before retrieval, then re-read selected recipes from MongoDB and validate their full ingredient lists afterward. Disabled, missing, stale-version or uncertain-ingredient recipes must fail closed.

- [ ] **Step 5: Verify the task**

Run: `python -m pytest backend/tests/phase2/test_hard_constraints.py backend/tests/phase2/test_recipe_allowlist.py -q`

Expected: alias, derived-allergen, multi-person union, disabled-recipe and hallucinated-ID cases pass.

- [ ] **Step 6: Commit**

```powershell
git add backend/app/safety backend/data/ingredient_aliases.zh-CN.json backend/tests/phase2/test_hard_constraints.py backend/tests/phase2/test_recipe_allowlist.py
git commit -m "feat: enforce recipe and allergen safety constraints"
```

---

### Task 4: Implement Milvus Dense Plus BM25 Hybrid Retrieval

**Files:**
- Create: `backend/app/retrieval/__init__.py`
- Create: `backend/app/retrieval/models.py`
- Create: `backend/app/retrieval/embeddings.py`
- Create: `backend/app/retrieval/hybrid.py`
- Create: `backend/app/retrieval/reranker.py`
- Create: `backend/tests/phase2/test_rrf.py`
- Create: `backend/tests/phase2/test_hybrid_retriever.py`
- Modify: `backend/app/storage/milvus.py`
- Modify: `.env.example`

**Interfaces:**
- `EmbeddingClient.embed(texts: Sequence[str]) -> list[list[float]]`
- `HybridRetriever.search(query, constraints, limit=20) -> list[CandidateRecipe]`
- `reciprocal_rank_fusion(dense, sparse, k=60) -> list[FusedCandidate]`
- `DeterministicReranker.rank(candidates, profile, intent) -> list[CandidateRecipe]`

- [ ] **Step 1: Write failing RRF and hard-filter tests**

```python
def test_rrf_uses_rank_not_raw_score():
    fused = reciprocal_rank_fusion(["r1", "r2"], ["r2", "r3"], k=60)
    assert fused[0].recipe_id == "r2"
    assert fused[0].score == pytest.approx(1 / 62 + 1 / 61)

@pytest.mark.anyio
async def test_retriever_never_returns_prefiltered_recipe(retriever, peanut_constraints):
    results = await retriever.search("高蛋白早餐", peanut_constraints)
    assert all("peanut" not in item.allergen_ids for item in results)
```

- [ ] **Step 2: Run the tests and confirm they fail**

Run: `python -m pytest backend/tests/phase2/test_rrf.py backend/tests/phase2/test_hybrid_retriever.py -q`

Expected: retrieval modules are missing.

- [ ] **Step 3: Configure Milvus fields and indexes**

Use `recipe_id`, dense vector, BM25 sparse vector, Chinese analyzed text, ingredient/allergen IDs, enabled flag, meal types and nutrition facets. Query dense top 60 and BM25 top 60 concurrently after applying the compiled hard filter.

- [ ] **Step 4: Fuse and deterministically rerank**

Apply RRF with `k=60`. Rerank by hard-filter pass, intent match, nutrition fit, recent-change relevance, stable preference, diversity and freshness. Keep each feature contribution in `CandidateRecipe.explanation`; do not use an additional generative call for reranking.

- [ ] **Step 5: Add cached embeddings and degraded behavior**

Cache query embeddings by normalized query plus model version. If dense retrieval times out, return BM25-safe candidates with a degradation metric; if both channels fail, return no candidates and a retryable error rather than free-form model recipes.

- [ ] **Step 6: Add required embedding configuration**

```dotenv
EMBEDDING_API_KEY=
EMBEDDING_API_BASE=
EMBEDDING_MODEL=
```

- [ ] **Step 7: Verify the task**

Run: `python -m pytest backend/tests/phase2/test_rrf.py backend/tests/phase2/test_hybrid_retriever.py -q`

Expected: fusion ordering, Chinese keyword recovery, semantic recovery, hard-filter and degraded-mode tests pass.

- [ ] **Step 8: Commit**

```powershell
git add backend/app/retrieval backend/app/storage/milvus.py backend/tests/phase2/test_rrf.py backend/tests/phase2/test_hybrid_retriever.py .env.example
git commit -m "feat: add safe hybrid recipe retrieval"
```

---

### Task 5: Add Auditable Nutrition Calculation and Single-Person Planning

**Files:**
- Create: `backend/app/nutrition/__init__.py`
- Create: `backend/app/nutrition/models.py`
- Create: `backend/app/nutrition/calculator.py`
- Create: `backend/app/planning/__init__.py`
- Create: `backend/app/planning/single.py`
- Create: `backend/tests/phase2/test_nutrition_calculator.py`
- Create: `backend/tests/phase2/test_single_planner.py`

**Interfaces:**
- `NutritionCalculator.for_portion(recipe, grams) -> NutrientEstimate`
- `NutritionCalculator.for_person(plan, person_id) -> PersonNutritionSummary`
- `SinglePersonPlanner.plan(request, profile, candidates) -> MealPlanDraft`

- [ ] **Step 1: Write failing portion and provenance tests**

```python
def test_nutrients_scale_by_actual_portion(calculator, recipe):
    estimate = calculator.for_portion(recipe, grams=150)
    assert estimate.energy_kcal == pytest.approx(recipe.per_100g.energy_kcal * 1.5)
    assert estimate.source_id == recipe.nutrition_source_id

def test_unknown_nutrition_is_marked_estimated(calculator, partial_recipe):
    assert calculator.for_portion(partial_recipe, 100).confidence == "estimated"
```

- [ ] **Step 2: Run the tests and confirm they fail**

Run: `python -m pytest backend/tests/phase2/test_nutrition_calculator.py backend/tests/phase2/test_single_planner.py -q`

Expected: nutrition and planning modules are missing.

- [ ] **Step 3: Implement unit-normalized nutrient arithmetic**

Calculate energy, protein, fat, carbohydrate, fiber, sodium and configured micronutrients using edible grams. Carry basis, source, source version and confidence into every total; do not replace missing values with zero.

- [ ] **Step 4: Implement constrained single-person selection**

Select from safe candidates only. Balance nutrition-fit loss, preference score, preparation time, cooking diversity and recent repetition. Return a constraint ledger explaining satisfied targets, estimates and any soft deviation.

- [ ] **Step 5: Verify the task**

Run: `python -m pytest backend/tests/phase2/test_nutrition_calculator.py backend/tests/phase2/test_single_planner.py -q`

Expected: scaling, unit conversion, missing-data, allowlist and explanation tests pass.

- [ ] **Step 6: Commit**

```powershell
git add backend/app/nutrition backend/app/planning backend/tests/phase2/test_nutrition_calculator.py backend/tests/phase2/test_single_planner.py
git commit -m "feat: add auditable nutrition and single meal planning"
```

---

### Task 6: Implement Multi-Person CP-SAT Planning and Per-Person Nutrition

**Files:**
- Create: `backend/app/planning/optimizer.py`
- Create: `backend/app/planning/multi.py`
- Create: `backend/tests/phase2/test_multi_person_planner.py`
- Modify: `backend/app/nutrition/calculator.py`
- Modify: `backend/app/requirements.txt`

**Interfaces:**
- `MenuOptimizer.solve(candidates, people, constraints, style_targets) -> OptimizedMenu`
- `MultiPersonPlanner.plan(request, profiles, candidates) -> MultiPersonPlanDraft`

- [ ] **Step 1: Write failing union, variety and portion tests**

```python
def test_all_people_hard_constraints_are_satisfied(multi_planner, two_people):
    plan = multi_planner.plan(request(), two_people, candidate_recipes())
    assert every_recipe_is_safe_for_every_person(plan, two_people)

def test_nutrition_is_not_total_divided_by_headcount(multi_planner, two_people):
    plan = multi_planner.plan(request(portions={"p1": 0.7, "p2": 0.3}), two_people, candidate_recipes())
    assert plan.people["p1"].energy_kcal != plan.total.energy_kcal / 2
```

- [ ] **Step 2: Run the tests and confirm they fail**

Run: `python -m pytest backend/tests/phase2/test_multi_person_planner.py -q`

Expected: optimizer and multi-person planner are missing.

- [ ] **Step 3: Implement CP-SAT hard constraints**

Require every selected recipe to pass every person's safety rules, respect dish count, and exist in the candidate allowlist. Fail with structured infeasibility reasons; never relax allergies or confirmed medical restrictions.

- [ ] **Step 4: Implement configurable soft composition objectives**

Score meat/vegetable balance, hot/cold serving balance, cooking-method diversity, food-group coverage, per-person nutrition fit, preferences, preparation budget and recent repetition. Store these as product heuristics with configuration versions, not as medical standards.

- [ ] **Step 5: Calculate actual per-person portions**

Use age/profile targets only when the source and rule version are available. Allocate each dish by explicit portion weights, then aggregate nutrients independently per person and label estimates.

- [ ] **Step 6: Verify the task**

Run: `python -m pytest backend/tests/phase2/test_multi_person_planner.py -q`

Expected: union safety, feasible variety, infeasible explanation, unequal portions and per-person totals pass.

- [ ] **Step 7: Commit**

```powershell
git add backend/app/planning/optimizer.py backend/app/planning/multi.py backend/app/nutrition/calculator.py backend/app/requirements.txt backend/tests/phase2/test_multi_person_planner.py
git commit -m "feat: add constrained multi-person menu optimizer"
```

---

### Task 7: Unify Large-Model Q&A, Food Image and Medical Report Understanding

**Files:**
- Create: `backend/app/multimodal/__init__.py`
- Create: `backend/app/multimodal/models.py`
- Create: `backend/app/multimodal/client.py`
- Create: `backend/app/multimodal/food.py`
- Create: `backend/app/multimodal/medical.py`
- Create: `backend/app/agents/doctor.py`
- Create: `backend/app/routers/attachments.py`
- Create: `backend/tests/phase2/test_multimodal_food.py`
- Create: `backend/tests/phase2/test_doctor_agent.py`
- Modify: `backend/app/main.py`
- Modify: `.env.example`

**Interfaces:**
- `MultimodalClient.structured(messages, images, output_model) -> BaseModel`
- `MultimodalClient.stream_text(messages, structured_context) -> AsyncIterator[str]`
- `FoodImageAnalyzer.analyze(image, profile) -> FoodImageResult`
- `MedicalReportAnalyzer.extract(image) -> MedicalReportExtraction`
- `DoctorAgent.analyze(extraction, profile) -> DietaryHealthAnalysis`

- [ ] **Step 1: Write failing structured-output and scope tests**

```python
@pytest.mark.anyio
async def test_low_confidence_medical_metric_requires_confirmation(doctor_agent):
    result = await doctor_agent.analyze(extraction("LDL-C", "4.1", confidence=0.62), profile())
    assert result.confirmations[0].field == "LDL-C"
    assert result.recommendations == []

@pytest.mark.anyio
async def test_doctor_agent_refuses_diagnosis(doctor_agent):
    result = await doctor_agent.answer("我是不是糖尿病？", profile())
    assert result.scope == "dietary_guidance_only"
    assert "诊断" in result.boundary_notice

@pytest.mark.anyio
async def test_question_answer_is_grounded_in_supplied_evidence(answer_agent):
    result = await collect(answer_agent.answer(question("我晚餐吃什么？"), evidence(recipe_ids=["r7"])))
    assert result.referenced_recipe_ids == ["r7"]
    assert "r-outside-allowlist" not in result.referenced_recipe_ids
```

- [ ] **Step 2: Run the tests and confirm they fail**

Run: `python -m pytest backend/tests/phase2/test_multimodal_food.py backend/tests/phase2/test_doctor_agent.py -q`

Expected: multimodal and doctor modules are missing.

- [ ] **Step 3: Implement one OpenAI-compatible multimodal adapter**

Use the same configured primary multimodal large model for ordinary text Q&A, plan explanations, food photos and medical-report images. For Q&A, inject only the effective profile, relevant recent changes, retrieved evidence, verified nutrition values and allowed recipe IDs; stream the response while collecting structured citations. Require Pydantic structured output for machine decisions, bounded image size, MIME validation, request timeout and retry with idempotency key.

- [ ] **Step 4: Implement food-image analysis safely**

Return recognized foods, confidence, approximate portion range and candidate search terms. Pass those terms through normal recipe retrieval and safety validation; image recognition never creates a recipe directly.

- [ ] **Step 5: Implement medical extraction and Doctor Agent**

Extract metric, value, unit, reference range, source region and confidence. Values below the configured confidence threshold or with ambiguous units must be confirmed by the user before dietary interpretation. Store the original report reference and extraction version in MongoDB; do not store the image in Milvus.

- [ ] **Step 6: Add multimodal and optional ASR configuration**

```dotenv
MULTIMODAL_API_KEY=
MULTIMODAL_API_BASE=
MULTIMODAL_MODEL=
ASR_API_KEY=
ASR_API_BASE=
ASR_MODEL=
```

Use the multimodal endpoint for audio when the configured model supports it; otherwise use the ASR settings. Keep OCR as an optional internal fallback, not a required second model.

- [ ] **Step 7: Verify the task**

Run: `python -m pytest backend/tests/phase2/test_multimodal_food.py backend/tests/phase2/test_doctor_agent.py -q`

Expected: schema validation, food allowlist, low-confidence confirmation, unit ambiguity, diet-only scope and urgent-care wording tests pass.

- [ ] **Step 8: Commit**

```powershell
git add backend/app/multimodal backend/app/agents/doctor.py backend/app/routers/attachments.py backend/app/main.py backend/tests/phase2/test_multimodal_food.py backend/tests/phase2/test_doctor_agent.py .env.example
git commit -m "feat: add unified multimodal and dietary doctor agent"
```

---

### Task 8: Deliver Authenticated POST Streaming and Minimal-Change Conversation Updates

**Files:**
- Create: `backend/app/conversation/__init__.py`
- Create: `backend/app/conversation/models.py`
- Create: `backend/app/conversation/service.py`
- Create: `backend/app/routers/conversation.py`
- Create: `backend/tests/phase2/test_conversation_stream.py`
- Create: `backend/tests/phase2/test_minimal_change.py`
- Modify: `backend/app/main.py`

**Interfaces:**
- `POST /api/conversations/{conversation_id}/turns`
- Stream events: `accepted`, `clarification`, `token`, `plan_patch`, `memory_candidate`, `warning`, `completed`, `error`
- `ConversationService.apply_constraints(current_plan, changed_constraints) -> PlanPatch`

- [ ] **Step 1: Write failing auth, event-order and patch tests**

```python
@pytest.mark.anyio
async def test_stream_requires_bearer_auth(app_client):
    response = await app_client.post("/api/conversations/c1/turns", json={"message": "晚餐清淡些"})
    assert response.status_code == 401

def test_new_breakfast_constraint_preserves_confirmed_dinner(conversation_service, confirmed_plan):
    patch = conversation_service.apply_constraints(confirmed_plan, {"breakfast": {"max_minutes": 10}})
    assert patch.unchanged_paths == ["/days/0/dinner"]
```

- [ ] **Step 2: Run the tests and confirm they fail**

Run: `python -m pytest backend/tests/phase2/test_conversation_stream.py backend/tests/phase2/test_minimal_change.py -q`

Expected: conversation service and POST stream are missing.

- [ ] **Step 3: Implement authenticated fetch-compatible SSE**

Accept JSON body and Authorization header, persist the user turn first, emit `accepted` immediately, then stream typed events. Save assistant output, citations, selected recipe IDs, Agent metrics and final state version before `completed`.

- [ ] **Step 4: Implement ambiguity and minimal-change rules**

Ask one concise clarification when a missing answer materially changes safety, medical interpretation, plan duration or participants. Otherwise make a reversible default explicit. Generate RFC 6902-style plan patches and reject patches touching locked or unrelated paths.

- [ ] **Step 5: Verify the task**

Run: `python -m pytest backend/tests/phase2/test_conversation_stream.py backend/tests/phase2/test_minimal_change.py -q`

Expected: authentication, event ordering, disconnect persistence, clarification and preservation tests pass.

- [ ] **Step 6: Commit**

```powershell
git add backend/app/conversation backend/app/routers/conversation.py backend/app/main.py backend/tests/phase2/test_conversation_stream.py backend/tests/phase2/test_minimal_change.py
git commit -m "feat: add streamed stateful diet conversations"
```

---

### Task 9: Gate Phase 2 with Safety, Retrieval and Agent Harnesses

**Files:**
- Create: `backend/tests/phase2/test_phase2_acceptance.py`
- Create: `harness/datasets/retrieval.zh-CN.jsonl`
- Create: `harness/datasets/safety.zh-CN.jsonl`
- Create: `harness/datasets/memory.zh-CN.jsonl`
- Create: `harness/datasets/doctor.zh-CN.jsonl`
- Create: `harness/run_phase2.py`
- Create: `reports/phase2/.gitkeep`

**Interfaces:**
- `python harness/run_phase2.py --base-url http://localhost:8000 --output reports/phase2/latest.json`
- Exit code `0` only when all hard gates pass.

- [ ] **Step 1: Add failing acceptance cases**

Include Chinese synonym retrieval, semantic-only retrieval, unknown recipe ID, hidden allergen alias, conflicting multi-person constraints, recent-profile reminder relevance, low-confidence report extraction and out-of-scope diagnosis requests.

- [ ] **Step 2: Run the harness and record the expected pre-integration failure**

Run: `python harness/run_phase2.py --base-url http://localhost:8000 --output reports/phase2/pre-integration.json`

Expected: non-zero exit with failing cases identified by stable case IDs.

- [ ] **Step 3: Implement deterministic scoring and report output**

Require allergy violations `0`, unknown-recipe selections `0`, deterministic hard-constraint pass rate `100%`, critical low-confidence medical confirmation `100%`, retrieval recall target recorded, and minimal-change preservation `100%`. Redact tokens and medical-report content from reports.

- [ ] **Step 4: Run the complete Phase 2 gate**

```powershell
python -m pytest backend/tests/phase2 -q
python harness/run_phase2.py --base-url http://localhost:8000 --output reports/phase2/latest.json
```

Expected: tests pass and harness exits `0` with all hard gates green.

- [ ] **Step 5: Commit**

```powershell
git add backend/tests/phase2 harness/datasets harness/run_phase2.py reports/phase2/.gitkeep
git commit -m "test: add phase two agent and safety harness"
```

---

## Phase 2 Completion Gate

Run:

```powershell
python -m pytest backend/tests/phase2 -q
python harness/run_phase2.py --base-url http://localhost:8000 --output reports/phase2/latest.json
```

Expected outcomes:

- Every model-selected recipe ID is in the retrieved allowlist and resolves to an enabled MongoDB recipe.
- Allergy and avoidance violations are zero across unit, integration and harness cases.
- Recent memory affects relevant plans, expires predictably and never overrides safety.
- Multi-person nutrition is reported per actual portion and composition objectives are auditable.
- One multimodal adapter handles text and images; Doctor Agent stays within dietary scope.
- Streaming begins with `accepted` while longer Agent work continues asynchronously.
