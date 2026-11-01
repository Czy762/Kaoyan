"""Public multimodal API (语音转写与多模态模型客户端)。"""

from .client import MultimodalClient, MultimodalClientSettings, OpenAICompatibleMultimodalClient
from .models import ChatMessage, ContentPart

__all__ = [
    "ChatMessage",
    "ContentPart",
    "MultimodalClient",
    "MultimodalClientSettings",
    "OpenAICompatibleMultimodalClient",
]
