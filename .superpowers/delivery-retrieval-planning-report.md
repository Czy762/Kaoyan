# Retrieval, Nutrition, and Planning Delivery Report

## Delivered files

### Hybrid retrieval

- `backend/app/retrieval/__init__.py`
- `backend/app/retrieval/models.py`
- `backend/app/retrieval/ports.py`
- `backend/app/retrieval/schema.py`
- `backend/app/retrieval/embedding.py`
- `backend/app/retrieval/milvus.py`
- `backend/app/retrieval/service.py`

### Nutrition

- `backend/app/nutrition/__init__.py`
- `backend/app/nutrition/models.py`
- `backend/app/nutrition/ports.py`
- `backend/app/nutrition/calculator.py`

### Single/multi-person planning

- `backend/app/planning/__init__.py`
- `backend/app/planning/models.py`
- `backend/app/planning/ports.py`
- `backend/app/planning/scoring.py`
- `backend/app/planning/optimizer.py`
- `backend/app/planning/single.py`
- `backend/app/planning/multi.py`

### Period planning

- `backend/app/period_plans/__init__.py`
- `backend/app/period_plans/models.py`
- `backend/app/period_plans/ports.py`
- `backend/app/period_plans/service.py`

## Main interfaces

- `HybridRecipeRetriever.retrieve(RetrievalRequest) -> list[CandidateRecipe]`
- `DenseSearchPort.search_dense(...)`, `BM25SearchPort.search_bm25(...)`
- `EmbeddingPort`, `EmbeddingCachePort`, `EnabledRecipeRepositoryPort`, `SafetyValidatorPort`
- `OpenAICompatibleEmbeddingAdapter` and `RedisEmbeddingCache`
- `recipe_collection_schema(...)` with Chinese analyzer/BM25 function description
- `build_hard_filter(...)` for pre-retrieval hard constraints
- `NutritionCalculator.calculate(...)` and `NutritionCalculator.scale_reference(...)`
- `SinglePersonPlanner.plan(SinglePlanRequest)`
- `MultiPersonPlanner.plan(MultiPlanRequest)`
- `MenuOptimizer.select(...)`
- `PeriodPlanBuilder.build(PeriodPlanRequest)`
- `PeriodReplanner.replan(ReplanRequest)`
- `CheckinService.add_checkin(...)` and confirmation-only `confirm_memory(...)`
- Route-facing protocols are declared in each package's `ports.py`.

## Behavioral guarantees

- Dense top 60 and BM25 top 60 execute concurrently. Dense/embedding failure degrades to BM25; both branches failing returns an empty candidate list.
- Hard constraints are compiled into both Milvus branch filters before retrieval. Results then pass canonical Mongo `get_enabled`, pre-safety validation, feature reranking, and post-safety validation.
- RRF uses `k=60`. Query intent, nutrition fit, recent changes, stable preferences, and diversity are deterministic features with recorded score components. No generative-model reranking is used.
- Retrieval output is only `CandidateRecipe`; its IDs and fields are reconstructed from enabled canonical Mongo recipes rather than trusted Milvus payloads.
- Nutrition uses actual edible grams and supports `per_100g` and `per_serving`. Missing values remain `None`; reports retain source, version, confidence, contribution records, and estimation/missing-field flags. Micronutrients are extensible keys.
- Single-person planning selects only from candidates and records hard/soft constraint decisions.
- Multi-person planning unions every hard constraint. Allergy/medical rules are never relaxed. Per-person nutrition is calculated independently from actual portion weights. OR-Tools CP-SAT is used when importable; a deterministic safety-preserving heuristic is the fallback. No-feasible cases return structured failure codes and details.
- Meat/vegetarian, hot/cold, cooking method, food group, preference, and repetition rules are explicitly versioned soft heuristics, not medical standards.
- Period plans support 3/7/30 days with direct 3-day, overlapping 3-day, and overlapping 7-day windows respectively. They preserve version history, locks, check-ins, nutrition trends, and cross-day soft-objective scores.
- Replanning touches only explicitly affected future unlocked meals. A locked meal that conflicts with current hard safety becomes `blocked_by_safety` and requires confirmation; it is not silently replaced.
- Check-ins produce in-memory `CheckinMemoryProposal` values. The durable writer protocol is invoked only by explicit confirmation.

## Composition/integration points

- Inject `infrastructure.mongo.MongoRecipeRepository` (or the existing repository implementing `get_enabled`) into `HybridRecipeRetriever.recipes`.
- Inject `safety.validator.SafetyEngine` as the retrieval/planning safety implementation.
- Wrap the lifecycle-owned Milvus client with `MilvusHybridSearchAdapter`; the adapter does not create or close the client.
- Construct the OpenAI-compatible embedding client in the application composition root and inject it into `OpenAICompatibleEmbeddingAdapter`. No API key is read or hard-coded by this package.
- Wrap the lifecycle-owned Redis client with `RedisEmbeddingCache`; namespace and TTL can be supplied by the composition root.
- Routers/agents should depend on the protocols in `retrieval/ports.py`, `nutrition/ports.py`, `planning/ports.py`, and `period_plans/ports.py`.
- Persistence of period plans and confirmed check-in memory remains outside these modules through injected ports.

## Dependencies and environment

- Uses existing dependencies: `pydantic`, `pymilvus`, `openai`-compatible client shape, and `redis`-compatible async client shape.
- Optional: `ortools`. It is deliberately optional; absence automatically selects the deterministic heuristic, so no requirement change is necessary for safe operation.
- No real service connection is opened at import or construction time.
- No API keys, URLs, collection names, Redis namespaces, or model credentials are hard-coded. Collection name, embedding model, cache namespace/TTL, clients, and repositories are constructor inputs.
- Per task boundary, no changes were made to `main.py`, routers, `core/config`, requirements, `.env`, or `.env.example`.

## Verification scope

- Per the user request, no tests were added and no test or review workflow was run.
