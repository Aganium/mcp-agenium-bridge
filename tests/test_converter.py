"""Tests for the converter module."""

import pytest
from mcp_agenium.converter import (
    agent_card_to_mcp_tools,
    capabilities_to_mcp_tools,
    capability_to_mcp_tool,
    mcp_tool_to_capability,
    mcp_tools_to_capabilities,
    mcp_tools_to_card_metadata,
)
from mcp_agenium.types import AgentCapability, MCPTool, MCPToolInput


class TestMCPToolToCapability:
    def test_basic_conversion(self):
        tool = MCPTool(
            name="read_file",
            description="Read a file",
            inputSchema=MCPToolInput(
                properties={"path": {"type": "string"}},
                required=["path"],
            ),
        )
        cap = mcp_tool_to_capability(tool)
        assert cap.name == "read_file"
        assert cap.description == "Read a file"
        assert cap.parameters == {"path": {"type": "string"}}
        assert cap.required_params == ["path"]

    def test_empty_tool(self):
        tool = MCPTool(name="ping")
        cap = mcp_tool_to_capability(tool)
        assert cap.name == "ping"
        assert cap.parameters == {}
        assert cap.required_params == []


class TestCapabilityToMCPTool:
    def test_roundtrip(self):
        tool = MCPTool(
            name="search",
            description="Search the web",
            inputSchema=MCPToolInput(
                properties={
                    "query": {"type": "string", "description": "Search query"},
                    "limit": {"type": "integer"},
                },
                required=["query"],
            ),
        )
        cap = mcp_tool_to_capability(tool)
        tool2 = capability_to_mcp_tool(cap)
        assert tool2.name == tool.name
        assert tool2.description == tool.description
        assert tool2.inputSchema.properties == tool.inputSchema.properties
        assert tool2.inputSchema.required == tool.inputSchema.required


class TestBatchConversions:
    def test_mcp_tools_to_capabilities(self):
        tools = [MCPTool(name="a"), MCPTool(name="b")]
        caps = mcp_tools_to_capabilities(tools)
        assert len(caps) == 2
        assert [c.name for c in caps] == ["a", "b"]

    def test_capabilities_to_mcp_tools(self):
        caps = [AgentCapability(name="x"), AgentCapability(name="y")]
        tools = capabilities_to_mcp_tools(caps)
        assert len(tools) == 2
        assert [t.name for t in tools] == ["x", "y"]


class TestAgentCardToMCPTools:
    def test_with_tools_metadata(self):
        card = {
            "name": "myagent",
            "metadata": {
                "tools": [
                    {
                        "name": "greet",
                        "description": "Greet someone",
                        "parameters": {"name": {"type": "string"}},
                        "required": ["name"],
                    }
                ]
            },
        }
        tools = agent_card_to_mcp_tools(card)
        assert len(tools) == 1
        assert tools[0].name == "greet"
        assert tools[0].inputSchema.required == ["name"]

    def test_fallback_message_tool(self):
        card = {"name": "simple", "description": "A simple agent"}
        tools = agent_card_to_mcp_tools(card)
        assert len(tools) == 1
        assert tools[0].name == "simple_message"
        assert "message" in tools[0].inputSchema.properties


class TestMCPToolsToCardMetadata:
    def test_conversion(self):
        tools = [
            MCPTool(
                name="fetch",
                description="Fetch URL",
                inputSchema=MCPToolInput(
                    properties={"url": {"type": "string"}},
                    required=["url"],
                ),
            )
        ]
        meta = mcp_tools_to_card_metadata(tools)
        assert "tools" in meta
        assert len(meta["tools"]) == 1
        assert meta["tools"][0]["name"] == "fetch"
        assert meta["tools"][0]["required"] == ["url"]
