"""知识检索服务：Milvus 向量检索 + MongoDB 文档管理。"""
from __future__ import annotations

import asyncio
import json
import logging
import re
import time
from typing import Any, Optional
from datetime import datetime, timezone

from pymilvus import MilvusClient

from app.core.config import settings

logger = logging.getLogger(__name__)

# 知识库集合名
KNOWLEDGE_COLLECTION = "knowledge_embeddings"

# 知识检索缓存（进程级）：存 (timestamp, results) 元组，避免写入时不含 age 字段导致 TTL 失效
_search_cache: dict[str, tuple[float, list[dict]]] = {}
_CACHE_TTL = 300  # 5 分钟


def _sanitize_text(text: str) -> str:
    """清理文本，移除特殊字符。"""
    if not text:
        return ""
    # 移除控制字符
    text = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", text)
    return text.strip()[:4000]


# 检索重排停用词：这些词不参与关键词加权，否则会把政治"考点N"等标题类文档错误顶高
_RERANK_STOPWORDS = {
    "的", "了", "是", "什么", "怎么", "怎样", "如何", "吗", "呢", "啊", "吧",
    "我", "你", "他", "她", "它", "我们", "你们", "他们",
    "在", "有", "和", "与", "及", "或", "一个", "这个", "那个",
    "请", "帮", "告诉", "一下", "现在", "目前", "关于", "对于", "根据",
    "以及", "还是", "或者", "不是", "没有", "可以", "能够", "需要", "应该",
    "考点", "知识点", "笔记", "总结", "复习", "考研", "考试", "真题",
    "内容", "方面", "问题", "情况", "方法", "一下", "哪些", "哪些",
}

# 泛标题正则：纯编号标题（考点12 / 总结&扩展7 / 第N章）在 query 有具体英文术语时降权
_GENERIC_TITLE_RE = re.compile(r"^(考点|总结\s*&?\s*扩展|第\s*\d+\s*[章节讲]?)\s*\d*$")


# 编号短语正则：考点N / 总结&扩展N（同构标题的强区分信号）
_NUMBERED_KW_RE = re.compile(r"(?:考点|总结\s*[\&]?\s*扩展)\s*\d+|(?:19|20)\d{2}")


def _extract_keywords(query: str) -> list[str]:
    """提取中文核心词 + 英文术语 + 编号短语（考点N/年份/科目号），过滤停用词与碎片。"""
    keywords: list[str] = []
    seen: set[str] = set()

    # 1. 中文 2-4 字核心词
    chunks = re.findall(r"[\u4e00-\u9fff]{2,8}", query)
    bad_chars = set("的了是在有和与及或吗呢啊吧我你他她它这那请什怎哪")
    for chunk in chunks:
        for n in (4, 3, 2):
            for i in range(len(chunk) - n + 1):
                kw = chunk[i:i + n]
                if kw in _RERANK_STOPWORDS or kw in seen:
                    continue
                if any(c in bad_chars for c in kw):
                    continue
                seen.add(kw)
                keywords.append(kw)

    # 2. 英文术语（3+ 字母，如 matrix / determinant / integral-calculus）
    for term in re.findall(r"[a-zA-Z][a-zA-Z\-_]{2,}", query):
        t = term.lower()
        if t not in seen:
            seen.add(t)
            keywords.append(term)

    # 3. 编号短语（考点N / 总结&扩展N / 4 位年份）——同构标题的强命中信号
    for m in re.findall(r"(?:考点|总结\s*[\&]?\s*扩展)\s*\d+", query):
        if m not in seen:
            seen.add(m)
            keywords.append(m)
    for m in re.findall(r"(?<!\d)(?:19|20)\d{2}(?!\d)", query):
        if m not in seen:
            seen.add(m)
            keywords.append(m)

    keywords.sort(key=len, reverse=True)
    return keywords[:18]


