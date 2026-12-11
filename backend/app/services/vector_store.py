"""Milvus 向量库的建表、体检与自愈。

背景（这个模块存在的理由）
--------------------------
Milvus 本身不存"整份数据"，它把状态拆在三处：
- etcd            → 集合定义、segment 元信息、checkpoint（很小，最关键的"寻址表"）
- MinIO           → 真正的向量/标量数据（segment 文件，占 99% 体积）
- milvus_data 卷  → 本地 WAL（rocksmq）与临时文件

所以"Milvus 里只有元数据、真实数据在 MinIO"这个理解方向是对的，但结论要修正：
数据并没有真的丢，多数故障是三者状态不同步——etcd 里集合定义没了/段对不上，
MinIO 里的文件还在，于是表现为 `collection not found` 或 `load_collection` 卡住。

工程上的定论：**MongoDB 的 knowledge_documents 才是事实来源，向量库是可重建的派生索引。**
既然能重建，就不需要"抢救"向量数据，只需要一个幂等的自愈动作：

    ensure_collection → 算出应有的 chunk_id 集合 → 只补缺失的 → 清理多余的

本模块就实现这一动作，供三处复用：
- 后端启动自愈（main.py，检测到不一致时后台重建）
- 管理端"向量库修复"按钮（routers/admin_copilot.py）
- 命令行脚本 scripts/vector_store_doctor.py
"""
from __future__ import annotations

import asyncio
import logging
import os
import time
from typing import Any

from ..core.config import settings
from .chunking import chunk_id_of, split_content_chunks_with_pages

logger = logging.getLogger(__name__)

VECTOR_DIM = 1024            # bge-m3 dense 维度
EMBED_BATCH = 16             # 单次 embedding 文本数
# 并发批次数：本地 bge-m3 是 CPU 推理，实测 3 路已把 CPU 打满；调更高不会更快，只会互相抢核。
EMBED_CONCURRENCY = int(os.getenv("VECTOR_HEAL_EMBED_CONCURRENCY", "3"))
INSERT_BATCH = 500           # 单次 Milvus upsert 行数
QUERY_PAGE = 1000            # chunk_id 翻页大小（Milvus query 单次上限 16384）
ROW_RATIO_WARN = 0.6         # 行数低于期望的 60% 视为"索引失效"，直接重建

# 跨进程互斥锁（存 MongoDB，进程重启不失效，过期自动可抢占）
LOCK_COLLECTION = "system_locks"
HEAL_LOCK_ID = "vector-heal"

# 最近一次自愈/体检的结果，供管理端轮询展示（单进程部署，进程内状态即可）
_last_run: dict[str, Any] = {"state": "idle"}


def collection_name() -> str:
    return getattr(settings, "MILVUS_KNOWLEDGE_COLLECTION", "") or "knowledge_embeddings"


def new_client(timeout: float = 30) -> Any:
    from pymilvus import MilvusClient

    return MilvusClient(uri=settings.MILVUS_URI, timeout=timeout)


# ---------------------------------------------------------------- 建表
def ensure_collection_sync(mc: Any, collection: str, dim: int = VECTOR_DIM) -> bool:
    """集合不存在则按统一 schema 建表 + 索引 + 加载。返回是否新建。"""
    if mc.has_collection(collection):
        return False

    from pymilvus import CollectionSchema, DataType, FieldSchema
    from pymilvus.milvus_client.index import IndexParams

    fields = [
        FieldSchema(name="chunk_id", dtype=DataType.VARCHAR, max_length=64, is_primary=True),
        FieldSchema(name="document_id", dtype=DataType.VARCHAR, max_length=128),
        FieldSchema(name="dense_vector", dtype=DataType.FLOAT_VECTOR, dim=dim),
        FieldSchema(name="content", dtype=DataType.VARCHAR, max_length=4000),
        FieldSchema(name="page", dtype=DataType.INT64),
        FieldSchema(name="guide_name", dtype=DataType.VARCHAR, max_length=512),
        FieldSchema(name="category", dtype=DataType.VARCHAR, max_length=128),
        FieldSchema(name="owner_id", dtype=DataType.VARCHAR, max_length=64),
        FieldSchema(name="enabled", dtype=DataType.BOOL),
    ]
    schema = CollectionSchema(fields=fields, description="知识库向量集合")
    mc.create_collection(collection, schema=schema)
    index_params = IndexParams()
    index_params.add_index(field_name="dense_vector", index_type="FLAT", metric_type="COSINE")
    mc.create_index(collection, index_params)
    mc.load_collection(collection)
    logger.info("Milvus 集合 %s 已创建并加载（dim=%s）", collection, dim)
    return True


