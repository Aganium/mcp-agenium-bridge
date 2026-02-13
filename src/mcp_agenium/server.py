"""Bridge server — CLI entry point and combined server."""

from __future__ import annotations

import asyncio
import logging
from typing import List, Optional

from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route

from .agent_to_mcp import AgentToMCPBridge
from .mcp_to_agent import MCPToAgentBridge
from .types import MCPJsonRpcRequest, MCPJsonRpcResponse

__all__ = ["BridgeServer"]

logger = logging.getLogger("mcp_agenium.server")


class BridgeServer:
    """Combined server that exposes agent→MCP tools via JSON-RPC (MCP protocol).

    This server speaks the MCP JSON-RPC protocol on stdin/stdout or HTTP,
    bridging calls to agent:// endpoints.

    Parameters
    ----------
    agent_bridge : AgentToMCPBridge
        Bridge with agent:// agents to expose as MCP tools.
    """

    def __init__(self, agent_bridge: AgentToMCPBridge) -> None:
        self.agent_bridge = agent_bridge
        self._tools_cache = None

    async def handle_jsonrpc(self, request: MCPJsonRpcRequest) -> MCPJsonRpcResponse:
        """Handle a single MCP JSON-RPC request."""
        method = request.method

        if method == "initialize":
            return MCPJsonRpcResponse(
                id=request.id,
                result={
                    "protocolVersion": "2024-11-05",
                    "capabilities": {"tools": {}},
                    "serverInfo": {"name": "mcp-agenium-bridge", "version": "0.1.0"},
                },
            )

        if method == "tools/list":
            if self._tools_cache is None:
                self._tools_cache = await self.agent_bridge.get_tools()
            return MCPJsonRpcResponse(
                id=request.id,
                result={
                    "tools": [t.model_dump() for t in self._tools_cache],
                },
            )

        if method == "tools/call":
            name = request.params.get("name", "")
            arguments = request.params.get("arguments", {})
            result = await self.agent_bridge.call_tool(name, arguments)
            return MCPJsonRpcResponse(
                id=request.id,
                result=result.model_dump(),
            )

        return MCPJsonRpcResponse(
            id=request.id,
            error={"code": -32601, "message": f"Method not found: {method}"},
        )

    async def run_stdio(self) -> None:
        """Run as an MCP stdio server (reads JSON-RPC from stdin, writes to stdout)."""
        import json
        import sys

        reader = asyncio.StreamReader()
        protocol = asyncio.StreamReaderProtocol(reader)
        await asyncio.get_event_loop().connect_read_pipe(lambda: protocol, sys.stdin)

        while True:
            line = await reader.readline()
            if not line:
                break
            try:
                data = json.loads(line)
                # Skip notifications
                if "id" not in data:
                    continue
                req = MCPJsonRpcRequest(**data)
                resp = await self.handle_jsonrpc(req)
                sys.stdout.write(json.dumps(resp.model_dump(exclude_none=True)) + "\n")
                sys.stdout.flush()
            except Exception as e:
                logger.error("Error handling request: %s", e)

    def build_http_app(self) -> Starlette:
        """Build an HTTP app that speaks MCP JSON-RPC over POST."""
        server = self

        async def handle_rpc(request: Request) -> JSONResponse:
            data = await request.json()
            req = MCPJsonRpcRequest(**data)
            resp = await server.handle_jsonrpc(req)
            return JSONResponse(resp.model_dump(exclude_none=True))

        async def health(request: Request) -> JSONResponse:
            return JSONResponse({"status": "ok", "type": "mcp-agenium-bridge"})

        return Starlette(routes=[
            Route("/rpc", handle_rpc, methods=["POST"]),
            Route("/health", health),
        ])