def _keyword_rerank(query: str, results: list[dict]) -> list[dict]:
    """对检索结果做关键词加权：标题/正文命中 query 核心词的加分上浮。

    权重分级：编号短语（考点N/年份）> 英文术语 > 中文核心词。
    - 编号短语标题命中 +0.20 / 正文 +0.08（精确区分同构标题）
    - 英文术语标题命中 +0.15 / 正文 +0.05（区分度高）
    - 中文核心词标题命中 +0.10 / 正文 +0.03
    - 纯编号标题（考点N/总结N）在 query 有英文关键词时 -0.05（避免泛标题顶高）
    """
    if not results:
        return results
    keywords = _extract_keywords(query)
    if not keywords:
        return results
    has_en_kw = any(re.match(r"[a-z]", kw.lower()) for kw in keywords)
    for r in results:
        guide = (r.get("guide_name", "") or "").lower()
        content_head = (r.get("content", "") or "")[:400].lower()
        bonus = 0.0
        for kw in keywords:
            kw_lower = kw.lower()
            is_numbered = bool(_NUMBERED_KW_RE.fullmatch(kw)) or kw.isdigit()
            is_en = bool(re.match(r"[a-z]", kw_lower))
            if kw_lower in guide:
                bonus += 0.20 if is_numbered else (0.15 if is_en else 0.10)
            elif kw_lower in content_head:
                bonus += 0.08 if is_numbered else (0.05 if is_en else 0.03)
        if has_en_kw and _GENERIC_TITLE_RE.match((r.get("guide_name") or "").strip()):
            bonus -= 0.05
        r["score"] = float(r.get("score", 0)) + bonus
    results.sort(key=lambda x: x.get("score", 0), reverse=True)
    return results