async def ensure_collection(collection: str | None = None) -> bool:
    """确保集合存在且已加载；返回 True 表示本次新建了集合。"""
    name = collection or collection_name()

    def _work() -> bool:
        mc = new_client(timeout=30)
        created = ensure_collection_sync(mc, name, VECTOR_DIM)
        if not created:
            state = mc.get_load_state(name)
            if not state or str(state.get("state", "")).lower().find("loaded") < 0:
                mc.load_collection(name)
        return created

    return await asyncio.to_thread(_work)


# ---------------------------------------------------------------- 读状态
def _row_count_sync(mc: Any, collection: str) -> int | None:
    if not mc.has_collection(collection):
        return None
    return int(mc.get_collection_stats(collection).get("row_count", 0))


async def row_count(collection: str | None = None) -> int | None:
    """集合行数；集合不存在返回 None。"""
    name = collection or collection_name()

    def _work() -> int | None:
        mc = new_client(timeout=15)
        return _row_count_sync(mc, name)

    return await asyncio.to_thread(_work)


def _existing_map_sync(mc: Any, collection: str) -> dict[str, str]:
    """翻页取出已有 chunk_id → content（用于判断"缺块"和"内容变了"）。"""
    mapping: dict[str, str] = {}
    offset = 0
    while True:
        rows = mc.query(
            collection_name=collection,
            filter="",
            output_fields=["chunk_id", "content"],
            limit=QUERY_PAGE,
            offset=offset,
        )
        if not rows:
            break
        for r in rows:
            if r.get("chunk_id"):
                mapping[str(r["chunk_id"])] = r.get("content") or ""
        if len(rows) < QUERY_PAGE:
            break
        offset += QUERY_PAGE
        if offset + QUERY_PAGE > 16384:  # Milvus query 的 offset+limit 上限
            logger.warning("chunk 数量超过翻页上限，已取前 %s 条", offset)
            break
    return mapping


async def existing_map(collection: str | None = None) -> dict[str, str]:
    name = collection or collection_name()

    def _work() -> dict[str, str]:
        mc = new_client(timeout=30)
        if not mc.has_collection(name):
            return {}
        return _existing_map_sync(mc, name)

    return await asyncio.to_thread(_work)


async def existing_chunk_ids(collection: str | None = None) -> set[str]:
    return set((await existing_map(collection)).keys())


def _existing_page_map_sync(mc: Any, collection: str) -> dict[str, int]:
    """翻页取出已有 chunk_id → page，用于补齐"页码变了但内容没变"的块。"""
    mapping: dict[str, int] = {}
    offset = 0
    while True:
        rows = mc.query(
            collection_name=collection,
            filter="",
            output_fields=["chunk_id", "page"],
            limit=QUERY_PAGE,
            offset=offset,
        )
        if not rows:
            break
        for r in rows:
            if r.get("chunk_id"):
                mapping[str(r["chunk_id"])] = int(r.get("page") or 0)
        if len(rows) < QUERY_PAGE:
            break
        offset += QUERY_PAGE
        if offset + QUERY_PAGE > 16384:  # Milvus query 的 offset+limit 上限
            break
    return mapping


