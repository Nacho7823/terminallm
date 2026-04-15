import pytest
import json
from unittest.mock import AsyncMock


class TestMCPConnection:
    """Tests para verificar conexión MCP (initialize handshake)."""

    @pytest.mark.asyncio
    async def test_initialize_handshake(self):
        """Verifica el handshake de initialize."""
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
                                "serverInfo": {
                                    "name": "test-server",
                                    "version": "1.0.0",
                                },
                            },
                        }
                    )
                ]
            )
        )

        client = MCPClient(mock_read, mock_write)
        await client.connect()

        write_call = mock_write.write.call_args[0][0]
        request_json = json.loads(write_call)

        assert request_json["jsonrpc"] == "2.0"
        assert request_json["method"] == "initialize"
        assert "params" in request_json
        assert "protocolVersion" in request_json["params"]
        assert "capabilities" in request_json["params"]
        assert "clientInfo" in request_json["params"]

    @pytest.mark.asyncio
    async def test_initialize_capabilities(self):
        """Verifica que recibe las capabilities del server."""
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
                                "capabilities": {"tools": {"listChanged": True}},
                                "serverInfo": {
                                    "name": "test-server",
                                    "version": "1.0.0",
                                },
                            },
                        }
                    )
                ]
            )
        )

        client = MCPClient(mock_read, mock_write)
        await client.connect()

        assert client.server_info.name == "test-server"
        assert client.capabilities.tools is not None
