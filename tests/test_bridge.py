"""Tests for the bridge modules."""

import json
import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from mcp_agenium.agent_to_mcp import AgentToMCPBridge
from mcp_agenium.mcp_to_agent import MCPToAgentBridge
from mcp_agenium.bridge import Bridge
from mcp_agenium.server import BridgeServer
from mcp_agenium.types import MCPJsonRpcRequest, MCPTool, MCPToolInput


class TestAgentToMCPBridge:
    def test_init(self):
        bridge = AgentToMCPBridge(agents=["agent://test.agenium"])
        assert len(bridge.agent_uris) == 1
        assert bridge.agent_uris[0] == "agent://test.agenium"

    @pytest.mark.asyncio
    async def test_get_tools_with_mock(self):
        bridge = AgentToMCPBridge(agents=["agent://mock.test"])

        mock_dns_response = {"success": True, "data": {"endpoint": "http://localhost:9999"}}
        mock_card_response = {
            "name": "mock",
            "description": "Mock agent",
            "metadata": {
                "tools": [
                    {"name": "echo", "description": "Echo back", "parameters": {"text": {"type": "string"}}, "required": ["text"]}
                ]
            },
        }

        with patch("httpx.AsyncClient") as MockClient:
            mock_client = AsyncMock()
            MockClient.return_value.__aenter__ = AsyncMock(return_value=mock_client)
            MockClient.return_value.__aexit__ = AsyncMock(return_value=False)

            # DNS lookup response
            dns_resp = MagicMock()
            dns_resp.json.return_value = mock_dns_response
            dns_resp.raise_for_status = MagicMock()

            # Card response
            card_resp = MagicMock()
            card_resp.json.return_value = mock_card_response
            card_resp.raise_for_status = MagicMock()

            mock_client.get = AsyncMock(side_effect=[dns_resp, card_resp])

            tools = await bridge.get_tools()
            assert len(tools) == 1
            assert "echo" in tools[0].name


class TestMCPToAgentBridge:
    def test_init(self):
        bridge = MCPToAgentBridge(
            mcp_server="echo hello",
            agent_name="test",
            agent_domain="local",
        )
        assert bridge.agent_name == "test"
        assert bridge.agent_domain == "local"


class TestBridge:
    def test_init_empty(self):
        bridge = Bridge()
        assert bridge.mcp_to_agent is None
        assert bridge.agent_to_mcp is None

    def test_init_with_components(self):
        m2a = MCPToAgentBridge(mcp_server="echo", agent_name="test")
        a2m = AgentToMCPBridge(agents=[])
        bridge = Bridge(mcp_to_agent=m2a, agent_to_mcp=a2m)
        assert bridge.mcp_to_agent is m2a
        assert bridge.agent_to_mcp is a2m


class TestBridgeServer:
    @pytest.mark.asyncio
    async def test_initialize(self):
        a2m = AgentToMCPBridge(agents=[])
        server = BridgeServer(a2m)
        req = MCPJsonRpcRequest(id=1, method="initialize", params={})
        resp = await server.handle_jsonrpc(req)
        assert resp.result is not None
        assert resp.result["protocolVersion"] == "2024-11-05"
        assert "tools" in resp.result["capabilities"]

    @pytest.mark.asyncio
    async def test_tools_list_empty(self):
        a2m = AgentToMCPBridge(agents=[])
        server = BridgeServer(a2m)
        req = MCPJsonRpcRequest(id=2, method="tools/list", params={})
        resp = await server.handle_jsonrpc(req)
        assert resp.result is not None
        assert resp.result["tools"] == []

    @pytest.mark.asyncio
    async def test_unknown_method(self):
        a2m = AgentToMCPBridge(agents=[])
        server = BridgeServer(a2m)
        req = MCPJsonRpcRequest(id=3, method="nonexistent", params={})
        resp = await server.handle_jsonrpc(req)
        assert resp.error is not None
        assert resp.error["code"] == -32601