class KnowledgeService:
    """知识库服务：提供检索、管理、预览功能。"""

    def __init__(self, milvus_client: MilvusClient | None = None, db: Any | None = None):
        self._milvus = milvus_client
        self._db = db  # MongoDB database instance

    @property
    def milvus(self) -> MilvusClient | None:
        return self._milvus

    async def _ensure_milvus(self) -> None:
        """懒重连：启动时序导致 Milvus 未就绪时，首次检索前自动补连，避免一次失败永久禁用向量检索。"""
        if self._milvus is not None:
            return
        try:
            from pymilvus import MilvusClient
            from app.core.config import settings as _s

            client = MilvusClient(uri=_s.MILVUS_URI, timeout=max(_s.MILVUS_CONNECT_TIMEOUT_SECONDS, 10))
            cname = getattr(_s, "MILVUS_KNOWLEDGE_COLLECTION", None) or KNOWLEDGE_COLLECTION
            if client.has_collection(cname):
                client.load_collection(cname)
            self._milvus = client
            logger.info("Milvus 懒重连成功: %s collection=%s", _s.MILVUS_URI, cname)
        except Exception as exc:
            logger.warning("Milvus 懒重连失败（继续走 BM25 兜底）: %s", exc)

    @property
    def db(self) -> Any | None:
        if self._db is None:
            try:
                from app.core.mongo_db import _mongo_client
                if _mongo_client is not None:
                    import os
                    db_name = os.getenv("MONGODB_DATABASE", "kaoyan")
                    self._db = _mongo_client[db_name]
            except Exception as e:
                logger.warning(f"获取MongoDB数据库失败: {e}")
        return self._db

    async def search(
        self,
        query: str,
        top_k: int = 5,
        category: str | None = None,
        document_id: str | None = None,
        owner_id: str | None = None,
    ) -> list[dict]:
        """检索知识库，返回匹配的文档片段。

        document_id 非空时，检索限定在该文档内（"去问答大厅提问"的文档级上下文）。
        """
        if not query or not query.strip():
            return []

        query_clean = _sanitize_text(query.strip())
        cache_key = f"{query_clean}:{top_k}:{category or ''}:{document_id or ''}:{owner_id or ''}"

        # 检查缓存
        if cache_key in _search_cache:
            ts, cached = _search_cache[cache_key]
            if (time.time() - ts) > _CACHE_TTL:
                del _search_cache[cache_key]
            else:
                return cached

        results: list[dict] = []

        # 0. 懒重连 Milvus（启动时未就绪也能在首次检索时自动恢复）
        await self._ensure_milvus()

        # B-3: RRF 融合——向量路与 BM25 路并行各取 top_k*2，按 Reciprocal Rank Fusion
        #      合并（score = Σ 1/(RRF_K + rank)），任一路缺席时自动退化为另一路，
        #      避免"向量召回不足才串行补 BM25"导致的边界 case 漏检。
        rrf_k = 60
        vector_rows: list[dict] = []   # B-2: 阈值可配置（SEARCH_MIN_VECTOR_SCORE，默认 0.36）
        bm25_rows: list[dict] = []

        # 1. Milvus 向量检索
        if self._milvus:
            try:
                from openai import AsyncOpenAI
                from app.core.config import settings

                api_key = settings.EMBEDDING_API_KEY or settings.OPENAI_API_KEY
                api_base = settings.EMBEDDING_API_BASE or settings.LLM_API_BASE
                model = settings.EMBEDDING_MODEL or "nomic-ai/nomic-embed-text-v1.5"

                if api_key and api_base:
                    client = AsyncOpenAI(api_key=api_key, base_url=api_base)
                    resp = await client.embeddings.create(
                        model=model, input=query_clean
                    )
                    vector = [float(x) for x in resp.data[0].embedding]

                    filter_expr = "enabled == true"
                    if category:
                        filter_expr += f' and category == "{category}"'
                    if document_id:
                        filter_expr += f' and document_id == "{document_id}"'
                    if owner_id:
                        # 数据隔离：公共资料 + 本人笔记
                        filter_expr += f' and owner_id in ["public", "{owner_id}"]'

                    hits = await _milvus_search(
                        self._milvus, KNOWLEDGE_COLLECTION, vector, top_k * 2, filter_expr
                    )
                    # 过滤低相关结果：只保留真正"参考了"的内容，避免无关文档混入引用
                    for hit in hits:
                        if hit.get("score", 0) < settings.SEARCH_MIN_VECTOR_SCORE:
                            continue
                        vector_rows.append({
                            "source": "milvus",
                            "score": hit.get("score", 0),
                            "document_id": hit.get("document_id", ""),
                            "content": _sanitize_text(hit.get("content", "")),
                            "chunk_id": hit.get("chunk_id", ""),
                            "page": hit.get("page", 0),
                            "guide_name": hit.get("guide_name", ""),
                            "category": hit.get("category", ""),
                        })
            except Exception as e:
                logger.warning(f"Milvus 检索失败: {e}")
                # Milvus 重启/网络波动后单例 client 连接失效且不自动重连：重建客户端，下次检索自动恢复
                try:
                    from pymilvus import MilvusClient
                    from app.core.config import settings as _s
                    self._milvus = MilvusClient(uri=_s.MILVUS_URI, timeout=5)
                    cname = getattr(_s, "MILVUS_COLLECTION", None) or "knowledge_embeddings"
                    if self._milvus.has_collection(cname):
                        self._milvus.load_collection(cname)
                except Exception:
                    self._milvus = None

        # 2. MongoDB BM25 检索（向量路缺席/不足时仍独立召回，交给 RRF 融合）
        if self._db is not None:
            try:
                cursor = self._db.knowledge_documents.find(
                    {
                        "enabled": True,
                        "$text": {"$search": query_clean},
                        **({"category": category} if category else {}),
                        **({"document_id": document_id} if document_id else {}),
                        **({"owner_id": {"$in": ["public", owner_id]}} if owner_id else {}),
                    },
                    {"score": {"$meta": "textScore"}},
                ).sort([("score", {"$meta": "textScore"})]).limit(top_k * 2)
                for doc in await cursor.to_list(length=top_k * 2):
                    bm25_rows.append({
                        "source": "mongodb",
                        "score": doc.get("score", 0),
                        "document_id": doc.get("document_id", ""),
                        "content": _sanitize_text(doc.get("content", "")),
                        "chunk_id": doc.get("chunk_id", ""),
                        "page": doc.get("page", 0),
                        "guide_name": doc.get("guide_name", ""),
                        "category": doc.get("category", ""),
                    })
            except Exception as e:
                logger.warning(f"MongoDB 文本检索失败: {e}")

        # 3. RRF 融合（同一 chunk 被两路召回时累加 RRF 分；content 取向量路的 chunk 级片段）
        rrf_scores: dict[str, float] = {}
        merged: dict[str, dict] = {}
        for lane in (vector_rows, bm25_rows):
            for rank, row in enumerate(lane, start=1):
                key = row.get("chunk_id") or row.get("document_id", "")
                rrf_scores[key] = rrf_scores.get(key, 0.0) + 1.0 / (rrf_k + rank)
                # 向量路 chunk 级 content 优先于 BM25 整文档 content
                if key not in merged or row.get("source") == "milvus":
                    merged[key] = row

        for key in sorted(rrf_scores, key=rrf_scores.get, reverse=True):
            row = merged.get(key, {})
            row = dict(row)
            # score 归一化：RRF 原始值无界（多路累加），压缩到 (0,1] 保持下游 sort/引用兼容
            row["score"] = round(min(1.0, rrf_scores[key] * rrf_k), 4)
            row["rrf_score"] = round(rrf_scores[key], 6)
            results.append(row)

        # 4. 关键词重排：向量召回后，对 query 中的核心词在标题/正文中命中的结果加权，
        #    避免"考点"等泛词把几百个政治"考点N"文档顶到前面、真正相关的数学/专业课文档被淹没。
        results = _keyword_rerank(query_clean, results)

        # 缓存结果
        _search_cache[cache_key] = (time.time(), results)
        return results[:top_k]

    async def list_documents(
        self,
        page: int = 1,
        page_size: int = 20,
        category: str | None = None,
        sub_category: str | None = None,
        keyword: str = "",
        visible_only: bool = False,
        owner_scope: str | None = None,
    ) -> dict:
        """获取知识库文档列表。

        owner_scope=None：不过滤（管理员后台）；"public"：公共资料；
        "user:<uid>"：限定单个用户的笔记；"mixed:<uid>"：公共+该用户笔记。
        visible_only=True 时仅返回普通用户可见（user_visible=True）的文档。
        """
        if self._db is None:
            return {"items": [], "total": 0, "page": page, "page_size": page_size}

        try:
            query: dict[str, Any] = {}
            if visible_only:
                query["user_visible"] = True
            if owner_scope:
                if owner_scope.startswith("user:"):
                    query["owner_id"] = owner_scope.split(":", 1)[1]
                elif owner_scope == "public":
                    query["owner_id"] = "public"
                elif owner_scope.startswith("mixed:"):
                    query["owner_id"] = {"$in": ["public", owner_scope.split(":", 1)[1]]}
            if category:
                categories = [c.strip() for c in category.split(",") if c.strip()]
                if len(categories) > 1:
                    query["category"] = {"$in": categories}
                else:
                    query["category"] = categories[0]
            if sub_category:
                query["sub_category"] = sub_category
            if keyword:
                query["$or"] = [
                    {"guide_name": {"$regex": keyword, "$options": "i"}},
                    {"content": {"$regex": keyword, "$options": "i"}},
                ]

            total = await self._db.knowledge_documents.count_documents(query)
            skip = (page - 1) * page_size
            cursor = self._db.knowledge_documents.find(query).sort("updated_at", -1).skip(skip).limit(page_size)
            items = [await _doc_to_out(doc) for doc in await cursor.to_list(length=page_size)]

            return {"items": items, "total": total, "page": page, "page_size": page_size}
        except Exception as e:
            logger.error(f"获取文档列表失败: {e}")
            return {"items": [], "total": 0, "page": page, "page_size": page_size}

    async def find_by_file_hash(self, file_hash: str, owner_id: str | None = None) -> dict | None:
        """按内容指纹（MD5）查找已入库文档，用于上传去重。

        owner_id 给定时，查重范围为「公共 + 该用户」：同一文件全局只保留一份公共副本，
        用户上传与公共内容相同文件时同样跳过（内容一致无需私有副本）。
        """
        if self._db is None or not file_hash:
            return None
        try:
            where: dict[str, Any] = {"file_hash": file_hash}
            if owner_id:
                where["owner_id"] = {"$in": ["public", owner_id]}
            return await self._db.knowledge_documents.find_one(where)
        except Exception as e:
            logger.error(f"查找文件哈希失败: {e}")
            return None

    async def get_document(self, document_id: str, visible_only: bool = False) -> dict | None:
        """获取单个文档。visible_only=True 时，普通用户不可见（user_visible=False）的文档返回 None。"""
        if self._db is None:
            return None
        try:
            doc = await self._db.knowledge_documents.find_one({"document_id": document_id})
            if not doc:
                return None
            if visible_only and not doc.get("user_visible", True):
                return None
            return await _doc_to_out(doc)
        except Exception as e:
            logger.error(f"获取文档失败: {e}")
            return None

    async def create_document(self, data: dict) -> dict:
        """创建知识库文档。"""
        if self._db is None:
            raise RuntimeError("数据库未连接")
        try:
            import uuid

            doc = {
                "document_id": data.get("document_id", f"doc-{uuid.uuid4().hex[:8]}"),
                "guide_name": data.get("guide_name", ""),
                "category": data.get("category", "general"),
                "sub_category": data.get("sub_category", ""),
                "owner_id": data.get("owner_id", "public"),
                "file_hash": data.get("file_hash", ""),
                "content": _sanitize_text(data.get("content", "")),
                "page": data.get("page", 0),
                "enabled": data.get("enabled", True),
                "user_visible": data.get("user_visible", True),
                "tags": data.get("tags", []),
                "source_file": data.get("source_file", ""),
                "file_path": data.get("file_path", ""),
                "image_count": data.get("image_count", 0),
                "images": data.get("images", []),
                "created_at": datetime.now(timezone.utc),
                "updated_at": datetime.now(timezone.utc),
            }
            await self._db.knowledge_documents.replace_one(
                {"document_id": doc["document_id"]}, doc, upsert=True
            )
            # 新建文档必须同步向量化，否则 Milvus 里没有向量、检索不到
            await self.vectorize_document(doc, doc.get("content", ""))
            _search_cache.clear()
            return await _doc_to_out(doc)
        except Exception as e:
            logger.error(f"创建文档失败: {e}")
            raise

    async def update_document(self, document_id: str, data: dict) -> dict | None:
        """更新知识库文档。"""
        if self._db is None:
            return None
        try:
            update_fields = {
                "guide_name": data.get("guide_name"),
                "category": data.get("category"),
                "sub_category": data.get("sub_category"),
                "content": _sanitize_text(data.get("content", "")),
                "page": data.get("page", 0),
                "enabled": data.get("enabled"),
                "tags": data.get("tags", []),
                "updated_at": datetime.now(timezone.utc),
            }
            result = await self._db.knowledge_documents.update_one(
                {"document_id": document_id}, {"$set": {k: v for k, v in update_fields.items() if v is not None}}
            )
            if result.modified_count > 0:
                # 内容变更后必须重建向量：先删 Milvus 旧 chunk，再按新 content 向量化
                new_content = data.get("content")
                if new_content is not None:
                    await _milvus_delete_sync(settings.MILVUS_URI, KNOWLEDGE_COLLECTION, document_id)
                    doc = await self._db.knowledge_documents.find_one({"document_id": document_id})
                    if doc:
                        await self.vectorize_document(doc, doc.get("content", ""))
                _search_cache.clear()
                return await self.get_document(document_id)
            return None
        except Exception as e:
            logger.error(f"更新文档失败: {e}")
            return None

    async def delete_document(self, document_id: str) -> bool:
        """删除知识库文档（同步清理 Milvus 向量，避免幽灵命中）。"""
        if self._db is None:
            return False
        try:
            result = await self._db.knowledge_documents.delete_one({"document_id": document_id})
            if result.deleted_count > 0:
                await _milvus_delete_sync(settings.MILVUS_URI, KNOWLEDGE_COLLECTION, document_id)
                _search_cache.clear()
            return result.deleted_count > 0
        except Exception as e:
            logger.error(f"删除文档失败: {e}")
            return False

    async def toggle_document(self, document_id: str) -> dict | None:
        """切换文档启用状态（同步 Milvus 向量 enabled，保证检索过滤一致）。"""
        if self._db is None:
            return None
        try:
            doc = await self._db.knowledge_documents.find_one({"document_id": document_id})
            if not doc:
                return None
            new_enabled = not doc.get("enabled", True)
            await self._db.knowledge_documents.update_one(
                {"document_id": document_id},
                {"$set": {"enabled": new_enabled, "updated_at": datetime.now(timezone.utc)}},
            )
            await _milvus_patch_doc_sync(
                settings.MILVUS_URI, KNOWLEDGE_COLLECTION, document_id,
                {"enabled": new_enabled},
            )
            _search_cache.clear()
            return await self.get_document(document_id)
        except Exception as e:
            logger.error(f"切换文档状态失败: {e}")
            return None

    async def batch_delete_documents(self, document_ids: list[str]) -> int:
        """批量删除文档（同步清理 Milvus 向量）。"""
        if self._db is None:
            return 0
        try:
            result = await self._db.knowledge_documents.delete_many(
                {"document_id": {"$in": document_ids}}
            )
            if result.deleted_count > 0:
                await _milvus_batch_delete_sync(settings.MILVUS_URI, KNOWLEDGE_COLLECTION, document_ids)
                _search_cache.clear()
            return result.deleted_count
        except Exception as e:
            logger.error(f"批量删除文档失败: {e}")
            return 0

    async def batch_toggle_documents(self, document_ids: list[str], enabled: bool) -> int:
        """批量启用/禁用文档（同步 Milvus 向量 enabled）。"""
        if self._db is None:
            return 0
        try:
            result = await self._db.knowledge_documents.update_many(
                {"document_id": {"$in": document_ids}},
                {"$set": {"enabled": enabled, "updated_at": datetime.now(timezone.utc)}},
            )
            if result.modified_count > 0:
                await _milvus_batch_patch_sync(
                    settings.MILVUS_URI, KNOWLEDGE_COLLECTION, document_ids,
                    {"enabled": enabled},
                )
                _search_cache.clear()
            return result.modified_count
        except Exception as e:
            logger.error(f"批量更新文档状态失败: {e}")
            return 0

    async def batch_category_documents(
        self, document_ids: list[str], category: str, sub_category: str
    ) -> int:
        """批量修改文档分类（一级 + 二级，同步 Milvus 向量 category）。"""
        if self._db is None:
            return 0
        try:
            result = await self._db.knowledge_documents.update_many(
                {"document_id": {"$in": document_ids}},
                {
                    "$set": {
                        "category": category,
                        "sub_category": sub_category,
                        "updated_at": datetime.now(timezone.utc),
                    }
                },
            )
            if result.modified_count > 0:
                await _milvus_batch_patch_sync(
                    settings.MILVUS_URI, KNOWLEDGE_COLLECTION, document_ids,
                    {"category": category},
                )
                _search_cache.clear()
            return result.modified_count
        except Exception as e:
            logger.error(f"批量修改分类失败: {e}")
            return 0

    async def get_preview(self, document_id: str, visible_only: bool = False) -> dict | None:
        """获取文档预览（前 2000 字）。"""
        doc = await self.get_document(document_id, visible_only=visible_only)
        if not doc:
            return None
        content = doc.get("content", "")
        return {
            **doc,
            "preview_content": content[:2000] + ("..." if len(content) > 2000 else ""),
            "full_content_length": len(content),
        }

    async def get_statistics(self) -> dict:
        """获取知识库统计信息。"""
        if self._db is None:
            return {"total": 0, "enabled": 0, "categories": {}}
        try:
            total = await self._db.knowledge_documents.count_documents({})
            enabled = await self._db.knowledge_documents.count_documents({"enabled": True})
            categories = await self._db.knowledge_documents.aggregate([
                {"$group": {"_id": "$category", "count": {"$sum": 1}}},
                {"$project": {"category": "$_id", "count": 1, "_id": 0}},
            ]).to_list(length=100)
            return {
                "total": total,
                "enabled": enabled,
                "disabled": total - enabled,
                "categories": {c["category"]: c["count"] for c in categories},
            }
        except Exception as e:
            logger.error(f"获取统计信息失败: {e}")
            return {"total": 0, "enabled": 0, "categories": {}}

    async def vectorize_document(self, doc: dict, content: str) -> None:
        """将文档内容向量化并写入 Milvus。静默降级：失败不抛异常。"""
        if not content or not content.strip():
            return
        import uuid
        # 分块：按页面分隔符切块，页内 500 字滑动窗口（步长 400，overlap 100），
        # 上限 60 块（B-1：原 20 块会把长文档尾部考点截断丢弃）
        page_parts = re.split(r"--- 第\d+页 ---", content)
        chunks = []
        window, step = 500, 400
        for part in page_parts:
            part = part.strip()
            if not part:
                continue
            if len(part) <= window:
                chunks.append(part)
            else:
                i = 0
                while i < len(part):
                    seg = part[i:i + window].strip()
                    if seg:
                        chunks.append(seg)
                    if len(part) - i <= window:
                        break
                    i += step
        if not chunks:
            chunks = [content[:500].strip()]
        if not chunks:
            return
        chunks = chunks[:60]  # B-1：上限 20 → 60，长文档完整覆盖
        try:
            from openai import AsyncOpenAI
            from app.core.config import settings
            api_key = settings.EMBEDDING_API_KEY or settings.OPENAI_API_KEY
            api_base = settings.EMBEDDING_API_BASE or settings.LLM_API_BASE
            model = settings.EMBEDDING_MODEL or "nomic-ai/nomic-embed-text-v1.5"
            if not (api_key and api_base):
                logger.warning("向量化跳过：未配置 EMBEDDING_API_KEY/BASE")
                return
            emb_client = AsyncOpenAI(api_key=api_key, base_url=api_base)
            vectors = []
            for chunk in chunks:
                resp = await asyncio.wait_for(
                    emb_client.embeddings.create(model=model, input=chunk), timeout=10
                )
                vectors.append([float(x) for x in resp.data[0].embedding])
            if not vectors:
                return
            dim = len(vectors[0])

            # 连接 Milvus 并写入（在线程中执行避免阻塞事件循环，设 15s 超时）
            await asyncio.wait_for(
                _milvus_write_sync(settings.MILVUS_URI, KNOWLEDGE_COLLECTION, dim, doc, chunks, vectors),
                timeout=15,
            )
        except Exception as e:
            logger.warning(f"向量化失败（不影响入库）: {e}")


