"""Wrap an MCP server as an agent:// endpoint.

Launches an MCP server process (via stdio), discovers its tools,
and exposes them through an agent:// compatible HTTP server.
"""

from __future__ import annotations

import asyncio
import json
import logging
from typing import Any, Dict, List, Optional

from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route

from .converter import mcp_tools_to_card_metadata
from .types import MCPJsonRpcRequest, MCPJsonRpcResponse, MCPTool, MCPToolInput

__all__ = ["MCPToAgentBridge"]

logger = logging.getLogger("mcp_agenium.mcp_to_agent")


class MCPServerProcess:
    """Manages an MCP server subprocess communicating via stdio JSON-RPC."""

    def __init__(self, command: str) -> None:
        self.command = command
        self._process: Optional[asyncio.subprocess.Process] = None
        self._request_id = 0
        self._lock = asyncio.Lock()

    async def start(self) -> None:
        parts = self.command.split()
        self._process = await asyncio.create_subprocess_exec(
            *parts,
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        # Send initialize
        await self._send_request("initialize", {
            "protocolVersion": "2024-11-05",
            "capabilities": {},
            "clientInfo": {"name": "mcp-agenium-bridge", "version": "0.1.0"},
        })
        # Send initialized notification
        await self._send_notification("notifications/initialized", {})

    async def stop(self) -> None:
        if self._process:
            self._process.terminate()
            await self._process.wait()

    async def list_tools(self) -> List[MCPTool]:
        resp = await self._send_request("tools/list", {})
        tools = []
        for t in resp.get("tools", []):
            schema = t.get("inputSchema", {})
            tools.append(MCPTool(
                name=t["name"],
                description=t.get("description", ""),
                inputSchema=MCPToolInput(
                    type=schema.get("type", "object"),
                    properties=schema.get("properties", {}),
                    required=schema.get("required", []),
                ),
            ))
        return tools

    async def call_tool(self, name: str, arguments: Dict[str, Any]) -> Dict[str, Any]:
        return await self._send_request("tools/call", {
            "name": name,
            "arguments": arguments,
        })

    async def _send_request(self, method: str, params: Dict[str, Any]) -> Dict[str, Any]:
        async with self._lock:
            self._request_id += 1
            req = MCPJsonRpcRequest(
                id=self._request_id,
                method=method,
                params=params,
            )
            return await self._rpc(req)

    async def _send_notification(self, method: str, params: Dict[str, Any]) -> None:
        async with self._lock:
            msg = {"jsonrpc": "2.0", "method": method, "params": params}
            await self._write(msg)

    async def _rpc(self, req: MCPJsonRpcRequest) -> Dict[str, Any]:
        assert self._process and self._process.stdin and self._process.stdout
        await self._write(req.model_dump())

        # Read response line
        line = await self._process.stdout.readline()
        if not line:
            raise RuntimeError("MCP server closed stdout")
        resp_data = json.loads(line)
        if "error" in resp_data and resp_data["error"]:
            raise RuntimeError(f"MCP error: {resp_data['error']}")
        return resp_data.get("result", {})

    async def _write(self, data: Dict[str, Any]) -> None:
        assert self._process and self._process.stdin
        line = json.dumps(data) + "\n"
        self._process.stdin.write(line.encode())
        await self._process.stdin.drain()


class MCPToAgentBridge:
    """Expose an MCP server as an agent:// endpoint.

    Parameters
    ----------
    mcp_server : str
        Command to launch the MCP server (e.g. ``"npx @modelcontextprotocol/server-filesystem /tmp"``).
    agent_name : str
        Agent name for the agent:// URI.
    agent_domain : str
        Agent domain.
    description : str
        Human-readable description.
    """

    def __init__(
        self,
        mcp_server: str,
        agent_name: str,
        agent_domain: str = "localhost",
        description: str = "",
    ) -> None:
        self.mcp_server = mcp_server
        self.agent_name = agent_name
        self.agent_domain = agent_domain
        self.description = description or f"MCP bridge: {agent_name}"
        self._mcp_process = MCPServerProcess(mcp_server)
        self._tools: List[MCPTool] = []

    async def start(self, host: str = "0.0.0.0", port: int = 8080) -> None:
        """Start the MCP server and the agent HTTP endpoint."""
        import uvicorn

        await self._mcp_process.start()
        self._tools = await self._mcp_process.list_tools()
        logger.info("Discovered %d MCP tools", len(self._tools))

        app = self._build_app()
        config = uvicorn.Config(app, host=host, port=port, log_level="info")
        server = uvicorn.Server(config)
        await server.serve()

    async def stop(self) -> None:
        await self._mcp_process.stop()

    def _build_app(self) -> Starlette:
        bridge = self

        async def agent_card(request: Request) -> JSONResponse:
            card = {
                "name": bridge.agent_name,
                "description": bridge.description,
                "endpoint": str(request.base_url).rstrip("/"),
                "capabilities": [t.name for t in bridge._tools],
                "protocolVersions": ["1.0"],
                "metadata": mcp_tools_to_card_metadata(bridge._tools),
            }
            return JSONResponse(card)

        async def handle_message(request: Request) -> JSONResponse:
            body = await request.json()
            payload = body.get("payload", body)
            method = payload.get("method", "message")
            params = payload.get("params", payload)

            # Route to MCP tool
            tool_name = params.get("tool", method)
            arguments = params.get("arguments", params.get("message", {}))
            if isinstance(arguments, str):
                arguments = {"message": arguments}

            # Find matching tool
            matching = [t for t in bridge._tools if t.name == tool_name]
            if not matching:
                return JSONResponse({
                    "error": f"Unknown tool: {tool_name}",
                    "available_tools": [t.name for t in bridge._tools],
                }, status_code=404)

            try:
                result = await bridge._mcp_process.call_tool(tool_name, arguments)
                return JSONResponse({
                    "version": "1.0",
                    "messageId": body.get("messageId", ""),
                    "type": "RESPONSE",
                    "sessionId": body.get("sessionId", ""),
                    "timestamp": 0,
                    "payload": {"success": True, "result": result},
                    "replyTo": body.get("messageId"),
                })
            except Exception as e:
                return JSONResponse({
                    "payload": {"success": False, "error": str(e)},
                }, status_code=500)

        async def health(request: Request) -> JSONResponse:
            return JSONResponse({"agent": bridge.agent_name, "status": "ok"})

        return Starlette(routes=[
            Route("/.well-known/agent.json", agent_card),
            Route("/message", handle_message, methods=["POST"]),
            Route("/health", health),
        ])
