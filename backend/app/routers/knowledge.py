"""知识库 API 路由：检索、管理、预览、文件上传。"""
from __future__ import annotations

import asyncio
import hashlib
import os
import time
from typing import Optional
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Query, Request, UploadFile, File, Form
from fastapi.responses import FileResponse
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from pydantic import BaseModel, Field

from ..core.mongo_db import get_mongo
from ..routers.runtime_common import utcnow
from ..core.config import settings
from ..core.security import decode_access_token
from ..routers.auth import get_current_user, require_admin
from ..services.knowledge_service import KNOWLEDGE_COLLECTION, get_knowledge_service
from ..services.document_parser import KnowledgeIngestor

router = APIRouter(prefix="/api/knowledge", tags=["知识库"])

_bearer = HTTPBearer(auto_error=False)


async def get_current_user_flexible(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
) -> dict:
    """灵活鉴权：优先 Authorization 头，其次 ?token= 查询参数。

    iframe / window.open 等浏览器原生请求无法携带自定义头，必须支持查询参数。
    """
    token = credentials.credentials if credentials else request.query_params.get("token")
    if not token:
        raise HTTPException(status_code=401, detail="未登录")
    try:
        payload = decode_access_token(token)
        return {"user_id": payload.sub, "role": payload.role, "exp": payload.exp}
    except Exception as e:
        raise HTTPException(status_code=401, detail=f"Token无效: {e}")

# 上传目录（复用 settings.UPLOAD_DIR，避免硬编码 /tmp 在 Windows/Docker 不兼容）
UPLOAD_DIR = Path(settings.UPLOAD_DIR) / "knowledge"
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)


SUPPORTED_KNOWLEDGE_EXTS = {".pdf", ".docx", ".doc", ".txt", ".md", ".markdown"}


async def _quality_check_after_upload(document_id: str) -> None:
    """上传入库后自动质检（P3）：报告落 kb_quality_reports，问题写审计日志。"""
    import logging as _logging

    _logger = _logging.getLogger(__name__)
    try:
        from ..services.kb_quality import inspect_and_record

        mongo = await get_mongo().__anext__()
        doc = await mongo.knowledge_documents.find_one({"document_id": document_id})
        if not doc:
            return
        from pymilvus import MilvusClient
        from ..core.config import settings as _settings

        mc = MilvusClient(uri=_settings.MILVUS_URI, timeout=15)
        report = await inspect_and_record(mongo, doc, mc=mc)
        if report.get("level") not in ("clean", "info"):
            audit_coll = mongo["audit_logs"] if hasattr(mongo, "__getitem__") else mongo.audit_logs
            await audit_coll.insert_one({
                "id": f"{utcnow().strftime('%Y%m%d%H%M%S')}-qcheck",
                "actor_id": "system",
                "level": report["level"],
                "category": "kb_quality",
                "message": f"[知识库质检] 新入库《{report.get('guide_name', '')}》{report['level']}",
                "detail": json_dumps([c.get("detail") for c in report.get("checks", [])]),
                "created_at": utcnow(),
            })
        _logger.info("上传后质检完成: %s level=%s", document_id, report.get("level"))
    except Exception as exc:
        _logger.warning("上传后质检失败 (%s): %s", document_id, exc)


def json_dumps(data) -> str:
    import json as _json
    return _json.dumps(data, ensure_ascii=False, default=str)[:1500]


