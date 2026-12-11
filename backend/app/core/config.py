"""Application configuration loaded from environment variables."""
from __future__ import annotations

import logging
import os
from typing import List

from pydantic_settings import BaseSettings

logger = logging.getLogger(__name__)


class Settings(BaseSettings):
    APP_NAME: str = "考研智学助手"
    DEBUG: bool = False

    SECRET_KEY: str = os.getenv("SECRET_KEY", "kaoyan-2026-secret-change-me")
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24

    # 微信小程序登录（jscode2session）
    WECHAT_APPID: str = os.getenv("WECHAT_APPID", "")
    WECHAT_SECRET: str = os.getenv("WECHAT_SECRET", "")

    MONGODB_URI: str = os.getenv("MONGODB_URI", "mongodb://mongodb:27017")
    MONGODB_DATABASE: str = os.getenv("MONGODB_DATABASE", "kaoyan")
    MONGODB_CONNECT_TIMEOUT_MS: int = int(os.getenv("MONGODB_CONNECT_TIMEOUT_MS", "5000"))
    MONGODB_SERVER_SELECTION_TIMEOUT_MS: int = int(
        os.getenv("MONGODB_SERVER_SELECTION_TIMEOUT_MS", "5000")
    )
    MONGODB_SOCKET_TIMEOUT_MS: int = int(os.getenv("MONGODB_SOCKET_TIMEOUT_MS", "10000"))
    MONGODB_CONVERSATIONS_COLLECTION: str = os.getenv(
        "MONGODB_CONVERSATIONS_COLLECTION", "conversations"
    )
    MONGODB_USERS_COLLECTION: str = os.getenv("MONGODB_USERS_COLLECTION", "users")
    MONGODB_MEMORY_ITEMS_COLLECTION: str = os.getenv("MONGODB_MEMORY_ITEMS_COLLECTION", "memory_items")
    MONGODB_KNOWLEDGE_DOCUMENTS_COLLECTION: str = os.getenv("MONGODB_KNOWLEDGE_DOCUMENTS_COLLECTION", "knowledge_documents")
    MONGODB_AGENT_RUNS_COLLECTION: str = os.getenv("MONGODB_AGENT_RUNS_COLLECTION", "agent_runs")
    MONGODB_AUDIT_LOGS_COLLECTION: str = os.getenv("MONGODB_AUDIT_LOGS_COLLECTION", "audit_logs")
    MONGODB_OUTBOX_EVENTS_COLLECTION: str = os.getenv("MONGODB_OUTBOX_EVENTS_COLLECTION", "outbox_events")
    MONGODB_UPLOADS_COLLECTION: str = os.getenv("MONGODB_UPLOADS_COLLECTION", "uploads")
    MONGODB_WRONG_ANSWERS_COLLECTION: str = os.getenv("MONGODB_WRONG_ANSWERS_COLLECTION", "wrong_answers")
    MONGODB_STUDY_PLANS_COLLECTION: str = os.getenv("MONGODB_STUDY_PLANS_COLLECTION", "study_plans")

    MILVUS_URI: str = os.getenv("MILVUS_URI", "http://milvus:19530")
    MILVUS_TOKEN: str = os.getenv("MILVUS_TOKEN", "")
    MILVUS_CONNECT_TIMEOUT_SECONDS: float = float(
        os.getenv("MILVUS_CONNECT_TIMEOUT_SECONDS", "5")
    )
    MILVUS_KNOWLEDGE_COLLECTION: str = os.getenv("MILVUS_KNOWLEDGE_COLLECTION", "knowledge_embeddings")
    SEARCH_INDEX_VERSION: str = os.getenv("SEARCH_INDEX_VERSION", "v1")
    # 启动自愈：启动后延迟 N 秒做一次"向量库 vs 文档库"一致性体检，不一致则后台补齐。
    # 只补缺失块（约 1-2 分钟），不阻塞服务对外可用；设 0 可关闭。
    VECTOR_SELF_HEAL: bool = os.getenv("VECTOR_SELF_HEAL", "1").lower() not in ("0", "false", "no")
    VECTOR_SELF_HEAL_DELAY_SECONDS: int = int(os.getenv("VECTOR_SELF_HEAL_DELAY_SECONDS", "120"))
    # 向量检索最低相似度阈值（COSINE）：低于此分的命中直接丢弃，避免无关文档混入引用。
    # 0.36 为历史默认（偏严，会误杀"语义相关但措辞不同"的块）；可调低到 0.30 放宽召回。
    SEARCH_MIN_VECTOR_SCORE: float = float(os.getenv("SEARCH_MIN_VECTOR_SCORE", "0.36"))

    REDIS_HOST: str = os.getenv("REDIS_HOST", "redis")
    REDIS_PORT: int = int(os.getenv("REDIS_PORT", "6379"))
    REDIS_DB: int = int(os.getenv("REDIS_DB", "0"))
    REDIS_URL: str = os.getenv("REDIS_URL", "redis://redis:6379/0")
    REDIS_CONNECT_TIMEOUT_SECONDS: float = float(
        os.getenv("REDIS_CONNECT_TIMEOUT_SECONDS", "5")
    )
    REDIS_SOCKET_TIMEOUT_SECONDS: float = float(os.getenv("REDIS_SOCKET_TIMEOUT_SECONDS", "5"))
    REDIS_MAX_CONNECTIONS: int = int(os.getenv("REDIS_MAX_CONNECTIONS", "100"))
    CACHE_TTL_SECONDS: int = int(os.getenv("CACHE_TTL_SECONDS", "3600"))
    WORKING_MEMORY_TTL_SECONDS: int = int(os.getenv("WORKING_MEMORY_TTL_SECONDS", "86400"))
    IDEMPOTENCY_TTL_SECONDS: int = int(os.getenv("IDEMPOTENCY_TTL_SECONDS", "86400"))
    REDIS_KEY_PREFIX: str = os.getenv("REDIS_KEY_PREFIX", "kaoyan")

    # 考研知识库预设分类（管理后台/前端下拉选择用）
    KNOWLEDGE_CATEGORIES: List[str] = ["政治", "英语", "数学", "专业课"]

    LLM_API_BASE: str = os.getenv("LLM_API_BASE", "https://apihub.agnes-ai.com/v1")
    LLM_LIGHT_MODEL: str = os.getenv("LLM_LIGHT_MODEL", "agnes-2.0-flash")
    LLM_MAIN_MODEL: str = os.getenv("LLM_MAIN_MODEL", "agnes-2.5-pro")
    OPENAI_API_KEY: str = os.getenv("OPENAI_API_KEY", "")
    MULTIMODAL_API_KEY: str = os.getenv("MULTIMODAL_API_KEY", "")
    MULTIMODAL_API_BASE: str = os.getenv("MULTIMODAL_API_BASE", "")
    MULTIMODAL_MODEL: str = os.getenv("MULTIMODAL_MODEL", "")
    EMBEDDING_API_KEY: str = os.getenv("EMBEDDING_API_KEY", "")
    EMBEDDING_API_BASE: str = os.getenv("EMBEDDING_API_BASE", "")
    EMBEDDING_MODEL: str = os.getenv("EMBEDDING_MODEL", "")
    ASR_API_KEY: str = os.getenv("ASR_API_KEY", "")
    ASR_API_BASE: str = os.getenv("ASR_API_BASE", "")
    ASR_MODEL: str = os.getenv("ASR_MODEL", "")
    MODEL_TIMEOUT_SECONDS: float = float(os.getenv("MODEL_TIMEOUT_SECONDS", "60"))
    UPLOAD_MAX_BYTES: int = int(os.getenv("UPLOAD_MAX_BYTES", str(100 * 1024 * 1024)))  # 100MB
    UPLOAD_DIR: str = os.getenv("UPLOAD_DIR", os.path.join(os.path.expanduser("~"), ".kaoyan-uploads"))
    AGENT_NODE_TIMEOUT_SECONDS: float = float(os.getenv("AGENT_NODE_TIMEOUT_SECONDS", "15"))

    # 前端来源白名单（逗号分隔）。生产环境必须显式配置，禁止回退到 "*"。
    CORS_ALLOWED_ORIGINS: List[str] = [
        origin.strip()
        for origin in os.getenv(
            "CORS_ALLOWED_ORIGINS",
            "http://localhost:3000,http://127.0.0.1:3000,http://localhost:4173,http://127.0.0.1:4173,http://localhost:5173,http://127.0.0.1:5173",
        ).split(",")
        if origin.strip()
    ]

    class Config:
        env_file = ".env"
        extra = "ignore"


settings = Settings()

_SECRET_KEY_WARNING = (
    "You are using the default SECRET_KEY; production deployments MUST set "
    "a unique random value via the SECRET_KEY environment variable"
)
if settings.SECRET_KEY == "kaoyan-2026-secret-change-me":
    if settings.DEBUG:
        logger.warning(_SECRET_KEY_WARNING)
    else:
        logger.error(_SECRET_KEY_WARNING)
if not settings.OPENAI_API_KEY:
    logger.warning("OPENAI_API_KEY is not set; AI features will be unavailable")