async def existing_page_map(collection: str | None = None) -> dict[str, int]:
    name = collection or collection_name()

    def _work() -> dict[str, int]:
        mc = new_client(timeout=30)
        if not mc.has_collection(name):
            return {}
        return _existing_page_map_sync(mc, name)

    return await asyncio.to_thread(_work)


async def expected_chunks(mongo: Any, limit: int = 0) -> list[dict[str, Any]]:
    """从 MongoDB 计算"应该有"的块清单（不依赖向量库，纯 CPU）。"""
    jobs: list[dict[str, Any]] = []
    cursor = mongo.knowledge_documents.find({"enabled": True})
    if limit:
        cursor = cursor.limit(limit)
    async for doc in cursor:
        content = (doc.get("content") or "").strip()
        if not content:
            continue
        doc_id = str(doc.get("document_id", "") or "unknown")
        doc_page = int(doc.get("page", 0) or 0)
        for idx, (chunk, page) in enumerate(
            split_content_chunks_with_pages(content, default_page=doc_page)
        ):
            jobs.append({
                "chunk_id": chunk_id_of(doc_id, idx),
                "document_id": doc_id,
                "content": chunk,
                # 块级页码优先（来自页分隔符），文档级页码只作兜底
                "page": page or doc_page,
                "guide_name": (doc.get("guide_name", "") or "")[:512],
                "category": (doc.get("category", "") or "")[:128],
                "owner_id": str(doc.get("owner_id", "") or "public")[:64],
            })
    return jobs


async def audit(mongo: Any) -> dict[str, Any]:
    """体检：只读，判断向量库与文档库是否一致。"""
    name = collection_name()
    enabled_docs = await mongo.knowledge_documents.count_documents({"enabled": True})
    jobs = await expected_chunks(mongo)

    rows: int | None
    load_ok = True
    try:
        rows = await asyncio.wait_for(row_count(name), timeout=30)
    except Exception as exc:  # 连不上 / 加载卡住
        rows = None
        load_ok = False
        logger.warning("向量库体检失败: %s", exc)
    exists = rows is not None

    expected_ids = {j["chunk_id"] for j in jobs}
    existing: dict[str, str] = {}
    if exists:
        try:
            existing = await asyncio.wait_for(existing_map(name), timeout=60)
        except Exception as exc:
            load_ok = False
            logger.warning("读取已有 chunk_id 失败（集合可能无法加载）: %s", exc)

    expected = len(expected_ids)
    missing = [j["chunk_id"] for j in jobs if j["chunk_id"] not in existing]
    changed = [j["chunk_id"] for j in jobs
               if j["chunk_id"] in existing and existing[j["chunk_id"]] != j["content"][:4000]]
    stale = [cid for cid in existing if cid not in expected_ids]

    consistent = exists and load_ok and not missing and not changed and not stale
    return {
        "collection": name,
        "collection_exists": exists,
        "load_ok": load_ok,
        "enabled_docs": enabled_docs,
        "expected_chunks": expected,
        # vector_rows 是 Milvus 的统计行数：upsert 后旧行变墓碑，统计会短暂偏高，
        # 判断是否一致要看 unique_chunk_rows（真实块数）。
        "vector_rows": rows or 0,
        "unique_chunk_rows": len(existing),
        "page_covered_chunks": sum(1 for j in jobs if j["page"]),
        "missing_chunks": len(missing),
        "changed_chunks": len(changed),
        "stale_chunks": len(stale),
        "consistent": consistent,
        "needs_rebuild": expected > 0 and (not exists or not load_ok
                                          or (rows or 0) < int(expected * ROW_RATIO_WARN)),
    }