async def _ingest_uploaded_file(file: UploadFile, category: str, sub_category: str = "", owner_id: str = "public") -> dict:
    """处理单个知识库上传文件：校验 → 保存 → 解析入库。

    异常不抛出，统一以 dict 返回（批量场景需要逐文件隔离）。
    """
    import uuid
    started = time.perf_counter()
    try:
        file_ext = Path(file.filename).suffix.lower()
        if file_ext not in SUPPORTED_KNOWLEDGE_EXTS:
            return {"file": file.filename, "status": "failed", "error": "不支持的文件格式"}
        # 只读入上限 + 1 字节即可判断超限，避免大文件整包读入内存
        content = await file.read(settings.UPLOAD_MAX_BYTES + 1)
        _validate_upload_size(content)
        file_hash = hashlib.md5(content).hexdigest()
        service = get_knowledge_service()
        # 内容指纹去重：公共库或本人已有同一文件则跳过（不同用户上传相同文件各存一份，
        # 但若公共库已有同内容文件则无需私有副本）
        existing = await service.find_by_file_hash(file_hash, owner_id=owner_id)
        if existing:
            return {
                "file": file.filename,
                "status": "duplicate",
                "document_id": existing.get("document_id"),
                "guide_name": existing.get("guide_name"),
                "message": "文件内容已存在于知识库，已跳过",
            }
        unique_name = f"{uuid.uuid4().hex[:8]}{file_ext}"
        file_path = UPLOAD_DIR / unique_name
        with open(file_path, "wb") as f:
            f.write(content)
        ingestor = KnowledgeIngestor(service)
        result = await ingestor.ingest_file(
            file_path, category, display_name=Path(file.filename).stem,
            sub_category=sub_category, file_hash=file_hash, owner_id=owner_id
        )
        return {
            "file": file.filename,
            "status": "success",
            "elapsed_ms": int((time.perf_counter() - started) * 1000),
            **result,
        }
    except HTTPException as e:
        return {"file": file.filename, "status": "failed", "error": e.detail}
    except Exception as e:
        return {"file": file.filename, "status": "failed", "error": str(e)}
    finally:
        await file.close()


def _validate_upload_size(content: bytes) -> None:
    """统一校验上传文件大小，超限报 413。"""
    if len(content) > settings.UPLOAD_MAX_BYTES:
        limit_mb = settings.UPLOAD_MAX_BYTES // 1024 // 1024
        raise HTTPException(
            status_code=413,
            detail=f"文件超过大小限制({limit_mb}MB)",
        )


# 文件后缀 -> 预览策略：iframe 直接渲染 / text 前端转码渲染 / download 仅下载
PREVIEW_STRATEGIES: dict[str, str] = {
    ".pdf": "iframe",
    ".txt": "text", ".md": "text", ".markdown": "text",
    ".docx": "download", ".doc": "download",
}


class DocumentCreate(BaseModel):
    """创建知识库文档请求（保留兼容，但推荐使用文件上传）。"""
    guide_name: str = Field(..., min_length=1, max_length=200)
    category: str = Field("general", max_length=50)
    sub_category: str = Field("", max_length=50)
    content: str = Field(..., min_length=10)
    page: int = Field(0, ge=0)
    tags: list[str] = Field(default_factory=list)
    source_file: str = Field("", max_length=500)
    enabled: bool = True


class DocumentUpdate(BaseModel):
    """更新知识库文档请求。"""
    guide_name: Optional[str] = Field(None, max_length=200)
    category: Optional[str] = Field(None, max_length=50)
    sub_category: Optional[str] = Field(None, max_length=50)
    content: Optional[str] = Field(None, min_length=10)
    page: Optional[int] = Field(None, ge=0)
    tags: Optional[list[str]] = None
    enabled: Optional[bool] = None


class DocumentIdsRequest(BaseModel):
    """批量操作：文档 ID 列表。"""
    document_ids: list[str] = Field(..., min_length=1, max_length=500)


class BatchToggleRequest(BaseModel):
    """批量启用/禁用请求。"""
    document_ids: list[str] = Field(..., min_length=1, max_length=500)
    enabled: bool


class BatchCategoryRequest(BaseModel):
    """批量修改分类请求（支持二级分类）。"""
    document_ids: list[str] = Field(..., min_length=1, max_length=500)
    category: str = Field(..., max_length=50)
    sub_category: str = Field("", max_length=50)


class SearchRequest(BaseModel):
    """知识检索请求。"""
    query: str = Field(..., min_length=1, max_length=200)
    top_k: int = Field(5, ge=1, le=20)
    category: Optional[str] = None


@router.get("/search")
async def search_knowledge(
    query: str = Query(..., min_length=1, max_length=200),
    top_k: int = Query(5, ge=1, le=20),
    category: Optional[str] = Query(None),
    current_user: dict = Depends(get_current_user),
):
    """检索知识库（公共资料 + 本人笔记）。"""
    try:
        service = get_knowledge_service()
        owner_id = current_user.get("user_id", "")
        results = await service.search(query=query, top_k=top_k, category=category, owner_id=owner_id)
        return {"query": query, "top_k": top_k, "category": category, "results": results, "total": len(results)}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"检索失败: {e}")


