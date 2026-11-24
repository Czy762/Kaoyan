"""考研知识库检索适配器：把通用知识库检索结果映射为 Agent 证据。

复用 KnowledgeService（Milvus 向量检索 + MongoDB BM25 兜底），
检索目标为知识库 knowledge_embeddings / knowledge_documents，
与膳食时代的菜谱检索完全解耦。
"""
from __future__ import annotations

import logging
from typing import Any

logger = logging.getLogger(__name__)


class KnowledgeRetrievalAdapter:
    """实现 agents.ports.RetrievalPort，输出 Evidence 兼容字典列表。"""

    def __init__(self, knowledge_service: Any | None = None, *, top_k: int = 6) -> None:
        if knowledge_service is None:
            from ..services.knowledge_service import get_knowledge_service

            knowledge_service = get_knowledge_service()
        self._service = knowledge_service
        self._top_k = top_k

    async def retrieve(
        self, *, query: str, limit: int | None = None, document_id: str | None = None,
        category: str | None = None, owner_id: str | None = None
    ) -> list[dict]:
        top_k = limit or self._top_k
        try:
            hits = await self._service.search(
                query=query, top_k=top_k, category=category,
                document_id=document_id, owner_id=owner_id,
            )
        except Exception as exc:
            logger.warning("知识库检索失败: %s", exc)
            return []

        evidence: list[dict] = []
        for hit in hits:
            evidence.append({
                "evidence_id": hit.get("chunk_id") or hit.get("document_id") or "",
                "title": hit.get("guide_name", "") or "",
                "snippet": (hit.get("content", "") or "")[:1500],
                "source_ref": hit.get("document_id", "") or "",
                "score": float(hit.get("score", 0) or 0),
                "category": hit.get("category", "") or "",
                "page": int(hit.get("page", 0) or 0),
            })
        return evidence