async def _milvus_write_sync(uri, collection, dim, doc, chunks, vectors):
    """在独立线程中执行同步 Milvus 操作，避免阻塞事件循环。"""
    import asyncio
    from pymilvus import MilvusClient, CollectionSchema, FieldSchema, DataType

    def _work():
        import uuid
        mclient = MilvusClient(uri=uri, timeout=5)
        if not mclient.has_collection(collection):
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
            mclient.create_collection(collection, schema=schema)
            # pymilvus 3.x：create_index 需 IndexParams 对象（dict 已弃用）
            from pymilvus.milvus_client.index import IndexParams

            index_params = IndexParams()
            index_params.add_index(field_name="dense_vector", index_type="FLAT", metric_type="COSINE")
            mclient.create_index(collection, index_params)
            mclient.load_collection(collection)
            logger.info(f"Milvus 集合 {collection} 已创建并加载, dim={dim}")
        rows = []
        # 确定性 chunk_id（doc_id + 块序号）：重向量化幂等，重跑不会产生重复行
        doc_id = str(doc.get("document_id", "") or "unknown")
        owner_id = str(doc.get("owner_id", "") or "public")[:64]
        for idx, (chunk, vec) in enumerate(zip(chunks, vectors)):
            rows.append({
                "chunk_id": f"{doc_id}-c{idx}",
                "document_id": doc_id,
                "dense_vector": vec,
                "content": chunk[:4000],
                "page": doc.get("page", 0),
                "guide_name": (doc.get("guide_name", "") or "")[:512],
                "category": (doc.get("category", "") or "")[:128],
                "owner_id": owner_id,
                "enabled": True,
            })
        if rows:
            # upsert：同 chunk_id 覆盖写，保证重复向量化的幂等性
            mclient.upsert(collection_name=collection, data=rows)
            mclient.flush(collection)
            logger.info(f"向量化完成: {doc.get('guide_name', '')} 共 {len(rows)} 块")

    await asyncio.to_thread(_work)


