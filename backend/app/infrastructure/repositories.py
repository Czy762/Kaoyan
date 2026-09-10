"""Composition root for lifecycle-owned infrastructure clients."""
from __future__ import annotations

import inspect
import logging
from dataclasses import dataclass
from typing import Any, Callable

from .milvus import MilvusSearchStore, create_milvus_client
from .mongo import MongoRepositories, create_mongo_client
from .redis_state import RedisStateStore, create_redis_client

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class ServiceFactories:
    create_mongo: Callable[[Any], Any] = create_mongo_client
    create_milvus: Callable[[Any], Any] = create_milvus_client
    create_redis: Callable[[Any], Any] = create_redis_client


@dataclass
class ApplicationServices:
    mongo: MongoRepositories
    milvus: MilvusSearchStore
    redis: RedisStateStore
    model_client: Any | None = None
    multimodal_analyzer: Any | None = None
    orchestrator: Any | None = None
    retriever: Any | None = None
    single_planner: Any | None = None
    multi_planner: Any | None = None
    period_plan_builder: Any | None = None
    period_replanner: Any | None = None
    durable_memory: Any | None = None
    working_memory: Any | None = None
    memory_service: Any | None = None

    async def health(self) -> dict[str, str]:
        checks = (
            ("mongodb", self.mongo.health()),
            ("milvus", self.milvus.health()),
            ("redis", self.redis.health()),
        )
        states: dict[str, str] = {}
        for name, check in checks:
            try:
                states[name] = "ok" if await check else "unavailable"
            except Exception:
                states[name] = "unavailable"
        return states

    async def close(self) -> None:
        for name, service in (
            ("redis", self.redis),
            ("milvus", self.milvus),
            ("mongodb", self.mongo),
        ):
            try:
                await service.close()
            except Exception as exc:
                logger.warning("Failed to close %s client: %s", name, exc)


async def _create(factory, settings) -> Any | None:
    try:
        result = factory(settings)
        return await result if inspect.isawaitable(result) else result
    except Exception as exc:
        logger.warning("Dependency client creation failed: %s", type(exc).__name__)
        return None


