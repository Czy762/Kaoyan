"""OpenAI-compatible multimodal client with streaming and Pydantic output."""
from __future__ import annotations

import json
import logging
import os
import re
from collections.abc import AsyncIterator, Sequence
from dataclasses import dataclass
from typing import Any, Protocol, TypeVar

from pydantic import BaseModel

from .models import ChatMessage, ContentPart

logger = logging.getLogger(__name__)

StructuredT = TypeVar("StructuredT", bound=BaseModel)


class MultimodalClient(Protocol):
    async def stream_text(self, messages: Sequence[ChatMessage], *, temperature: float = 0.2) -> AsyncIterator[str]: ...

    async def structured(
        self,
        messages: Sequence[ChatMessage],
        output_model: type[StructuredT],
        *,
        temperature: float = 0.0,
    ) -> StructuredT: ...


@dataclass(frozen=True)
class MultimodalClientSettings:
    api_key: str
    api_base: str | None
    model: str

    @classmethod
    def from_env(cls) -> "MultimodalClientSettings":
        return cls(
            api_key=os.getenv("MULTIMODAL_API_KEY") or os.getenv("OPENAI_API_KEY", ""),
            api_base=os.getenv("MULTIMODAL_API_BASE") or os.getenv("LLM_API_BASE"),
            model=os.getenv("MULTIMODAL_MODEL") or os.getenv("LLM_MAIN_MODEL"),
        )


class OpenAICompatibleMultimodalClient:
    """Thin adapter; callers inject it and own retries/timeouts at the application edge."""

    def __init__(self, settings: MultimodalClientSettings, client: Any | None = None) -> None:
        if not settings.api_key:
            raise ValueError("MULTIMODAL_API_KEY 未配置")
        if not settings.model:
            raise ValueError("MULTIMODAL_MODEL 未配置")
        if client is None:
            from openai import AsyncOpenAI

            client = AsyncOpenAI(api_key=settings.api_key, base_url=settings.api_base)
        self._client = client
        self._model = settings.model

    async def stream_text(
        self,
        messages: Sequence[ChatMessage],
        *,
        temperature: float = 0.2,
    ) -> AsyncIterator[str]:
        stream = await self._client.chat.completions.create(
            model=self._model,
            messages=[self._message_payload(message) for message in messages],
            temperature=temperature,
            stream=True,
        )
        async for chunk in stream:
            choices = getattr(chunk, "choices", ())
            if not choices:
                continue
            token = getattr(choices[0].delta, "content", None)
            if token:
                yield token

    async def structured(
        self,
        messages: Sequence[ChatMessage],
        output_model: type[StructuredT],
        *,
        temperature: float = 0.0,
    ) -> StructuredT:
        payload = [self._message_payload(message) for message in messages]
        parse = getattr(getattr(self._client, "beta", None), "chat", None)
        parse = getattr(getattr(parse, "completions", None), "parse", None)
        if parse is not None:
            try:
                response = await parse(
                    model=self._model,
                    messages=payload,
                    temperature=temperature,
                    response_format=output_model,
                )
                parsed = response.choices[0].message.parsed
                return output_model.model_validate(parsed)
            except Exception:
                logger.warning("Pydantic parse failed, falling back to json_object")

        response = await self._client.chat.completions.create(
            model=self._model,
            messages=payload,
            temperature=temperature,
            response_format={"type": "json_object"},
        )
        content = response.choices[0].message.content
        return self._parse_json_content(content, output_model)

    @staticmethod
    def _parse_json_content(content: str | None, output_model: type[StructuredT]) -> StructuredT:
        """Parse JSON from content, handling markdown code blocks and trailing text."""
        if not content:
            return output_model.model_validate({})

        # Remove markdown code blocks
        content = re.sub(r'^```(?:json)?\s*', '', content.strip(), flags=re.MULTILINE)
        content = re.sub(r'\s*```\s*$', '', content.strip(), flags=re.MULTILINE)

        # Find JSON object in content
        start = content.find('{')
        end = content.rfind('}')
        if start != -1 and end != -1 and end > start:
            json_str = content[start:end + 1]
            try:
                data = json.loads(json_str)
                return OpenAICompatibleMultimodalClient._fill_defaults(data, output_model)
            except json.JSONDecodeError as e:
                logger.warning(f"JSON decode error: {e}, raw: {json_str[:200]}")
                # Try to fix common issues
                json_str = re.sub(r',\s*}', '}', json_str)
                json_str = re.sub(r',\s*]', ']', json_str)
                try:
                    data = json.loads(json_str)
                    return OpenAICompatibleMultimodalClient._fill_defaults(data, output_model)
                except json.JSONDecodeError:
                    pass

        return output_model.model_validate({})

    @staticmethod
    def _fill_defaults(data: dict, output_model: type[StructuredT]) -> StructuredT:
        """Fill missing required fields with defaults."""
        from pydantic import ValidationError
        model_fields = output_model.model_fields
        
        for field_name, field_info in model_fields.items():
            if field_name not in data:
                annotation = field_info.annotation
                if annotation == float or annotation == int:
                    data[field_name] = 0.5 if annotation == float else 0
                elif annotation == bool:
                    data[field_name] = False
                elif annotation == list:
                    data[field_name] = []
                elif annotation == str:
                    data[field_name] = ""
        
        try:
            return output_model.model_validate(data)
        except ValidationError as e:
            logger.warning(f"Validation error after filling defaults: {e}")
            for field_name in list(data.keys()):
                if field_name in model_fields:
                    try:
                        output_model.model_validate({field_name: data[field_name]})
                    except ValidationError:
                        del data[field_name]
            return output_model.model_validate(data)

    @staticmethod
    def _message_payload(message: ChatMessage) -> dict[str, Any]:
        if isinstance(message.content, str):
            return {"role": message.role, "content": message.content}
        content: list[dict[str, Any]] = []
        for part in message.content:
            content.append(OpenAICompatibleMultimodalClient._part_payload(part))
        return {"role": message.role, "content": content}

    @staticmethod
    def _part_payload(part: ContentPart) -> dict[str, Any]:
        if part.type == "text":
            return {"type": "text", "text": part.text or ""}
        if part.type == "image_url":
            url = part.url or ""
            return {"type": "image_url", "image_url": {"url": url}}
        return {
            "type": "input_audio",
            "input_audio": {"data": part.data or "", "format": part.media_type or "wav"},
        }