async def _milvus_batch_delete_sync(uri: str, collection: str, document_ids: list[str]) -> None:
    """按 document_id 列表批量删除 Milvus 向量（单连接单 flush）。

    旧实现逐篇新建连接串行删除，勾选 N 篇要 N 次连接+flush，是后台批量
    操作卡顿的主因；改为一次 in 过滤删除。
    """
    import asyncio
    import json as _json

    if not document_ids:
        return

    def _work():
        try:
            from pymilvus import MilvusClient
            mclient = MilvusClient(uri=uri, timeout=15)
            if not mclient.has_collection(collection):
                return
            ids_literal = _json.dumps(document_ids)
            mclient.delete(collection_name=collection, filter=f"document_id in {ids_literal}")
            mclient.flush(collection)
        except Exception as e:
            logger.warning(f"Milvus 批量删除向量失败: {e}")

    await asyncio.to_thread(_work)


async def _milvus_batch_patch_sync(
    uri: str, collection: str, document_ids: list[str], fields: dict
) -> None:
    """批量同步 Milvus 行字段（enabled/category 等），单连接单 flush。

    query 拉取行时必须带全字段（含 owner_id），upsert 按 PK 覆盖整行，
    漏拉字段会导致该字段被清空（历史上曾因此丢过 owner_id）。
    """
    import asyncio
    import json as _json

    if not document_ids:
        return

    OUTPUT_FIELDS = [
        "chunk_id", "document_id", "dense_vector", "content", "page",
        "guide_name", "category", "owner_id", "enabled",
    ]

    def _work():
        try:
            from pymilvus import MilvusClient
            mclient = MilvusClient(uri=uri, timeout=15)
            if not mclient.has_collection(collection):
                return
            ids_literal = _json.dumps(document_ids)
            rows = mclient.query(
                collection,
                filter=f"document_id in {ids_literal}",
                output_fields=OUTPUT_FIELDS,
                limit=16384,
            )
            if not rows:
                logger.info(f"Milvus 批量字段同步跳过: {len(document_ids)} 篇均无向量")
                return
            for row in rows:
                row.update(fields)
                if hasattr(row.get("dense_vector"), "tolist"):
                    row["dense_vector"] = row["dense_vector"].tolist()
            up = mclient.upsert(collection_name=collection, data=rows)
            mclient.flush(collection)
            logger.info(f"Milvus 批量字段同步: {len(document_ids)} 篇 / {len(rows)} 行 ret={up}")
        except Exception as e:
            logger.warning(f"Milvus 批量字段同步失败: {e}")

    await asyncio.to_thread(_work)


