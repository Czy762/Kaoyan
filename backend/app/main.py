"""FastAPI main application entry point."""
from __future__ import annotations
import asyncio
import sys
import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.core.mongo_db import get_mongo
from app.core.config import settings
from app.infrastructure.repositories import ServiceFactories, create_services
from app.services.cache_service import cache
from app.services.recipe_db import get_active_recipes
from app.services.faiss_indexer import get_faiss


@asynccontextmanager
async def _legacy_lifespan(app: FastAPI):
    if not hasattr(app.state, "dependency_health"):
        app.state.dependency_health = {
            "mongodb": "unavailable",
            "milvus": "unavailable",
            "redis": "unavailable",
        }
    if not hasattr(app.state, "recipe_count"):
        app.state.recipe_count = 0

    if getattr(app.state, "skip_legacy_startup", False):
        yield
        return

    try:
        await cache.connect()
        pong = await cache.ping()
        app.state.dependency_health["redis"] = "ok" if pong else "unavailable"
        logger.info(f"Redis connected: {pong}")
    except Exception as e:
        app.state.dependency_health["redis"] = "unavailable"
        logger.warning(f"Redis connection failed: {e}")

    indexer = get_faiss()
    recipes = get_active_recipes()
    app.state.recipe_count = len(recipes)
    if not indexer.load():
        if recipes:
            indexer.rebuild(recipes)
            logger.info(f"FAISS index built with {len(recipes)} recipes")
        else:
            logger.warning("No recipes found; run scripts/generate_recipes.py first")
    else:
        logger.info(f"FAISS index loaded ({indexer._index.ntotal if indexer._index else 0} vectors)")

    from app.services.recipe_db import get_blacklist_config, save_blacklist_config
    cfg = await get_blacklist_config()
    if not cfg.get("global_allergens"):
        default = {
            "global_allergens": ["花生", "海鲜", "坚果", "鸡蛋", "牛奶", "大豆", "小麦", "芒果", "芝麻"],
            "chronic_restrictions": {
                "高血压": ["咸菜", "腌制品", "味精", "高盐酱油"],
                "糖尿病": ["蔗糖", "葡萄糖", "蜂蜜", "甜点"],
                "痛风": ["啤酒", "动物内脏", "沙丁鱼", "浓肉汤", "火锅"],
                "高血脂": ["肥肉", "动物油", "油炸食品", "奶油"],
            }
        }
        await save_blacklist_config(default)
        logger.info("Blacklist config seeded")

    yield

    await cache.close()
    logger.info("Server shut down cleanly")


@asynccontextmanager
async def lifespan(app: FastAPI):
    injected_factories = getattr(app.state, "service_factories", None)
    has_injected_factories = injected_factories is not None
    if getattr(app.state, "skip_legacy_startup", False) and injected_factories is None:
        injected_factories = ServiceFactories(
            create_mongo=lambda _settings: None,
            create_milvus=lambda _settings: None,
            create_redis=lambda _settings: None,
        )

    services = await create_services(settings, injected_factories)
    app.state.services = services
    if has_injected_factories or not hasattr(app.state, "dependency_health"):
        app.state.dependency_health = await services.health()

    try:
        async with _legacy_lifespan(app):
            yield
    finally:
        await services.close()


app = FastAPI(
    title=settings.APP_NAME,
    version="2.0.0",
    description="ZX-2026-0301 个性化膳食规划 Agent 后端服务",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 挂载 /uploads 静态服务，前端可通过 /uploads/knowledge/xxx.pdf 在线预览
try:
    _uploads_root = Path(settings.UPLOAD_DIR)
    _uploads_root.mkdir(parents=True, exist_ok=True)
    app.mount("/uploads", StaticFiles(directory=str(_uploads_root)), name="uploads")
    logger.info(f"Static files mounted at /uploads -> {_uploads_root}")
except Exception as _upload_mount_err:
    logger.warning(f"Failed to mount /uploads static dir: {_upload_mount_err}")


@app.get("/health")
async def health():
    return {
        "status": "ok",
        "version": "2.0.0",
        "app": settings.APP_NAME,
        "recipes": app.state.recipe_count,
        "dependencies": app.state.dependency_health,
        "versions": {
            "api": "2.0.0",
            "search_index": settings.SEARCH_INDEX_VERSION,
        },
    }


@app.get("/ready")
async def ready():
    dependencies = getattr(app.state, "dependency_health", {
        "mongodb": "unavailable",
        "milvus": "unavailable",
        "redis": "unavailable",
    })
    is_ready = all(state == "ok" for state in dependencies.values())
    payload = {
        "status": "ready" if is_ready else "not_ready",
        "dependencies": dependencies,
    }
    return JSONResponse(payload, status_code=200 if is_ready else 503)


def _register_routers():
    """注册所有路由模块"""
    routers = [
        ("auth",        "app.routers.auth"),
        ("profile",     "app.routers.profile"),
        ("recommend",   "app.routers.recommendation"),
        ("recipe",      "app.routers.recipe_router"),
        ("admin",       "app.routers.admin"),
        ("eval",        "app.routers.eval"),
        ("meals",       "app.routers.meals"),
        ("multimodal",  "app.routers.multimodal"),
        ("conversation", "app.routers.conversation"),
        ("uploads", "app.routers.uploads"),
        ("plans", "app.routers.plans"),
        ("period_plans", "app.routers.period_plans"),
        ("knowledge", "app.routers.knowledge"),
    ]
    import importlib
    for name, module_path in routers:
        try:
            mod = importlib.import_module(module_path)
            if hasattr(mod, "router"):
                app.include_router(mod.router)
                logger.info(f"  {name} router registered")
        except ImportError as e:
            logger.warning(f"  {name} router skipped: {e}")


_register_routers()


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app.main:app", host="0.0.0.0", port=8000, reload=settings.DEBUG)
