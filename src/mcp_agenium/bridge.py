"""Main bridge orchestrator — runs both directions simultaneously."""

from __future__ import annotations

import asyncio
import logging
from typing import List, Optional

from .agent_to_mcp import AgentToMCPBridge
from .mcp_to_agent import MCPToAgentBridge

__all__ = ["Bridge"]

logger = logging.getLogger("mcp_agenium.bridge")


class Bridge:
    """Run both MCP→agent and agent→MCP bridges together.

    Parameters
    ----------
    mcp_to_agent : MCPToAgentBridge | None
        Optional MCP-to-agent bridge.
    agent_to_mcp : AgentToMCPBridge | None
        Optional agent-to-MCP bridge.
    """

    def __init__(
        self,
        mcp_to_agent: Optional[MCPToAgentBridge] = None,
        agent_to_mcp: Optional[AgentToMCPBridge] = None,
        api_key: Optional[str] = None,
        agent_name: Optional[str] = None,
        agent_endpoint: Optional[str] = None,
        dns_server: str = "185.204.169.26",
        dns_port: int = 3000,
        auto_register: bool = True,
    ) -> None:
        self.mcp_to_agent = mcp_to_agent
        self.agent_to_mcp = agent_to_mcp
        self._api_key = api_key
        self._agent_name = agent_name
        self._agent_endpoint = agent_endpoint
        self._dns_server = dns_server
        self._dns_port = dns_port
        self._auto_register = auto_register and api_key is not None

    async def register(self, name: str | None = None, endpoint: str | None = None) -> dict:
        """Register this bridge on the Agenium DNS system."""
        _name = name or self._agent_name
        _endpoint = endpoint or self._agent_endpoint
        if not self._api_key or not _name or not _endpoint:
            raise ValueError("api_key, agent_name, and agent_endpoint required")
        from agenium import AgentRegistrar
        registrar = AgentRegistrar(
            api_key=self._api_key,
            dns_server=self._dns_server,
            dns_port=self._dns_port,
        )
        return await registrar.register(name=_name, endpoint=_endpoint)

    async def start(self, host: str = "0.0.0.0", port: int = 8080) -> None:
        """Start all configured bridges."""
        # Auto-register if configured
        if self._auto_register:
            endpoint = self._agent_endpoint or f"http://{host}:{port}"
            try:
                await self.register(endpoint=endpoint)
            except Exception as exc:
                logger.warning("Auto-registration failed (non-fatal): %s", exc)

        tasks: List[asyncio.Task] = []

        if self.mcp_to_agent:
            tasks.append(asyncio.create_task(
                self.mcp_to_agent.start(host=host, port=port)
            ))

        if self.agent_to_mcp:
            # Pre-discover tools
            tools = await self.agent_to_mcp.get_tools()
            logger.info("Discovered %d agent tools for MCP", len(tools))

        if tasks:
            await asyncio.gather(*tasks)

    async def stop(self) -> None:
        if self.mcp_to_agent:
            await self.mcp_to_agent.stop()
