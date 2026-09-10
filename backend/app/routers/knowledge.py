"""知识库 API 路由：检索、管理、预览、文件上传。"""
from __future__ import annotations

import os
from typing import Optional
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Query, Request, UploadFile, File
from fastapi.responses import FileResponse
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from pydantic import BaseModel, Field

from ..core.mongo_db import get_mongo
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
    content: str = Field(..., min_length=10)
    page: int = Field(0, ge=0)
    tags: list[str] = Field(default_factory=list)
    source_file: str = Field("", max_length=500)
    enabled: bool = True


class DocumentUpdate(BaseModel):
    """更新知识库文档请求。"""
    guide_name: Optional[str] = Field(None, max_length=200)
    category: Optional[str] = Field(None, max_length=50)
    content: Optional[str] = Field(None, min_length=10)
    page: Optional[int] = Field(None, ge=0)
    tags: Optional[list[str]] = None
    enabled: Optional[bool] = None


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
    """检索知识库。"""
    try:
        service = get_knowledge_service()
        results = await service.search(query=query, top_k=top_k, category=category)
        return {"query": query, "top_k": top_k, "category": category, "results": results, "total": len(results)}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"检索失败: {e}")


@router.get("/documents")
async def list_documents(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    category: Optional[str] = Query(None),
    keyword: str = Query(""),
    _user: dict = Depends(get_current_user),
):
    """获取知识库文档列表。"""
    try:
        service = get_knowledge_service()
        result = await service.list_documents(page=page, page_size=page_size, category=category, keyword=keyword)
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取列表失败: {e}")


@router.get("/documents/{document_id}")
async def get_document(
    document_id: str,
    _user: dict = Depends(get_current_user),
):
    """获取单个知识库文档。"""
    try:
        service = get_knowledge_service()
        doc = await service.get_document(document_id)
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


@router.get("/documents/{document_id}/preview")
async def preview_document(
    document_id: str,
    _user: dict = Depends(get_current_user),
):
    """获取文档预览。"""
    try:
        service = get_knowledge_service()
        doc = await service.get_preview(document_id)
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


@router.get("/categories")
async def get_categories(
    _user: dict = Depends(get_current_user),
):
    """获取所有分类：预设考研科目 + 已入库文档的分类。"""
    try:
        service = get_knowledge_service()
        preset = list(settings.KNOWLEDGE_CATEGORIES)
        existing: list[str] = []
        if service._db is not None:
            existing = await service._db.knowledge_documents.distinct("category")
        merged = list(dict.fromkeys(preset + sorted(existing)))
        return {"categories": merged}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取分类失败: {e}")


@router.post("/upload")
async def upload_document(
    file: UploadFile = File(...),
    category: str = Query("general"),
    _admin: dict = Depends(require_admin),
):
    """上传文件到知识库。"""
    try:
        # 保存上传文件
        file_ext = Path(file.filename).suffix.lower()
        if file_ext not in ['.pdf', '.docx', '.doc', '.txt', '.md', '.markdown']:
            raise HTTPException(status_code=400, detail="不支持的文件格式")

        # 生成唯一文件名
        import uuid
        unique_name = f"{uuid.uuid4().hex[:8]}{file_ext}"
        file_path = UPLOAD_DIR / unique_name

        # 写入文件（先读入内存做大小校验）
        content = await file.read()
        _validate_upload_size(content)
        with open(file_path, "wb") as f:
            f.write(content)

        # 导入到知识库（display_name 使用用户原始文件名，保证知识库展示可读名称）
        service = get_knowledge_service()
        ingestor = KnowledgeIngestor(service)
        result = await ingestor.ingest_file(
            file_path, category, display_name=Path(file.filename).stem
        )

        return {
            "ok": True,
            "document": result,
            "message": f"文件 {file.filename} 导入成功"
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"导入失败: {e}")


@router.post("/upload-batch")
async def upload_batch(
    files: list[UploadFile] = File(...),
    category: str = Query("general"),
    _admin: dict = Depends(require_admin),
):
    """批量上传文件到知识库。"""
    try:
        results = []
        success_count = 0
        failed_count = 0

        for file in files:
            file_ext = Path(file.filename).suffix.lower()
            if file_ext not in ['.pdf', '.docx', '.doc', '.txt', '.md', '.markdown']:
                results.append({"file": file.filename, "status": "failed", "error": "不支持的文件格式"})
                failed_count += 1
                continue

            try:
                # 保存文件（含大小校验）
                import uuid
                unique_name = f"{uuid.uuid4().hex[:8]}{file_ext}"
                file_path = UPLOAD_DIR / unique_name

                content = await file.read()
                _validate_upload_size(content)
                with open(file_path, "wb") as f:
                    f.write(content)

                # 导入（display_name 使用用户原始文件名）
                service = get_knowledge_service()
                ingestor = KnowledgeIngestor(service)
                result = await ingestor.ingest_file(
                    file_path, category, display_name=Path(file.filename).stem
                )
                results.append({"file": file.filename, "status": "success", **result})
                success_count += 1
            except HTTPException as e:
                results.append({"file": file.filename, "status": "failed", "error": e.detail})
                failed_count += 1
            except Exception as e:
                results.append({"file": file.filename, "status": "failed", "error": str(e)})
                failed_count += 1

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
    document_id: str,
    _user: dict = Depends(get_current_user_flexible),
):
    """返回通用文件预览信息：前端按 preview_strategy 渲染（iframe/text/download）。"""
    try:
        service = get_knowledge_service()
        doc = await service.get_document(document_id)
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
    document_id: str,
    _user: dict = Depends(get_current_user_flexible),
):
    """【兼容别名】旧前端调用，内部转发到 file-preview。"""
    return await file_preview(document_id, _user)


@router.get("/documents/{document_id}/download")
async def download_document(
    document_id: str,
    _user: dict = Depends(get_current_user_flexible),
):
    """下载知识库源文件。普通用户（仅查看权限）可调用，返回原始文件流。"""
    try:
        service = get_knowledge_service()
        doc = await service.get_document(document_id)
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