@router.get("/documents")
async def list_documents(
    request: Request,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    category: Optional[str] = Query(None),
    sub_category: Optional[str] = Query(None),
    keyword: str = Query(""),
    scope: str = Query("", description="public=公共资料; mine=我的笔记; 空=默认(管理员全量/学生混合)"),
    _user: dict = Depends(get_current_user),
):
    """获取知识库文档列表。scope 支持前台「公共资料 / 我的笔记」两个标签页。"""
    try:
        service = get_knowledge_service()
        uid = _user.get("user_id", "")
        is_admin = _user.get("role") == "admin"
        visible_only = not is_admin
        if scope == "public":
            owner_scope = "public"
            visible_only = False if is_admin else visible_only
        elif scope == "mine":
            owner_scope = f"user:{uid}"
            visible_only = False
        else:
            owner_scope = None if is_admin else f"mixed:{uid}"
        result = await service.list_documents(
            page=page, page_size=page_size, category=category,
            sub_category=sub_category, keyword=keyword,
            visible_only=visible_only, owner_scope=owner_scope,
        )
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取列表失败: {e}")


@router.get("/documents/{document_id}")
async def get_document(
    request: Request,
    document_id: str,
    _user: dict = Depends(get_current_user),
):
    """获取单个知识库文档。数据隔离：仅公共资料与本人笔记可读。"""
    try:
        await _ensure_readable(request, document_id, _user)
        service = get_knowledge_service()
        doc = await service.get_document(document_id, visible_only=_user.get("role") != "admin")
        if not doc:
            raise HTTPException(status_code=404, detail="文档不存在")
        return doc
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取文档失败: {e}")


@router.post("/documents")
async def create_document(
    body: DocumentCreate,
    _admin: dict = Depends(require_admin),
):
    """创建知识库文档。"""
    try:
        service = get_knowledge_service()
        doc = await service.create_document(body.model_dump())
        return {"ok": True, "document": doc}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"创建文档失败: {e}")


@router.put("/documents/{document_id}")
async def update_document(
    document_id: str,
    body: DocumentUpdate,
    _admin: dict = Depends(require_admin),
):
    """更新知识库文档。"""
    try:
        service = get_knowledge_service()
        doc = await service.update_document(document_id, body.model_dump(exclude_unset=True))
        if not doc:
            raise HTTPException(status_code=404, detail="文档不存在")
        return {"ok": True, "document": doc}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"更新文档失败: {e}")


@router.delete("/documents/{document_id}")
async def delete_document(
    document_id: str,
    _admin: dict = Depends(require_admin),
):
    """删除知识库文档。"""
    try:
        service = get_knowledge_service()
        ok = await service.delete_document(document_id)
        if not ok:
            raise HTTPException(status_code=404, detail="文档不存在")
        return {"ok": True}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"删除文档失败: {e}")


@router.post("/documents/{document_id}/toggle")
async def toggle_document(
    document_id: str,
    _admin: dict = Depends(require_admin),
):
    """切换文档启用/禁用状态。"""
    try:
        service = get_knowledge_service()
        doc = await service.toggle_document(document_id)
        if not doc:
            raise HTTPException(status_code=404, detail="文档不存在")
        return {"ok": True, "document": doc}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"切换状态失败: {e}")

@router.delete("/notes/{document_id}")
async def delete_own_note(
    document_id: str,
    current_user: dict = Depends(get_current_user),
):
    """学生删除「我的笔记」（仅限 owner 本人；公共资料走管理员删除端点）。"""
    try:
        service = get_knowledge_service()
        doc = await service.get_document(document_id)
        if not doc:
            raise HTTPException(status_code=404, detail="笔记不存在")
        if doc.get("owner_id") != current_user.get("user_id", ""):
            raise HTTPException(status_code=403, detail="只能删除自己的笔记")
        ok = await service.delete_document(document_id)
        return {"ok": bool(ok)}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"删除失败: {e}")


@router.post("/documents/batch-delete")
async def batch_delete_documents(
    body: DocumentIdsRequest,
    _admin: dict = Depends(require_admin),
):
    """批量删除知识库文档。"""
    try:
        service = get_knowledge_service()
        deleted = await service.batch_delete_documents(body.document_ids)
        return {"ok": True, "deleted": deleted}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"批量删除失败: {e}")