async def create_services(settings, factories: ServiceFactories | Any | None = None) -> ApplicationServices:
    factories = factories or ServiceFactories()
    mongo_client = await _create(factories.create_mongo, settings)
    milvus_client = await _create(factories.create_milvus, settings)
    redis_client = await _create(factories.create_redis, settings)
    services = ApplicationServices(
        mongo=MongoRepositories(
            client=mongo_client,
            database_name=settings.MONGODB_DATABASE,
            recipes_collection=settings.MONGODB_RECIPES_COLLECTION,
            profiles_collection=settings.MONGODB_PROFILES_COLLECTION,
            plans_collection=settings.MONGODB_PLANS_COLLECTION,
            conversations_collection=settings.MONGODB_CONVERSATIONS_COLLECTION,
            collection_names={
                "users": settings.MONGODB_USERS_COLLECTION,
                "profiles": settings.MONGODB_PROFILES_COLLECTION,
                "memory_items": settings.MONGODB_MEMORY_ITEMS_COLLECTION,
                "conversations": settings.MONGODB_CONVERSATIONS_COLLECTION,
                "recipes": settings.MONGODB_RECIPES_COLLECTION,
                "knowledge_documents": settings.MONGODB_KNOWLEDGE_DOCUMENTS_COLLECTION,
                "meal_plans": settings.MONGODB_PLANS_COLLECTION,
                "plan_versions": settings.MONGODB_PLAN_VERSIONS_COLLECTION,
                "checkins": settings.MONGODB_CHECKINS_COLLECTION,
                "medical_reports": settings.MONGODB_MEDICAL_REPORTS_COLLECTION,
                "agent_runs": settings.MONGODB_AGENT_RUNS_COLLECTION,
                "audit_logs": settings.MONGODB_AUDIT_LOGS_COLLECTION,
                "outbox_events": settings.MONGODB_OUTBOX_EVENTS_COLLECTION,
                "uploads": settings.MONGODB_UPLOADS_COLLECTION,
                "period_plans": settings.MONGODB_PERIOD_PLANS_COLLECTION,
            },
        ),
        milvus=MilvusSearchStore(
            client=milvus_client,
            collection_name=settings.MILVUS_RECIPE_COLLECTION,
            index_version=settings.SEARCH_INDEX_VERSION,
        ),
        redis=RedisStateStore(client=redis_client),
    )
    try:
        await services.mongo.ensure_indexes()
    except Exception as exc:
        logger.warning("MongoDB index setup unavailable: %s", type(exc).__name__)
    try:
        from app.multimodal import MultimodalAnalyzer, MultimodalClientSettings, OpenAICompatibleMultimodalClient
        model_settings = MultimodalClientSettings(
            api_key=settings.MULTIMODAL_API_KEY or settings.OPENAI_API_KEY,
            api_base=settings.MULTIMODAL_API_BASE or settings.LLM_API_BASE,
            model=settings.MULTIMODAL_MODEL or settings.LLM_MAIN_MODEL,
        )
        if model_settings.api_key and model_settings.model:
            from openai import AsyncOpenAI
            services.model_client = OpenAICompatibleMultimodalClient(
                model_settings,
                client=AsyncOpenAI(
                    api_key=model_settings.api_key,
                    base_url=model_settings.api_base,
                    timeout=settings.MODEL_TIMEOUT_SECONDS,
                ),
            )
            services.multimodal_analyzer = MultimodalAnalyzer(
                services.model_client,
                metric_confidence_threshold=settings.MEDICAL_CONFIDENCE_THRESHOLD,
            )
    except Exception as exc:
        logger.warning("Model client unavailable: %s", type(exc).__name__)
    try:
        # Imports stay inside the factory so partially deployed planning packages do
        # not prevent API startup; dependent routes return 503 until wiring exists.
        from app.planning import MultiPersonPlanner, SinglePersonPlanner
        from app.period_plans.service import PeriodPlanBuilder, PeriodReplanner
        services.single_planner = SinglePersonPlanner()
        services.multi_planner = MultiPersonPlanner()
        services.period_plan_builder = PeriodPlanBuilder()
        services.period_replanner = PeriodReplanner()
    except (ImportError, AttributeError) as exc:
        logger.warning("Planning runtime unavailable: %s", type(exc).__name__)
    try:
        if milvus_client is not None:
            from app.retrieval.milvus import MilvusHybridSearchAdapter
            services.retriever = MilvusHybridSearchAdapter(
                milvus_client, collection_name=settings.MILVUS_RECIPE_COLLECTION
            )
    except (ImportError, AttributeError) as exc:
        logger.warning("Milvus retrieval adapter unavailable: %s", type(exc).__name__)
    try:
        if mongo_client is not None and redis_client is not None:
            from app.infrastructure.memory_store import MongoDurableMemoryStore
            from app.memory.service import MemoryService
            from app.memory.working import RedisWorkingMemoryStore
            services.durable_memory = MongoDurableMemoryStore(services.mongo.memory_items)
            services.working_memory = RedisWorkingMemoryStore(
                redis_client, namespace=f"{settings.REDIS_KEY_PREFIX}:working-memory"
            )
            services.memory_service = MemoryService(services.durable_memory, services.working_memory)
    except (ImportError, AttributeError) as exc:
        logger.warning("Memory runtime unavailable: %s", type(exc).__name__)
    try:
        # 多智能体编排器：知识库检索 + 学习记忆 + 计划生成 + 回答
        if services.model_client is not None:
            from app.agents.answer import AnswerAgent
            from app.agents.orchestrator import AgentOrchestrator
            from app.agents.specialists import MemoryAgent, RetrievalAgent, StudyPlannerAgent
            from app.retrieval.knowledge_adapter import KnowledgeRetrievalAdapter
            from app.services.study_planner import StudyPlanner
            services.orchestrator = AgentOrchestrator(
                answer=AnswerAgent(services.model_client),
                memory=MemoryAgent(services.memory_service) if services.memory_service else None,
                retrieval=RetrievalAgent(KnowledgeRetrievalAdapter(), limit=6),
                planner=StudyPlannerAgent(StudyPlanner()),
            )
            logger.info("Agent orchestrator wired (kaoyan)")
    except (ImportError, AttributeError) as exc:
        logger.warning("Agent orchestrator unavailable: %s", type(exc).__name__)
    return services