async def _milvus_delete_sync(uri: str, collection: str, document_id: str) -> None:
    """按 document_id 删除 Milvus 中的全部 chunk（独立线程，失败仅告警）。"""
    import asyncio

    await _milvus_batch_delete_sync(uri, collection, [document_id])


async def _milvus_patch_doc_sync(uri: str, collection: str, document_id: str, fields: dict) -> None:
    """按 document_id 更新 Milvus 中该文档全部 chunk 的指定字段（独立线程，失败仅告警）。

    用于启禁用（enabled）、改分类（category）等与 Mongo 的一致性同步。
    """
    import asyncio

    await _milvus_batch_patch_sync(uri, collection, [document_id], fields)


async def _milvus_search(
    client: MilvusClient,
    collection_name: str,
    vector: list[float],
    limit: int,
    filter_expr: str = "",
) -> list[dict]:
    """执行 Milvus 向量检索（pymilvus 3.x search 为同步调用）。"""
    try:
        results = client.search(
            collection_name=collection_name,
            data=[vector],
            anns_field="dense_vector",
            limit=limit,
            filter=filter_expr,
            output_fields=["document_id", "content", "chunk_id", "page", "guide_name", "category"],
            search_params={"metric_type": "COSINE", "params": {"radius": 0.3}},
        )
        items = []
        for hits in results:
            for hit in hits:
                entity = hit.get("entity", {})
                items.append({
                    "score": hit.get("distance", 0),
                    **entity,
                })
        return items
    except Exception as e:
        logger.warning(f"Milvus 搜索失败: {e}")
        return []