@router.post("/documents/batch-toggle")
async def batch_toggle_documents(
    body: BatchToggleRequest,
    _admin: dict = Depends(require_admin),
):
    """批量启用/禁用知识库文档。"""
    try:
        service = get_knowledge_service()
        updated = await service.batch_toggle_documents(body.document_ids, body.enabled)
        return {"ok": True, "updated": updated}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"批量更新状态失败: {e}")


@router.post("/documents/batch-category")
async def batch_category_documents(
    body: BatchCategoryRequest,
    _admin: dict = Depends(require_admin),
):
    """批量修改文档分类（一级 + 二级）。"""
    try:
        service = get_knowledge_service()
        updated = await service.batch_category_documents(body.document_ids, body.category, body.sub_category)
        return {"ok": True, "updated": updated}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"批量修改分类失败: {e}")



@router.get("/documents/{document_id}/preview")
async def preview_document(
    document_id: str,
    _user: dict = Depends(get_current_user),
):
    """获取文档预览。普通用户无法预览 user_visible=False 的文档（真题）。"""
    try:
        service = get_knowledge_service()
        doc = await service.get_preview(document_id, visible_only=_user.get("role") != "admin")
        if not doc:
            raise HTTPException(status_code=404, detail="文档不存在")
        return doc
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取预览失败: {e}")


@router.get("/statistics")
async def get_statistics(
    _user: dict = Depends(get_current_user),
):
    """获取知识库统计信息。"""
    try:
        service = get_knowledge_service()
        stats = await service.get_statistics()
        return stats
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取统计失败: {e}")


async def _ensure_readable(request: Request, document_id: str, current_user: dict) -> None:
    """读类端点的数据隔离校验：管理员全量可读；其他用户可读「公共资料 + 本人笔记」。"""
    doc = await get_knowledge_service().get_document(document_id)
    if not doc:
        raise HTTPException(status_code=404, detail="文档不存在")
    if current_user.get("role") == "admin":
        return
    if doc.get("owner_id", "public") not in ("public", current_user.get("user_id", "")):
        # 不区分"不存在"与"无权限"，避免枚举攻击
        raise HTTPException(status_code=404, detail="文档不存在")


PRESET_SUB_CATEGORIES: dict[str, list[str]] = {
    "政治": ["马原", "毛概", "史纲", "思修", "时政"],
    "英语": ["词汇", "语法", "阅读", "写作", "真题"],
    "数学": ["高数", "线代", "概率统计"],
    "专业课": [],
    "general": [],
}


@router.get("/categories")
async def get_categories(
    _user: dict = Depends(get_current_user),
):
    """获取所有分类：预设考研科目 + 已入库文档的分类；sub_categories 为一级→二级映射。"""
    try:
        service = get_knowledge_service()
        preset = list(settings.KNOWLEDGE_CATEGORIES)
        existing: list[str] = []
        sub_map: dict[str, list[str]] = {k: list(v) for k, v in PRESET_SUB_CATEGORIES.items()}
        if service._db is not None:
            existing = await service._db.knowledge_documents.distinct("category")
            async for doc in service._db.knowledge_documents.find(
                {"sub_category": {"$nin": ["", None]}}, {"category": 1, "sub_category": 1}
            ):
                cat = doc.get("category") or "general"
                sub = (doc.get("sub_category") or "").strip()
                if sub and sub not in sub_map.setdefault(cat, []):
                    sub_map[cat].append(sub)
        merged = list(dict.fromkeys(preset + sorted(existing)))
        return {"categories": merged, "sub_categories": sub_map}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取分类失败: {e}")


@router.post("/upload")
async def upload_document(
    request: Request,
    file: UploadFile = File(...),
    category: str = Form("general"),
    sub_category: str = Form(""),
    current_user: dict = Depends(get_current_user),
):
    """上传文件到知识库（支持二级分类）。

    注意：category/sub_category 从 multipart 表单读取（前端 FormData 字段），
    不能使用 Query，否则前端提交的分类会被忽略而回退默认 general。
    """
    # 管理员上传 → 公共资料库；学生上传 → 个人笔记（owner 隔离）
    owner_id = "public" if current_user.get("role") == "admin" else current_user.get("user_id", "")
    result = await _ingest_uploaded_file(file, category, sub_category, owner_id=owner_id)
    if result["status"] == "failed":
        raise HTTPException(status_code=400, detail=result["error"])
    # 入库后自动质检（fire-and-forget，不阻塞上传响应；失败静默）
    if result.get("document_id"):
        asyncio.create_task(_quality_check_after_upload(result["document_id"]))
    return {
        "ok": True,
        "document": result,
        "message": f"文件 {file.filename} 导入成功"
    }


