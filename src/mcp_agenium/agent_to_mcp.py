"""Wrap agent:// endpoints as MCP tool providers.

Discovers agent capabilities and presents them as MCP-compatible tools.
"""

from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional

import httpx

from .converter import agent_card_to_mcp_tools
from .types import MCPTool, MCPToolResult

__all__ = ["AgentToMCPBridge"]

logger = logging.getLogger("mcp_agenium.agent_to_mcp")

# Default DNS
DEFAULT_DNS_SERVER = "http://185.204.169.26:3000"


class AgentToMCPBridge:
    """Expose agent:// agents as MCP tools.

    Parameters
    ----------
    agents : list[str]
        List of ``agent://`` URIs to bridge.
    dns_server : str
        DNS server URL for resolving agent URIs.
    timeout : float
        HTTP timeout in seconds.
    """

    def __init__(
        self,
        agents: List[str],
        dns_server: str = DEFAULT_DNS_SERVER,
        timeout: float = 30.0,
    ) -> None:
        self.agent_uris = agents
        self.dns_server = dns_server
        self.timeout = timeout
        self._resolved: Dict[str, _ResolvedInfo] = {}
        self._tools: List[MCPTool] = []

    async def get_tools(self) -> List[MCPTool]:
        """Discover and return MCP-compatible tool definitions for all agents."""
        self._tools = []
        async with httpx.AsyncClient(timeout=self.timeout, verify=False) as client:
            for uri in self.agent_uris:
                try:
                    tools = await self._discover_agent(client, uri)
                    self._tools.extend(tools)
                except Exception as e:
                    logger.warning("Failed to discover %s: %s", uri, e)
        return self._tools

    async def call_tool(self, name: str, arguments: Dict[str, Any]) -> MCPToolResult:
        """Call a tool by name, routing to the appropriate agent."""
        info = self._resolved.get(name)
        if not info:
            return MCPToolResult(
                content=[{"type": "text", "text": f"Unknown tool: {name}"}],
                isError=True,
            )

        try:
            async with httpx.AsyncClient(timeout=self.timeout, verify=False) as client:
                # Build agent protocol request
                request_body = {
                    "version": "1.0",
                    "messageId": "bridge-call",
                    "type": "REQUEST",
                    "sessionId": "mcp-bridge",
                    "timestamp": 0,
                    "payload": {
                        "method": info.original_tool_name,
                        "params": {"tool": info.original_tool_name, "arguments": arguments},
                    },
                }
                resp = await client.post(
                    info.endpoint.rstrip("/") + "/message",
                    json=request_body,
                )
                resp.raise_for_status()
                data = resp.json()
                payload = data.get("payload", data)
                if payload.get("success", True):
                    result = payload.get("result", data)
                    return MCPToolResult(
                        content=[{"type": "text", "text": str(result)}],
                    )
                else:
                    return MCPToolResult(
                        content=[{"type": "text", "text": str(payload.get("error", "Unknown error"))}],
                        isError=True,
                    )
        except Exception as e:
            return MCPToolResult(
                content=[{"type": "text", "text": f"Error calling agent: {e}"}],
                isError=True,
            )

    async def _discover_agent(self, client: httpx.AsyncClient, uri: str) -> List[MCPTool]:
        """Resolve an agent URI and fetch its capabilities."""
        if not uri.startswith("agent://"):
            raise ValueError(f"Invalid agent URI: {uri}")

        name = uri[8:]
        endpoint = await self._resolve_via_dns(client, name)

        # Fetch agent card
        card_resp = await client.get(endpoint.rstrip("/") + "/.well-known/agent.json")
        card_resp.raise_for_status()
        card_data = card_resp.json()

        tools = agent_card_to_mcp_tools(card_data)

        # Prefix tool names with agent name to avoid collisions
        for tool in tools:
            original_name = tool.name
            if not tool.name.startswith(name.replace(".", "_")):
                tool.name = f"{name.replace('.', '_')}_{tool.name}"
            self._resolved[tool.name] = _ResolvedInfo(
                endpoint=endpoint,
                agent_uri=uri,
                original_tool_name=original_name,
            )

        return tools

    async def _resolve_via_dns(self, client: httpx.AsyncClient, name: str) -> str:
        """Resolve agent name to endpoint via DNS."""
        from urllib.parse import quote
        url = f"{self.dns_server}/agent/lookup/{quote(name)}"
        resp = await client.get(url)
        resp.raise_for_status()
        data = resp.json()
        if not data.get("success") or not data.get("data"):
            raise RuntimeError(f"Agent not found: {name}")
        return data["data"]["endpoint"]


class _ResolvedInfo:
    __slots__ = ("endpoint", "agent_uri", "original_tool_name")

    def __init__(self, endpoint: str, agent_uri: str, original_tool_name: str) -> None:
        self.endpoint = endpoint
        self.agent_uri = agent_uri
        self.original_tool_name = original_tool_name
