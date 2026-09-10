"""Authenticated multimodal upload and transcription endpoints."""
from __future__ import annotations

import base64
import logging
import tempfile
from pathlib import Path
from typing import Literal

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile

from ..core.config import settings
from ..multimodal.models import ChatMessage, ContentPart
from .auth import get_current_user
from .runtime_common import mongo_from, new_id, require_owned_profile, services_from, utcnow

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/uploads", tags=["uploads"])

IMAGE_MIME_TYPES = {"image/jpeg", "image/png", "image/webp"}
AUDIO_MIME_TYPES = {
    "audio/mpeg", "audio/mp3", "audio/wav", "audio/x-wav", "audio/mp4", "audio/m4a", "audio/webm", "audio/ogg"
}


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


def _data_url(mime: str, data: bytes) -> str:
    return f"data:{mime};base64,{base64.b64encode(data).decode('ascii')}"


@router.post("")
async def upload_image(
    request: Request,
    file: UploadFile = File(...),
    kind: Literal["food", "medical_report", "question"] = Form(...),
    profile_id: str = Form(...),
    current_user: dict = Depends(get_current_user),
):
    services = services_from(request)
    mongo = mongo_from(request)
    owner_id = current_user["user_id"]
    await require_owned_profile(mongo, profile_id, owner_id)
    data = await _read_limited(file, IMAGE_MIME_TYPES)
    suffix = {"image/jpeg": ".jpg", "image/png": ".png", "image/webp": ".webp"}[file.content_type]
    path: Path | None = None
    try:
        upload_dir = Path(settings.UPLOAD_DIR)
        if not upload_dir.exists():
            upload_dir.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=str(upload_dir), suffix=suffix, delete=False) as handle:
            handle.write(data)
            path = Path(handle.name)
        image_url = _data_url(file.content_type or "image/jpeg", data)
        upload_id = new_id("upload")
        
        result = {}
        confirmations = []
        
        if services.multimodal_analyzer is not None and kind != "question":
            try:
                if kind == "food":
                    analysis = await services.multimodal_analyzer.analyze_food_image(image_url)
                    result = analysis.model_dump(mode="json")
                    if analysis.needs_confirmation:
                        confirmations.append({"field": "food", "prompt": analysis.clarification or "请确认图片中的食物"})
                else:
                    analysis = await services.multimodal_analyzer.extract_medical_report(image_url)
                    result = analysis.model_dump(mode="json")
                    confirmations = [
                        {"field": field, "prompt": f"请确认体检指标 {field} 的数值与单位"}
                        for field in analysis.unresolved_fields
                    ]
                    if not analysis.needs_confirmation:
                        await mongo.medical_reports.insert_one({
                            "id": new_id("medical"), "upload_id": upload_id, "owner_id": owner_id,
                            "profile_id": profile_id, "metrics": result.get("metrics", {}),
                            "scope": "dietary_analysis_only", "created_at": utcnow(),
                        })
            except Exception as exc:
                logger.warning("Multimodal analysis failed: %s", exc)
                result = {"error": "ai_service_unavailable", "note": "AI 服务暂时不可用，请检查配置"}
                confirmations = []
        else:
            result = {"error": "multimodal_model_unavailable", "note": "请确认 AI 服务已启动并配置正确的 API 地址"}
        
        await mongo.uploads.insert_one({
            "id": upload_id, "owner_id": owner_id, "profile_id": profile_id, "kind": kind,
            "filename": Path(file.filename or "upload").name, "mime_type": file.content_type,
            "size_bytes": len(data), "image_data_url": image_url, "result": result, "confirmations": confirmations,
            "created_at": utcnow(),
        })
        return {
            "id": upload_id, "kind": kind, "profile_id": profile_id, "result": result,
            "confirmations": confirmations,
            "medical_scope": "仅用于饮食分析，不构成诊断、处方或用药建议" if kind == "medical_report" else None,
        }
    finally:
        if path is not None:
            path.unlink(missing_ok=True)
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
    try:
        if services.model_client is not None:
            fmt = Path(file.filename or "audio.wav").suffix.lstrip(".") or "wav"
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
