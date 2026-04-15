import pytest
import json
from unittest.mock import AsyncMock


class TestMCPCallTool:
    """Tests para verificar tools/call."""

    @pytest.mark.asyncio
    async def test_call_tool_basic(self):
        """Verifica que puede llamar un tool."""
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
                                "content": [
                                    {"type": "text", "text": "Archivo indexado"}
                                ],
                                "isError": False,
                            },
                        }
                    ),
                ]
            )
        )

        client = MCPClient(mock_read, mock_write)
        await client.connect()
        result = await client.call_tool("index_pdf", {"pdf_path": "/test.pdf"})

        assert result["isError"] is False
        assert "content" in result
        assert result["content"][0]["type"] == "text"

    @pytest.mark.asyncio
    async def test_call_tool_with_arguments(self):
        """Verifica que puede pasar argumentos al tool."""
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
                                "content": [{"type": "text", "text": "25°C"}],
                                "isError": False,
                            },
                        }
                    ),
                ]
            )
        )

        client = MCPClient(mock_read, mock_write)
        await client.connect()
        result = await client.call_tool(
            "get_weather", {"location": "Madrid", "units": "metric"}
        )

        write_call = mock_write.write.call_args_list[1][0][0]
        params = json.loads(write_call)["params"]

        assert params["name"] == "get_weather"
        assert params["arguments"]["location"] == "Madrid"

    @pytest.mark.asyncio
    async def test_call_tool_error(self):
        """Verifica que maneja errores del tool."""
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
                                "content": [{"type": "text", "text": "File not found"}],
                                "isError": True,
                            },
                        }
                    ),
                ]
            )
        )

        client = MCPClient(mock_read, mock_write)
        await client.connect()
        result = await client.call_tool("index_pdf", {"pdf_path": "/nonexistent.pdf"})

        assert result["isError"] is True
