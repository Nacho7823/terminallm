#!/usr/bin/env python
"""
Test script for MCP server (remote mode).
Usage: python testmcp.py
"""

import asyncio
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from mcp.client.sse import sse_client
import httpx


async def test_sse():
    """Test MCP server with SSE transport."""
    print("=" * 50)
    print("Testing MCP server with streamable-http transport")
    print("=" * 50)

    from mcp.client.streamable_http import streamable_http_client

    async with streamable_http_client("http://localhost:8000/mcp") as (
        read_stream,
        write_stream,
        _,
    ):
        async with ClientSession(read_stream, write_stream) as session:
            await session.initialize()

            print("\n--- List Tools ---")
            tools = await session.list_tools()
            for tool in tools.tools:
                print(f"  - {tool.name}: {tool.description}")

            print("\n--- List Resources ---")
            resources = await session.list_resources()
            for resource in resources.resources:
                print(f"  - {resource.uri}")

            print("\n--- Test get_pdf_info resource ---")
            result = await session.read_resource("pdf://sample.pdf")
            print(f"Result: {result.contents}")


async def test_stdio():
    """Test MCP server with stdio transport."""
    print("=" * 50)
    print("Testing MCP server with stdio transport")
    print("=" * 50)

    server_params = StdioServerParameters(
        command="/mnt/sda3/tmp/PageIndex/venv/bin/python",
        args=["/mnt/sda3/tmp/PageIndex/mcp_server.py"],
    )

    async with stdio_client(server_params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()

            print("\n--- List Tools ---")
            tools = await session.list_tools()
            for tool in tools.tools:
                print(f"  - {tool.name}: {tool.description}")

            print("\n--- List Resources ---")
            resources = await session.list_resources()
            for resource in resources.resources:
                print(f"  - {resource.uri}")

            print("\n--- Test get_pdf_info resource ---")
            result = await session.read_resource("pdf://sample.pdf")
            print(f"Result: {result.contents}")


async def main():
    if len(sys.argv) > 1 and sys.argv[1] == "--stdio":
        await test_stdio()
    else:
        print("Usage:")
        print(
            "  python testmcp.py          # Test SSE (requires server running with --http)"
        )
        print("  python testmcp.py --stdio  # Test stdio (spawns server)")
        print("\nTo start server in HTTP mode:")
        print("  python mcp_server.py --http")
        await test_sse()


if __name__ == "__main__":
    asyncio.run(main())
