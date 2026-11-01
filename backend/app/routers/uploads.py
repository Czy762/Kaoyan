"""Authenticated multimodal upload and transcription endpoints.

考研主题下仅保留两类能力：
- 题目图片上传（kind=question），供问答大厅引用
- 语音转写（/transcriptions），支持语音提问
"""
from __future__ import annotations

import base64
import logging
from pathlib import Path
from typing import Literal

import httpx
from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile

from ..core.config import settings
from ..multimodal.models import ChatMessage, ContentPart
from .auth import get_current_user
from .runtime_common import mongo_from, new_id, services_from, utcnow

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/uploads", tags=["uploads"])

IMAGE_MIME_TYPES = {"image/jpeg", "image/png", "image/webp"}
AUDIO_MIME_TYPES = {
    "audio/mpeg", "audio/mp3", "audio/wav", "audio/x-wav", "audio/mp4", "audio/m4a", "audio/webm", "audio/ogg"
}


def _dashscope_native_base() -> str:
    """从 OpenAI 兼容 base 推导 DashScope 原生 API 根地址；非 DashScope 返回空串。"""
    base = settings.MULTIMODAL_API_BASE or ""
    if "dashscope" not in base:
        return ""
    return base.split("/compatible-mode")[0].rstrip("/")


async def _dashscope_native_transcribe(data: bytes, fmt: str) -> str:
    """DashScope 原生多模态语音转写（qwen-omni 音频 base64 直传）。"""
    root = _dashscope_native_base()
    if not root or not settings.MULTIMODAL_API_KEY or not settings.MULTIMODAL_MODEL:
        return ""
    b64 = base64.b64encode(data).decode("ascii")
    payload = {
        "model": settings.MULTIMODAL_MODEL,
        "input": {
            "messages": [{
                "role": "user",
                "content": [
                    {"text": "请逐字转写这段音频，只输出转写文字。"},
                    {"audio": f"data:audio/{fmt};base64,{b64}"},
                ],
            }]
        },
    }
    try:
        async with httpx.AsyncClient(timeout=90) as client:
            resp = await client.post(
                f"{root}/api/v1/services/aigc/multimodal-generation/generation",
                json=payload,
                headers={"Authorization": f"Bearer {settings.MULTIMODAL_API_KEY}"},
            )
            resp.raise_for_status()
            out = resp.json().get("output", {}).get("choices", [{}])[0].get("message", {}).get("content") or []
            if isinstance(out, list) and out:
                return str(out[0].get("text", "")).strip()
            return str(out).strip()
    except Exception as exc:
        logger.warning("DashScope native transcription failed: %s", exc)
        return ""


async def _read_limited(file: UploadFile, allowed: set[str]) -> bytes:
    mime = (file.content_type or "").lower()
    if mime not in allowed:
        raise HTTPException(status_code=415, detail="unsupported upload MIME type")
    data = await file.read(settings.UPLOAD_MAX_BYTES + 1)
    if len(data) > settings.UPLOAD_MAX_BYTES:
        raise HTTPException(status_code=413, detail="upload exceeds size limit")
    if not data:
        raise HTTPException(status_code=400, detail="empty upload")
    return data




@router.post("")
async def upload_image(
    request: Request,
    file: UploadFile = File(...),
    kind: Literal["question"] = Form("question"),
    current_user: dict = Depends(get_current_user),
):
    """上传题目图片（考研问答场景），保存图片数据供后续引用。"""
    mongo = mongo_from(request)
    owner_id = current_user["user_id"]
    data = await _read_limited(file, IMAGE_MIME_TYPES)
    path: Path | None = None
    try:
        upload_id = new_id("upload")
        ext = Path(file.filename or "upload.jpg").suffix.lower() or ".jpg"
        # 图片写入 UPLOAD_DIR/images（/uploads 静态目录已挂载），避免大 base64 撑爆 MongoDB 单文档 16MB 上限
        images_dir = Path(settings.UPLOAD_DIR) / "images"
        if not images_dir.exists():
            images_dir.mkdir(parents=True, exist_ok=True)
        path = images_dir / f"{upload_id}{ext}"
        path.write_bytes(data)
        image_url = f"/uploads/images/{path.name}"

        await mongo.uploads.insert_one({
            "id": upload_id, "owner_id": owner_id, "kind": kind,
            "filename": Path(file.filename or "upload").name, "mime_type": file.content_type,
            "size_bytes": len(data), "image_url": image_url,
            "created_at": utcnow(),
        })
        return {
            "id": upload_id, "kind": kind, "image_url": image_url,
            "message": "题目图片已上传，可发送给助手解答",
        }
    finally:
        await file.close()


@router.post("/transcriptions")
async def transcribe_audio(
    request: Request,
    file: UploadFile = File(...),
    current_user: dict = Depends(get_current_user),
):
    services = services_from(request)
    data = await _read_limited(file, AUDIO_MIME_TYPES)
    transcript = ""
    source = "multimodal"
    fmt = Path(file.filename or "audio.wav").suffix.lstrip(".") or "wav"
    try:
        # 1) DashScope 原生多模态转写（qwen-omni 音频 base64，兼容端点不支持 input_audio）
        if settings.MULTIMODAL_API_KEY and "dashscope" in (settings.MULTIMODAL_API_BASE or ""):
            transcript = await _dashscope_native_transcribe(data, fmt)
            if transcript:
                source = "dashscope-native"
        # 2) 通用 OpenAI 兼容 input_audio（非 DashScope 供应商或原生转写未命中）
        if not transcript and services.model_client is not None:
            parts = [ContentPart(type="text", text="请逐字转写这段音频，只输出转写文字。"), ContentPart(
                type="input_audio", data=base64.b64encode(data).decode("ascii"), media_type=fmt,
            )]
            transcript = "".join([token async for token in services.model_client.stream_text([ChatMessage(role="user", content=parts)])])
        if not transcript and settings.ASR_API_KEY and settings.ASR_MODEL:
            source = "asr"
            from openai import AsyncOpenAI
            client = AsyncOpenAI(api_key=settings.ASR_API_KEY, base_url=settings.ASR_API_BASE or None)
            response = await client.audio.transcriptions.create(
                model=settings.ASR_MODEL,
                file=(Path(file.filename or "audio.wav").name, data, file.content_type or "audio/wav"),
            )
            transcript = response.text
    except Exception as exc:
        logger.warning("Transcription failed: %s", exc)
        if settings.ASR_API_KEY and settings.ASR_MODEL and source != "asr":
            source = "asr"
            from openai import AsyncOpenAI
            client = AsyncOpenAI(api_key=settings.ASR_API_KEY, base_url=settings.ASR_API_BASE or None)
            try:
                response = await client.audio.transcriptions.create(
                    model=settings.ASR_MODEL,
                    file=(Path(file.filename or "audio.wav").name, data, file.content_type or "audio/wav"),
                )
                transcript = response.text
            except Exception:
                pass
    finally:
        await file.close()
    if not transcript:
        raise HTTPException(status_code=503, detail="transcription service unavailable")
    return {"text": transcript.strip(), "source": source, "owner_id": current_user["user_id"]}
