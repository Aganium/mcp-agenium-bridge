"""MCP-Agenium Bridge — bidirectional bridge between MCP and agent:// protocol."""

from .agent_to_mcp import AgentToMCPBridge
from .bridge import Bridge
from .converter import (
    agent_card_to_mcp_tools,
    capabilities_to_mcp_tools,
    capability_to_mcp_tool,
    mcp_tool_to_capability,
    mcp_tools_to_capabilities,
    mcp_tools_to_card_metadata,
)
from .mcp_to_agent import MCPToAgentBridge
from .server import BridgeServer
from .types import (
    AgentCapability,
    MCPJsonRpcRequest,
    MCPJsonRpcResponse,
    MCPTool,
    MCPToolCall,
    MCPToolInput,
    MCPToolResult,
)

__version__ = "0.1.0"

__all__ = [
    "MCPToAgentBridge",
    "AgentToMCPBridge",
    "Bridge",
    "BridgeServer",
    "MCPTool",
    "MCPToolInput",
    "MCPToolCall",
    "MCPToolResult",
    "MCPJsonRpcRequest",
    "MCPJsonRpcResponse",
    "AgentCapability",
    "mcp_tool_to_capability",
    "capability_to_mcp_tool",
    "mcp_tools_to_capabilities",
    "capabilities_to_mcp_tools",
    "agent_card_to_mcp_tools",
    "mcp_tools_to_card_metadata",
]
