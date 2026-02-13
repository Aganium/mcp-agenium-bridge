"""Type definitions for the MCP-Agenium bridge."""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# MCP Types (JSON-RPC based)
# ---------------------------------------------------------------------------

class MCPToolInput(BaseModel):
    """JSON Schema for a tool's input parameters."""
    type: str = "object"
    properties: Dict[str, Any] = Field(default_factory=dict)
    required: List[str] = Field(default_factory=list)


class MCPTool(BaseModel):
    """An MCP tool definition."""
    name: str
    description: str = ""
    inputSchema: MCPToolInput = Field(default_factory=MCPToolInput)


class MCPToolCall(BaseModel):
    """A request to call an MCP tool."""
    name: str
    arguments: Dict[str, Any] = Field(default_factory=dict)


class MCPToolResult(BaseModel):
    """Result from calling an MCP tool."""
    content: List[Dict[str, Any]] = Field(default_factory=list)
    isError: bool = False


class MCPJsonRpcRequest(BaseModel):
    """JSON-RPC 2.0 request for MCP."""
    jsonrpc: str = "2.0"
    id: int | str
    method: str
    params: Dict[str, Any] = Field(default_factory=dict)


class MCPJsonRpcResponse(BaseModel):
    """JSON-RPC 2.0 response for MCP."""
    jsonrpc: str = "2.0"
    id: int | str | None = None
    result: Optional[Any] = None
    error: Optional[Dict[str, Any]] = None


# ---------------------------------------------------------------------------
# Agent Card Capability (maps to MCP tools)
# ---------------------------------------------------------------------------

class AgentCapability(BaseModel):
    """A capability exposed by an agent, mapping to an MCP tool."""
    name: str
    description: str = ""
    parameters: Dict[str, Any] = Field(default_factory=dict)
    required_params: List[str] = Field(default_factory=list)