# ---------------------------------------------------------------- 自愈
async def _embed_rows(jobs: list[dict[str, Any]], on_progress=None) -> list[dict[str, Any]]:
    """并发批量 embedding，返回可直接 upsert 的行。"""
    from openai import AsyncOpenAI

    api_key = settings.EMBEDDING_API_KEY or settings.OPENAI_API_KEY
    api_base = settings.EMBEDDING_API_BASE or settings.LLM_API_BASE
    if not (api_key and api_base):
        raise RuntimeError("未配置 EMBEDDING_API_KEY / EMBEDDING_API_BASE，无法重建向量")
    model = settings.EMBEDDING_MODEL or "bge-m3"
    client = AsyncOpenAI(api_key=api_key, base_url=api_base)

    batches = [jobs[i:i + EMBED_BATCH] for i in range(0, len(jobs), EMBED_BATCH)]
    sem = asyncio.Semaphore(EMBED_CONCURRENCY)
    done = 0
    total = len(jobs)
    lock = asyncio.Lock()
    rows: list[dict[str, Any]] = []

    async def run(batch: list[dict[str, Any]]) -> None:
        nonlocal done
        async with sem:
            resp = await asyncio.wait_for(
                client.embeddings.create(model=model, input=[j["content"] for j in batch]),
                timeout=120,
            )
        vectors = [item.embedding for item in resp.data]
        for job, vec in zip(batch, vectors):
            rows.append({
                "chunk_id": job["chunk_id"],
                "document_id": job["document_id"],
                "dense_vector": [float(x) for x in vec],
                "content": job["content"][:4000],
                "page": int(job.get("page") or 0),
                "guide_name": job["guide_name"],
                "category": job["category"],
                "owner_id": job["owner_id"],
                "enabled": True,
            })
        async with lock:
            done += len(batch)
            if on_progress:
                on_progress(done, total)

    await asyncio.gather(*(run(b) for b in batches))
    return rows


async def _upsert_rows(rows: list[dict[str, Any]], collection: str) -> int:
    def _work() -> int:
        mc = new_client(timeout=60)
        written = 0
        for i in range(0, len(rows), INSERT_BATCH):
            batch = rows[i:i + INSERT_BATCH]
            mc.upsert(collection_name=collection, data=batch)
            written += len(batch)
        if written:
            mc.flush(collection)
        return written

    return await asyncio.to_thread(_work)


# ---------------------------------------------------------------- 向量缓存
# 重建之所以慢，是因为要重新跑 CPU 推理（3200 块约 30 分钟）。向量本身是确定性的：
# 同一段文本 + 同一模型永远得到同一向量。所以把算过的向量按"内容哈希"落盘缓存，
# 下次 Milvus 再被清掉时，命中缓存直接灌库（约 10 秒），只有新文档才真正推理。
# 缓存放在宿主机 bind 目录（backups/vector-store），和 Milvus 卷、容器卷完全解耦：
# `docker compose down -v` 清掉的是命名卷，这个文件还在。
CACHE_PATH = os.getenv("VECTOR_CACHE_PATH", "/vector-cache/embeddings.npz")


def _content_hash(text: str) -> str:
    import hashlib

    return hashlib.sha1(text.encode("utf-8")).hexdigest()[:16]


def _cache_load() -> dict[str, tuple[str, Any]]:
    """返回 chunk_id → (content_hash, float32 向量)。缓存损坏时静默重建。"""
    import numpy as np

    if not os.path.exists(CACHE_PATH):
        return {}
    try:
        with np.load(CACHE_PATH, allow_pickle=False) as data:
            keys = data["keys"].tolist()
            hashes = data["hashes"].tolist()
            vectors = data["vectors"]
        return {k: (h, vectors[i]) for i, (k, h) in enumerate(zip(keys, hashes))}
    except Exception as exc:
        logger.warning("向量缓存读取失败（忽略，将重新推理）: %s", exc)
        return {}


def _cache_save(entries: dict[str, tuple[str, Any]]) -> None:
    """原子写：先写临时文件再 replace，避免写到一半被中断留下坏缓存。"""
    import numpy as np

    if not entries:
        return
    keys = list(entries.keys())
    tmp = f"{CACHE_PATH}.tmp.npz"
    try:
        os.makedirs(os.path.dirname(CACHE_PATH) or ".", exist_ok=True)
        np.savez(
            tmp,
            keys=np.array(keys, dtype=str),
            hashes=np.array([entries[k][0] for k in keys], dtype=str),
            vectors=np.asarray([entries[k][1] for k in keys], dtype="float32"),
        )
        os.replace(tmp, CACHE_PATH)
    except Exception as exc:
        logger.warning("向量缓存写入失败（不影响本次修复）: %s", exc)


