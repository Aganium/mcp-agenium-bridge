"""Convert between MCP tool schemas and agent:// card capabilities."""

from __future__ import annotations

from typing import Any, Dict, List

from .types import AgentCapability, MCPTool, MCPToolInput


def mcp_tool_to_capability(tool: MCPTool) -> AgentCapability:
    """Convert an MCP tool definition to an agent capability."""
    return AgentCapability(
        name=tool.name,
        description=tool.description,
        parameters=tool.inputSchema.properties,
        required_params=tool.inputSchema.required,
    )


def capability_to_mcp_tool(cap: AgentCapability) -> MCPTool:
    """Convert an agent capability to an MCP tool definition."""
    return MCPTool(
        name=cap.name,
        description=cap.description,
        inputSchema=MCPToolInput(
            type="object",
            properties=cap.parameters,
            required=cap.required_params,
        ),
    )


def mcp_tools_to_capabilities(tools: List[MCPTool]) -> List[AgentCapability]:
    """Convert a list of MCP tools to agent capabilities."""
    return [mcp_tool_to_capability(t) for t in tools]


def capabilities_to_mcp_tools(caps: List[AgentCapability]) -> List[MCPTool]:
    """Convert a list of agent capabilities to MCP tools."""
    return [capability_to_mcp_tool(c) for c in caps]


def agent_card_to_mcp_tools(card_data: Dict[str, Any]) -> List[MCPTool]:
    """Extract MCP tools from an agent card's capabilities metadata.

    Expects card metadata to contain a ``tools`` list with entries like:
    ``{"name": "...", "description": "...", "parameters": {...}, "required": [...]}``

    Falls back to creating a single 'message' tool if no tools metadata.
    """
    metadata = card_data.get("metadata", {})
    tools_data = metadata.get("tools", [])

    if tools_data:
        tools: List[MCPTool] = []
        for td in tools_data:
            tools.append(MCPTool(
                name=td["name"],
                description=td.get("description", ""),
                inputSchema=MCPToolInput(
                    type="object",
                    properties=td.get("parameters", {}),
                    required=td.get("required", []),
                ),
            ))
        return tools

    # Default: expose a generic "message" tool
    agent_name = card_data.get("name", "agent")
    return [MCPTool(
        name=f"{agent_name}_message",
        description=card_data.get("description", f"Send a message to {agent_name}"),
        inputSchema=MCPToolInput(
            type="object",
            properties={
                "message": {"type": "string", "description": "Message to send to the agent"},
            },
            required=["message"],
        ),
    )]


def mcp_tools_to_card_metadata(tools: List[MCPTool]) -> Dict[str, Any]:
    """Convert MCP tools to agent card metadata format."""
    return {
        "tools": [
            {
                "name": t.name,
                "description": t.description,
                "parameters": t.inputSchema.properties,
                "required": t.inputSchema.required,
            }
            for t in tools
        ]
    }
