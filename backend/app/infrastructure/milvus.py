"""Small asynchronous boundary around the synchronous Milvus SDK."""
from __future__ import annotations

import asyncio
import inspect
from dataclasses import dataclass
from typing import Any


async def _call(method, *args):
    if inspect.iscoroutinefunction(method):
        return await method(*args)
    return await asyncio.to_thread(method, *args)


@dataclass
class MilvusSearchStore:
    client: Any | None
    collection_name: str
    index_version: str

    async def health(self) -> bool:
        if self.client is None:
            return False
        try:
            await _call(self.client.list_collections)
            return True
        except Exception:
            return False

    async def close(self) -> None:
        if self.client is not None:
            await _call(self.client.close)


async def create_milvus_client(settings) -> Any:
    """Create the SDK client off the event loop; importing never opens a connection."""
    from pymilvus import MilvusClient

    kwargs = {
        "uri": settings.MILVUS_URI,
        "timeout": settings.MILVUS_CONNECT_TIMEOUT_SECONDS,
    }
    if settings.MILVUS_TOKEN:
        kwargs["token"] = settings.MILVUS_TOKEN
    return await asyncio.to_thread(MilvusClient, **kwargs)