async def _delete_ids(ids: list[str], collection: str) -> int:
    if not ids:
        return 0

    def _work() -> int:
        mc = new_client(timeout=30)
        removed = 0
        for i in range(0, len(ids), 300):
            batch = ids[i:i + 300]
            expr = "chunk_id in [" + ", ".join(f'"{cid}"' for cid in batch) + "]"
            mc.delete(collection_name=collection, filter=expr)
            removed += len(batch)
        if removed:
            mc.flush(collection)
        return removed

    return await asyncio.to_thread(_work)


def _warm_cache_sync(collection: str, jobs: list[dict[str, Any]]) -> dict[str, tuple[str, Any]]:
    """把 Milvus 里现成的向量抄进本地缓存（不推理，只搬数据）。

    这样即使第一次修复是靠推理跑出来的，之后也能纯拷贝恢复。
    """
    mc = new_client(timeout=120)
    if not mc.has_collection(collection):
        return {}
    by_id = {j["chunk_id"]: j for j in jobs}
    entries: dict[str, tuple[str, Any]] = {}
    offset = 0
    while True:
        rows = mc.query(
            collection_name=collection,
            filter="",
            output_fields=["chunk_id", "content", "dense_vector"],
            limit=QUERY_PAGE,
            offset=offset,
        )
        if not rows:
            break
        for row in rows:
            job = by_id.get(str(row.get("chunk_id")))
            vector = row.get("dense_vector")
            if not job or not vector:
                continue
            if (row.get("content") or "") != job["content"][:4000]:
                continue  # 内容已变，旧向量不可复用
            entries[job["chunk_id"]] = (_content_hash(job["content"]), vector)
        if len(rows) < QUERY_PAGE:
            break
        offset += QUERY_PAGE
        if offset + QUERY_PAGE > 16384:
            break
    return entries


async def warm_cache(mongo: Any) -> dict[str, Any]:
    """单独把缓存填充好（CLI --warm-cache / 运维手动预热用）。"""
    jobs = await expected_chunks(mongo)
    entries = await asyncio.to_thread(_warm_cache_sync, collection_name(), jobs)
    await asyncio.to_thread(_cache_save, entries)
    logger.info("向量缓存预热完成: %s / %s 块 → %s", len(entries), len(jobs), CACHE_PATH)
    return {"cached_chunks": len(entries), "expected_chunks": len(jobs), "path": CACHE_PATH}


class VectorHealBusy(RuntimeError):
    """已有其他进程/请求在重建向量库。重建期间重复触发会让两边互相删集合。"""


def _coll(mongo: Any, name: str) -> Any:
    """兼容两种 Mongo 句柄：应用内的 MongoRepositories 与脚本里的 Motor database。"""
    from ..infrastructure.mongo import MongoRepositories

    return mongo.named(name) if isinstance(mongo, MongoRepositories) else mongo[name]


async def _acquire_heal_lock(mongo: Any, ttl_seconds: int = 3600) -> str | None:
    """基于 MongoDB 的跨进程互斥锁（启动自愈与手动修复可能同时触发）。"""
    import os
    import socket
    from datetime import datetime, timedelta, timezone

    from pymongo.errors import DuplicateKeyError

    owner = f"{socket.gethostname()}-{os.getpid()}-{int(time.time())}"
    now = datetime.now(timezone.utc)
    coll = _coll(mongo, LOCK_COLLECTION)
    doc = {"_id": HEAL_LOCK_ID, "owner": owner,
           "expires_at": now + timedelta(seconds=ttl_seconds)}
    try:
        await coll.insert_one(doc)
        return owner
    except DuplicateKeyError:
        # 上一次任务异常退出留下的过期锁可以抢占
        result = await coll.update_one(
            {"_id": HEAL_LOCK_ID, "expires_at": {"$lt": now}},
            {"$set": {"owner": owner, "expires_at": now + timedelta(seconds=ttl_seconds)}},
        )
        return owner if getattr(result, "modified_count", 0) else None


