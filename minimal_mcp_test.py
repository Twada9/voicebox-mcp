
# minimal_mcp_test.py
import asyncio
import sys
from mcp.server import Server
from mcp.server.stdio import stdio_server
from mcp.types import ListToolsResult, Tool, CallToolResult, TextContent

server = Server("test-server")

@server.list_tools()
async def list_tools():
    return ListToolsResult(tools=[
        Tool(name="hello", description="Say hello", inputSchema={"type": "object"})
    ])

@server.call_tool()
async def call_tool(name: str, arguments: dict):
    return CallToolResult(content=[TextContent(type="text", text="Hello from MCP!")])

async def main():
    async with stdio_server() as streams:
        await server.run(streams.read_stream, streams.write_stream, server.create_initialization_options())

if __name__ == "__main__":
    asyncio.run(main())
