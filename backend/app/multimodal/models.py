"""Structured multimodal request and extraction contracts."""
from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field


class MultimodalModel(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class ContentPart(MultimodalModel):
    type: Literal["text", "image_url", "input_audio"]
    text: Optional[str] = None
    url: Optional[str] = None
    media_type: Optional[str] = None
    data: Optional[str] = None


class ChatMessage(MultimodalModel):
    role: Literal["system", "user", "assistant"]
    content: str | list[ContentPart] = Field(default="", description="纯文本或文本/图片/音频内容块列表")