async def _release_heal_lock(mongo: Any, owner: str) -> None:
    try:
        await _coll(mongo, LOCK_COLLECTION).delete_one({"_id": HEAL_LOCK_ID, "owner": owner})
    except Exception as exc:
        logger.warning("释放向量库重建锁失败（会自动过期）: %s", exc)


async def _do_heal(
    mongo: Any,
    *,
    force_rebuild: bool = False,
    prune: bool = True,
    on_progress=None,
) -> dict[str, Any]:
    """真正执行修复；调用方需已持有重建锁。"""
    global _last_run

    started = time.time()
    name = collection_name()

    def _progress(done: int, total: int) -> None:
        _last_run = {"state": "running", "phase": "embed", "done": done, "total": total,
                     "collection": name, "started_at": started}
        if on_progress:
            on_progress(done, total)

    _last_run = {"state": "running", "phase": "prepare", "collection": name,
                 "started_at": started, "done": 0, "total": 0}

    created = False
    dropped = False
    if force_rebuild:
        def _drop() -> None:
            mc = new_client(timeout=30)
            if mc.has_collection(name):
                mc.drop_collection(name)

        try:
            await asyncio.to_thread(_drop)
            dropped = True
            logger.warning("已删除向量集合 %s，准备按 Mongo 全量重建", name)
        except Exception as exc:
            logger.warning("删除集合失败（将尝试直接重建）: %s", exc)

    created = await ensure_collection(name)

    jobs = await expected_chunks(mongo)
    total_expected = len(jobs)
    page_covered = sum(1 for j in jobs if j["page"])

    existing: dict[str, str] = {}
    if not created:
        try:
            existing = await existing_map(name)
        except Exception as exc:
            logger.warning("读取已有 chunk_id 失败: %s", exc)

    cache = await asyncio.to_thread(_cache_load)

    # 已有块的页码（只在需要时查一次，用于"内容没变但页码该更新"的补齐）
    page_map: dict[str, int] = {}
    if existing:
        try:
            page_map = await existing_page_map(name)
        except Exception as exc:
            logger.warning("读取已有块页码失败（本轮跳过页码校准）: %s", exc)

    # 待写 = 库里没有的块 + 内容已变更的块 + 页码该更新但仍是旧值的块
    # 页码变化不重跑推理：向量按内容缓存，命中缓存即可覆盖写（秒级）
    todo = [
        j for j in jobs
        if j["chunk_id"] not in existing
        or existing[j["chunk_id"]] != j["content"][:4000]
        or (j["page"] and page_map.get(j["chunk_id"], 0) != j["page"])
    ]

    # 缓存命中就不必再推理——这是"Milvus 又被清了"时从 30 分钟变 10 秒的关键
    cached_hits: list[dict[str, Any]] = []
    to_embed: list[dict[str, Any]] = []
    for job in todo:
        hit = cache.get(job["chunk_id"])
        if hit and hit[0] == _content_hash(job["content"]):
            cached_hits.append({
                "chunk_id": job["chunk_id"],
                "document_id": job["document_id"],
                "dense_vector": [float(x) for x in hit[1]],
                "content": job["content"][:4000],
                "page": int(job.get("page") or 0),
                "guide_name": job["guide_name"],
                "category": job["category"],
                "owner_id": job["owner_id"],
                "enabled": True,
            })
        else:
            to_embed.append(job)

    logger.info(
        "向量库自愈：期望 %s 块，已有 %s 块，待补 %s 块（缓存命中 %s，需推理 %s）",
        total_expected, len(existing), len(todo), len(cached_hits), len(to_embed),
    )

    written = 0
    if todo:
        rows = list(cached_hits)
        if to_embed:
            rows.extend(await _embed_rows(to_embed, on_progress=_progress))
            for row in rows:
                if row["chunk_id"] not in cache:
                    cache[row["chunk_id"]] = (_content_hash(row["content"]), row["dense_vector"])
        if rows:
            written = await _upsert_rows(rows, name)

    # 缓存按当前文档口径收敛（删掉已不存在/已变更的旧条目），下次重建直接用
    expected_ids = {j["chunk_id"] for j in jobs}
    if jobs:
        pruned_cache = {k: v for k, v in cache.items() if k in expected_ids}
        if len(pruned_cache) < len(expected_ids):
            # 缓存不完整（首次运行 / 新增文档）：从刚修好的 Milvus 把向量抄回来，
            # 以后再次被清库就是纯拷贝（秒级），不用再推理
            warmed = await asyncio.to_thread(_warm_cache_sync, name, jobs)
            pruned_cache.update(warmed)
        await asyncio.to_thread(_cache_save, pruned_cache)

    pruned = 0
    if prune and existing:
        stale = [cid for cid in existing if cid not in expected_ids]
        if stale:
            pruned = await _delete_ids(stale, name)

    result = {
        "collection": name,
        "dropped": dropped,
        "created": created,
        "expected_chunks": total_expected,
        "page_covered_chunks": page_covered,
        "written_chunks": written,
        "cached_chunks": len(cached_hits),
        "embedded_chunks": len(to_embed),
        "pruned_chunks": pruned,
        "elapsed_seconds": round(time.time() - started, 1),
        "state": "done",
    }
    _last_run = {**result, "finished_at": time.time()}
    logger.info("向量库自愈完成: %s", result)
    return result


