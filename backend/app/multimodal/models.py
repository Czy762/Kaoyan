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


class FoodImageAnalysis(MultimodalModel):
    search_terms: list[str] = Field(default_factory=list, description="Only search terms, never recipe output")
    visible_ingredients: list[str] = Field(default_factory=list)
    confidence: float = Field(ge=0, le=1)
    needs_confirmation: bool = True
    clarification: Optional[str] = None


class MedicalMetric(MultimodalModel):
    metric: str = Field(min_length=1)
    value: float  # 兼容 Python 3.9
    unit: Optional[str] = None
    reference: Optional[str] = None
    confidence: float = Field(ge=0, le=1)
    source_location: Optional[str] = None
    unit_ambiguous: bool = False


class MedicalReportExtraction(MultimodalModel):
    metrics: list[MedicalMetric] = Field(default_factory=list)
    unresolved_fields: list[str] = Field(default_factory=list)
    needs_confirmation: bool = False


class DietaryMedicalAnalysis(MultimodalModel):
    suggested_increases: list[str] = Field(default_factory=list)
    suggested_limits: list[str] = Field(default_factory=list)
    temporarily_avoid: list[str] = Field(default_factory=list)
    seek_medical_attention: list[str] = Field(default_factory=list)
    evidence_refs: list[str] = Field(default_factory=list)
    disclaimer: str = "仅提供饮食相关分析，不构成诊断、处方或用药建议。"