@router.post("/upload-batch")
async def upload_batch(
    request: Request,
    files: list[UploadFile] = File(...),
    category: str = Form("general"),
    sub_category: str = Form(""),
    current_user: dict = Depends(get_current_user),
):
    """批量上传文件到知识库（支持二级分类）。"""
    owner_id = "public" if current_user.get("role") == "admin" else current_user.get("user_id", "")
    try:
        semaphore = asyncio.Semaphore(4)

        async def _run(file: UploadFile) -> dict:
            async with semaphore:
                return await _ingest_uploaded_file(file, category, sub_category, owner_id=owner_id)

        results = await asyncio.gather(*(_run(f) for f in files))
        success_count = sum(1 for r in results if r["status"] == "success")
        failed_count = len(results) - success_count
        return {
            "ok": True,
            "total": len(files),
            "success": success_count,
            "failed": failed_count,
            "results": results,
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"批量导入失败: {e}")


@router.post("/ingest-directory")
async def ingest_directory(
    directory: str = Query(..., description="目录路径"),
    category: str = Query("general"),
    _admin: dict = Depends(require_admin),
):
    """批量导入目录下所有支持格式的文件。"""
    try:
        dir_path = Path(directory)
        if not dir_path.exists():
            raise HTTPException(status_code=404, detail=f"目录不存在: {directory}")

        service = get_knowledge_service()
        ingestor = KnowledgeIngestor(service)
        stats = await ingestor.ingest_directory(dir_path, category)

        return {
            "ok": True,
            **stats,
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"目录导入失败: {e}")


@router.get("/documents/{document_id}/file-preview")
async def file_preview(
    request: Request,
    document_id: str,
    _user: dict = Depends(get_current_user_flexible),
):
    """返回通用文件预览信息：前端按 preview_strategy 渲染（iframe/text/download）。数据隔离：公共+本人。"""
    try:
        await _ensure_readable(request, document_id, _user)
        service = get_knowledge_service()
        doc = await service.get_document(document_id, visible_only=_user.get("role") != "admin")
        if not doc:
            raise HTTPException(status_code=404, detail="文档不存在")
        source_file = doc.get("source_file", "")
        if not source_file:
            raise HTTPException(status_code=404, detail="无源文件")
        ext = Path(source_file).suffix.lower()
        strategy = PREVIEW_STRATEGIES.get(ext, "download")
        return {
            "document_id": document_id,
            "guide_name": doc.get("guide_name", ""),
            "source_file": source_file,
            "file_ext": ext,
            "preview_strategy": strategy,
            "file_url": f"/uploads/knowledge/{source_file}",
            "preview_url": f"/api/knowledge/documents/{document_id}/preview",
            "download_url": f"/api/knowledge/documents/{document_id}/download",
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取预览失败: {e}")


@router.get("/documents/{document_id}/pdf-preview")
async def pdf_preview(
    request: Request,
    document_id: str,
    _user: dict = Depends(get_current_user_flexible),
):
    """【兼容别名】旧前端调用，内部转发到 file-preview。"""
    return await file_preview(request, document_id, _user)


@router.get("/documents/{document_id}/download")
async def download_document(
    request: Request,
    document_id: str,
    _user: dict = Depends(get_current_user_flexible),
):
    """下载知识库源文件。数据隔离：仅公共资料与本人笔记可下载。"""
    try:
        await _ensure_readable(request, document_id, _user)
        service = get_knowledge_service()
        doc = await service.get_document(document_id, visible_only=_user.get("role") != "admin")
        if not doc:
            raise HTTPException(status_code=404, detail="文档不存在")
        source_file = doc.get("source_file", "")
        if not source_file:
            raise HTTPException(status_code=404, detail="无源文件")
        file_path = UPLOAD_DIR / source_file
        if not file_path.exists():
            raise HTTPException(status_code=404, detail="源文件已丢失")
        return FileResponse(
            path=str(file_path),
            filename=source_file,
            media_type="application/octet-stream",
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"下载失败: {e}")
