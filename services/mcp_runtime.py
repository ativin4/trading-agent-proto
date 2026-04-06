from __future__ import annotations

import asyncio
import json
from contextlib import AsyncExitStack
from typing import Any

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


class ManagedMCPClient:
    def __init__(self) -> None:
        self._session: ClientSession | None = None
        self._stack: AsyncExitStack | None = None
        self._lock = asyncio.Lock()

    async def ensure_connected(self) -> ClientSession:
        async with self._lock:
            if self._session is not None:
                return self._session

            server_params = StdioServerParameters(
                command="npx",
                args=["-y", "mcp-remote@0.1.18", "https://mcp.groww.in/mcp", "52155"],
                env=None,
            )
            stack = AsyncExitStack()
            try:
                read, write = await stack.enter_async_context(stdio_client(server_params))
                session = await stack.enter_async_context(ClientSession(read, write))
                await session.initialize()
            except Exception:
                await stack.aclose()
                raise

            self._stack = stack
            self._session = session
            return self._session

    async def call_tool(self, tool_name: str, args: dict[str, Any]) -> Any:
        session = await self.ensure_connected()
        result = await session.call_tool(tool_name, args)
        return self._normalize_result(result)

    async def close(self) -> None:
        async with self._lock:
            stack = self._stack
            self._session = None
            self._stack = None
            if stack is not None:
                await stack.aclose()

    def _normalize_result(self, result: Any) -> Any:
        if hasattr(result, "structuredContent") and result.structuredContent is not None:
            return result.structuredContent
        if hasattr(result, "content") and result.content:
            first = result.content[0]
            text = first.text if hasattr(first, "text") else str(first)
            try:
                return json.loads(text)
            except Exception:
                return text
        if hasattr(result, "model_dump"):
            return result.model_dump()
        return result


groww_mcp_client = ManagedMCPClient()
