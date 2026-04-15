import pytest
import asyncio
import json
from unittest.mock import AsyncMock


class TestMCPListTools:
    """Tests para verificar tools/list."""

    @pytest.mark.asyncio
    async def test_list_tools_basic(self):
        """Verifica que puede listar tools."""
        from src.mcp.client import MCPClient

        mock_read = AsyncMock()
        mock_write = AsyncMock()

        mock_read.read = AsyncMock(
            side_effect=iter(
                [
                    json.dumps(
                        {
                            "jsonrpc": "2.0",
                            "id": 1,
                            "result": {
                                "protocolVersion": "2025-06-18",
                                "capabilities": {"tools": {}},
                                "serverInfo": {"name": "test", "version": "1.0.0"},
                            },
                        }
                    ),
                    json.dumps(
                        {
                            "jsonrpc": "2.0",
                            "id": 2,
                            "result": {
                                "tools": [
                                    {
                                        "name": "index_pdf",
                                        "description": "Index a PDF document",
                                        "inputSchema": {
                                            "type": "object",
                                            "properties": {
                                                "pdf_path": {"type": "string"}
                                            },
                                            "required": ["pdf_path"],
                                        },
                                    }
                                ]
                            },
                        }
                    ),
                ]
            )
        )

        client = MCPClient(mock_read, mock_write)
        await client.connect()
        tools = await client.list_tools()

        assert len(tools) == 1
        assert tools[0].name == "index_pdf"

    @pytest.mark.asyncio
    async def test_list_tools_multiple(self):
        """Verifica que puede listar múltiples tools."""
        from src.mcp.client import MCPClient

        mock_read = AsyncMock()
        mock_write = AsyncMock()

        mock_read.read = AsyncMock(
            side_effect=iter(
                [
                    json.dumps(
                        {
                            "jsonrpc": "2.0",
                            "id": 1,
                            "result": {
                                "protocolVersion": "2025-06-18",
                                "capabilities": {},
                                "serverInfo": {"name": "test", "version": "1.0.0"},
                            },
                        }
                    ),
                    json.dumps(
                        {
                            "jsonrpc": "2.0",
                            "id": 2,
                            "result": {
                                "tools": [
                                    {"name": "index_pdf", "description": "PDF index"},
                                    {
                                        "name": "index_markdown",
                                        "description": "Markdown index",
                                    },
                                    {
                                        "name": "get_pdf_info",
                                        "description": "Get PDF info",
                                    },
                                ]
                            },
                        }
                    ),
                ]
            )
        )

        client = MCPClient(mock_read, mock_write)
        await client.connect()
        tools = await client.list_tools()

        assert len(tools) == 3
        names = [t.name for t in tools]
        assert "index_pdf" in names
        assert "index_markdown" in names
        assert "get_pdf_info" in names
