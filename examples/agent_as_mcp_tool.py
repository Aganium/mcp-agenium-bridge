"""Example: Use agent:// agents as MCP tools.

Discovers agent capabilities and presents them as MCP-compatible tools
that can be used by LLMs through the MCP protocol.
"""

import asyncio
import json
from mcp_agenium import AgentToMCPBridge


async def main():
    # Create bridge for specific agents
    bridge = AgentToMCPBridge(
        agents=[
            "agent://search.agenium",
            "agent://weather.agenium",
        ]
    )

    # Discover tools
    print("Discovering agent tools...")
    tools = await bridge.get_tools()

    print(f"\nFound {len(tools)} MCP tools:")
    for tool in tools:
        print(f"  - {tool.name}: {tool.description}")
        print(f"    Schema: {json.dumps(tool.inputSchema.model_dump(), indent=2)}")

    # Call a tool
    if tools:
        print(f"\nCalling first tool: {tools[0].name}")
        result = await bridge.call_tool(tools[0].name, {"message": "Hello from MCP!"})
        print(f"Result: {result.model_dump_json(indent=2)}")


if __name__ == "__main__":
    asyncio.run(main())