async def heal(
    mongo: Any,
    *,
    force_rebuild: bool = False,
    prune: bool = True,
    on_progress=None,
) -> dict[str, Any]:
    """把向量库修到与 MongoDB 一致（带跨进程互斥）。

    force_rebuild=True：删集合重建（应对"集合存在但永远 load 不出来"的坏状态）。
    全量重建是 CPU 推理瓶颈（本机 8 核、3200 块约 25~30 分钟；增量补齐只写差异块，几秒到几分钟）。
    """
    owner = await _acquire_heal_lock(mongo)
    if not owner:
        raise VectorHealBusy("已有向量库重建任务在运行")
    try:
        return await _do_heal(mongo, force_rebuild=force_rebuild, prune=prune,
                              on_progress=on_progress)
    finally:
        await _release_heal_lock(mongo, owner)


def heal_status() -> dict[str, Any]:
    return dict(_last_run)


async def audit_and_heal_if_needed(
    mongo: Any,
    *,
    reason: str = "startup",
    force_rebuild: bool | None = None,
) -> dict[str, Any]:
    """一次到位：体检 → 需要时自愈。启动期与管理端按钮共用。

    锁在体检之前拿：如果不加锁，另一个进程正在重建时本进程会看到"集合空着"
    而重复删库重建，两边互相打断，反而更慢且容易写坏。
    """
    owner = await _acquire_heal_lock(mongo)
    if not owner:
        logger.info("向量库已有重建任务在运行，跳过本次自愈（reason=%s）", reason)
        return {"action": "busy"}
    try:
        report = await audit(mongo)
        if report["consistent"]:
            logger.info("向量库体检通过（%s 块，reason=%s）", report["expected_chunks"], reason)
            return {"action": "none", "audit": report}
        logger.warning("向量库不一致（reason=%s）：%s", reason, report)
        if report["expected_chunks"] == 0:
            return {"action": "skipped", "audit": report}
        rebuild = report["needs_rebuild"] if force_rebuild is None else force_rebuild
        healed = await _do_heal(mongo, force_rebuild=rebuild)
        return {"action": "rebuilt" if rebuild else "refilled",
                "audit": report, "heal": healed}
    finally:
        await _release_heal_lock(mongo, owner)
