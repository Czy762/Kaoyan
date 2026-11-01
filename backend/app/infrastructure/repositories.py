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
    multimodal_client: Any | None = None
    orchestrator: Any | None = None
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
            conversations_collection=settings.MONGODB_CONVERSATIONS_COLLECTION,
            collection_names={
                "users": settings.MONGODB_USERS_COLLECTION,
                "memory_items": settings.MONGODB_MEMORY_ITEMS_COLLECTION,
                "conversations": settings.MONGODB_CONVERSATIONS_COLLECTION,
                "knowledge_documents": settings.MONGODB_KNOWLEDGE_DOCUMENTS_COLLECTION,
                "agent_runs": settings.MONGODB_AGENT_RUNS_COLLECTION,
                "audit_logs": settings.MONGODB_AUDIT_LOGS_COLLECTION,
                "outbox_events": settings.MONGODB_OUTBOX_EVENTS_COLLECTION,
                "uploads": settings.MONGODB_UPLOADS_COLLECTION,
                "wrong_answers": settings.MONGODB_WRONG_ANSWERS_COLLECTION,
                "study_plans": settings.MONGODB_STUDY_PLANS_COLLECTION,
                "profiles": "profiles",
            },
        ),
        milvus=MilvusSearchStore(
            client=milvus_client,
            collection_name=settings.MILVUS_KNOWLEDGE_COLLECTION,
            index_version=settings.SEARCH_INDEX_VERSION,
        ),
        redis=RedisStateStore(client=redis_client),
    )
    try:
        await services.mongo.ensure_indexes()
    except Exception as exc:
        logger.warning("MongoDB index setup unavailable: %s", type(exc).__name__)
    try:
        from app.multimodal import MultimodalClientSettings, OpenAICompatibleMultimodalClient
        # 文本对话模型（LLM）：普通对话走独立配置（如 agnes），与多模态解耦
        llm_settings = MultimodalClientSettings(
            api_key=settings.OPENAI_API_KEY,
            api_base=settings.LLM_API_BASE,
            model=settings.LLM_MAIN_MODEL,
        )
        if llm_settings.api_key and llm_settings.model:
            from openai import AsyncOpenAI
            services.model_client = OpenAICompatibleMultimodalClient(
                llm_settings,
                client=AsyncOpenAI(
                    api_key=llm_settings.api_key,
                    base_url=llm_settings.api_base,
                    timeout=settings.MODEL_TIMEOUT_SECONDS,
                ),
            )
        # 多模态模型（语音转写 / 图片识别）：仅多模态任务使用
        mm_settings = MultimodalClientSettings(
            api_key=settings.MULTIMODAL_API_KEY,
            api_base=settings.MULTIMODAL_API_BASE,
            model=settings.MULTIMODAL_MODEL,
        )
        if mm_settings.api_key and mm_settings.model:
            from openai import AsyncOpenAI
            services.multimodal_client = OpenAICompatibleMultimodalClient(
                mm_settings,
                client=AsyncOpenAI(
                    api_key=mm_settings.api_key,
                    base_url=mm_settings.api_base,
                    timeout=settings.MODEL_TIMEOUT_SECONDS,
                ),
            )
    except Exception as exc:
        logger.warning("Model client unavailable: %s", type(exc).__name__)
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
            from app.agents.specialists import ExamPointAgent, MemoryAgent, RetrievalAgent, StudyPlannerAgent
            from app.retrieval.knowledge_adapter import KnowledgeRetrievalAdapter
            from app.services.study_planner import StudyPlanner
            services.orchestrator = AgentOrchestrator(
                answer=AnswerAgent(services.model_client),
                memory=MemoryAgent(services.memory_service) if services.memory_service else None,
                retrieval=RetrievalAgent(KnowledgeRetrievalAdapter(), limit=6),
                planner=StudyPlannerAgent(StudyPlanner()),
                exam_point=ExamPointAgent(services.model_client),
                off_topic_client=services.model_client,
            )
            logger.info("Agent orchestrator wired (kaoyan)")
    except (ImportError, AttributeError) as exc:
        logger.warning("Agent orchestrator unavailable: %s", type(exc).__name__)
    return services
