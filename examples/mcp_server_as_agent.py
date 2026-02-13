"""Example: Expose an MCP server as an agent:// endpoint.

This wraps the MCP filesystem server so it's accessible via agent://filesystem.tools
"""

import asyncio
from mcp_agenium import MCPToAgentBridge


async def main():
    bridge = MCPToAgentBridge(
        mcp_server="npx @modelcontextprotocol/server-filesystem /tmp",
        agent_name="filesystem",
        agent_domain="tools",
        description="Filesystem access via MCP, exposed as an agent",
    )

    print("Starting MCP→agent bridge...")
    print("Agent will be accessible at: agent://filesystem.tools")
    print("HTTP endpoint: http://localhost:8080")
    print("Agent card: http://localhost:8080/.well-known/agent.json")

    await bridge.start(port=8080)


if __name__ == "__main__":
    asyncio.run(main())