async def _doc_to_out(doc: dict) -> dict:
    """文档转输出格式。"""
    if not doc:
        return {}
    return {
        "document_id": doc.get("document_id", ""),
        "guide_name": doc.get("guide_name", ""),
        "category": doc.get("category", "general"),
        "sub_category": doc.get("sub_category", ""),
        "owner_id": doc.get("owner_id", "public"),
        "content": doc.get("content", ""),
        "page": doc.get("page", 0),
        "enabled": doc.get("enabled", True),
        "user_visible": doc.get("user_visible", True),
        "tags": doc.get("tags", []),
        "source_file": doc.get("source_file", ""),
        "created_at": doc.get("created_at", "").isoformat() if doc.get("created_at") else None,
        "updated_at": doc.get("updated_at", "").isoformat() if doc.get("updated_at") else None,
    }


# 全局实例（延迟初始化）
_instance: Optional[KnowledgeService] = None


def get_knowledge_service() -> KnowledgeService:
    """获取知识库服务实例。单例，注入 MongoDB + Milvus 客户端（Milvus 不可用时回退 BM25）。"""
    global _instance
    if _instance is None:
        from motor.motor_asyncio import AsyncIOMotorClient
        from app.core.config import settings
        client = AsyncIOMotorClient(settings.MONGODB_URI)
        db = client[settings.MONGODB_DATABASE]
        milvus = None
        try:
            from pymilvus import MilvusClient
            milvus = MilvusClient(uri=settings.MILVUS_URI, timeout=5)
            collection_name = getattr(settings, "MILVUS_COLLECTION", None) or "knowledge_embeddings"
            if milvus.has_collection(collection_name):
                milvus.load_collection(collection_name)
        except Exception as exc:
            logger.warning("Milvus 客户端初始化失败，将回退 BM25 检索: %s", exc)
        _instance = KnowledgeService(db=db, milvus_client=milvus)
    return _instance
