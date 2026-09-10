# Personalized Diet Agent Master Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Deliver the approved personalized diet Agent redesign through four independently testable phases while keeping the application runnable after every phase.

**Architecture:** Keep FastAPI and Vue 3 as a modular monolith. A primary multimodal large model is the natural-language question-answering and explanation core, while a typed orchestrator supplies it with memory, retrieval, nutrition, planning and Doctor Agent results. MongoDB is the business source of truth, Milvus owns dense and BM25 indexes, and Redis owns low-latency session and job state.

**Tech Stack:** Python 3.11, FastAPI, Pydantic 2, PyMongo Async, Milvus/PyMilvus, Redis, OR-Tools CP-SAT, OpenAI-compatible multimodal adapter, Vue 3, Vite, Pinia, Element Plus, ECharts, Vitest, Playwright, pytest, Docker Compose, Nginx.

## Global Constraints

- All recommended dishes must resolve to enabled MongoDB recipe documents.
- Allergies, explicit avoidances, disabled recipes, and confirmed medical restrictions are non-relaxable code-level constraints.
- The model may return recipe IDs only from the supplied candidate set.
- The primary large model answers ordinary dietary questions as well as plan explanations; deterministic services remain responsible for facts, calculations and hard constraints.
- MongoDB stores source documents, Milvus stores vectors and BM25 data, Redis stores ephemeral low-latency state.
- Use one multimodal model adapter for text, food images, and medical-report images; use separate ASR only when the configured model lacks audio input.
- Doctor Agent provides dietary analysis only, never diagnosis or medication advice.
- Preserve the existing mint and emerald visual identity and keep Element Plus as the sole component system.
- P95 time to first token must be below 2 seconds, P95 single-turn latency below 8 seconds, and average multi-turn latency below 6 seconds in the delivery environment.
- Keep SQLite, JSON, and FAISS inputs as read-only rollback artifacts until migration acceptance.
- Every task follows test-driven development and ends with focused verification.
- The current workspace has no `.git` metadata. Execute commit steps only after repository metadata is restored; otherwise record the intended commit message in the phase report.

---

## Execution Order

### Phase 1: Baseline Repair and Data Migration

Plan: `docs/superpowers/plans/2026-08-13-phase-1-baseline-data-migration.md`

Produces:

- Reproducible backend and frontend test baseline.
- MongoDB, Milvus, Redis and worker services in Docker Compose.
- Typed repositories and application lifecycle connections.
- Idempotent migration, validation and rollback commands.
- Fixed API client, SSE, profile-field, recipe-ID, detail-route and persistence defects.
- A single supported backend and frontend runtime path.

Gate before Phase 2:

```powershell
python -m pytest backend/tests/phase1 -q
pnpm --dir frontend test -- --run
python scripts/migrate_to_mongo.py --dry-run
python scripts/validate_migration.py
```

Expected: all tests pass, dry-run reports zero fatal issues, and validation reports matching core record counts.

### Phase 2: Multi-Agent, Memory, Hybrid RAG and Multimodal Doctor

Plan: `docs/superpowers/plans/2026-08-13-phase-2-agent-memory-rag.md`

Consumes:

- `MongoRepositories`
- `RedisStateStore`
- `MilvusSearchStore`
- Canonical `Recipe`, `Profile`, `MealPlan` models

Produces:

- Typed Agent task graph.
- Primary large-model question answering grounded in profile, memory and retrieved evidence.
- Three-layer memory and profile composition.
- Dense plus BM25 retrieval with RRF.
- Candidate-only recipe selection and post-validation.
- Single-person and multi-person planners.
- Per-person portion-based nutrition calculations.
- Unified multimodal food and medical-report analysis.
- Authenticated POST SSE conversation protocol.

Gate before Phase 3:

```powershell
python -m pytest backend/tests/phase2 -q
python harness/run_phase2.py --base-url http://localhost:8000 --output reports/phase2/latest.json
```

Expected: zero hard-constraint violations, zero unknown recipe IDs, and all deterministic context-retention cases pass.

### Phase 3: Period Plans and Check-ins

Plan: `docs/superpowers/plans/2026-08-13-phase-3-period-plans-checkins.md`

Consumes:

- `AgentOrchestrator`
- `SinglePersonPlanner`
- `MultiPersonPlanner`
- `MemoryService`
- `NutritionCalculator`

Produces:

- 3-day, 7-day and 30-day rolling plans.
- Locked meals and minimal plan patches.
- Check-ins, actual portions, substitutions and feedback.
- Short-term memory updates and long-term promotion proposals.
- Period-plan API and functional Vue page.

Gate before Phase 4:

```powershell
python -m pytest backend/tests/phase3 -q
pnpm --dir frontend test -- --run src/components/period src/views/front/__tests__/PeriodPlan.test.js
python harness/run_phase3.py --base-url http://localhost:8000 --output reports/phase3/latest.json
```

Expected: locked meals remain unchanged, local edits preserve unrelated meals, and check-ins update only eligible future plan state.

### Phase 4: Frontend Integration, Harness and Performance

Plan: `docs/superpowers/plans/2026-08-13-phase-4-frontend-performance-harness.md`

Consumes all earlier interfaces and produces:

- Unified responsive user and admin UI.
- Profile memory and medical-report surfaces.
- Text, audio and image chat input.
- Correct single, multi, period and check-in flows.
- Full harness, Playwright flows and performance reports.
- Deployment, migration, environment and operations documentation.

Final gate:

```powershell
powershell -ExecutionPolicy Bypass -File scripts/preflight.ps1
```

Expected:

- Allergy and explicit-avoidance violations: 0.
- Unknown or disabled recipe recommendations: 0.
- Deterministic hard-constraint retention: 100%.
- Unrelated dish preservation for single-item edits: 100%.
- Low-confidence critical medical fields requiring confirmation: 100%.
- P95 time to first token below 2 seconds.
- P95 single-turn latency below 8 seconds.
- Average multi-turn latency below 6 seconds.

## Cross-Phase Review Checkpoints

- [ ] After Phase 1, compare migrated MongoDB counts and sampled documents with SQLite and JSON sources.
- [ ] After Phase 2, review safety and hallucination reports before enabling model-written explanations in the UI.
- [ ] After Phase 3, review 3-day, 7-day and 30-day diversity and nutrition reports.
- [ ] After Phase 4, run the complete cold-cache and warm-cache delivery gate.
- [ ] Keep rollback artifacts until the user accepts the final migration report.
