import pytest
from unittest.mock import AsyncMock, patch


class TestLLMConnection:
    """Tests para verificar conexión al proveedor LLM."""

    @pytest.mark.asyncio
    async def test_connection_to_provider(self):
        """Verifica que se puede conectar al proveedor."""
        from src.llm.models import OpenAICompatClient

        client = OpenAICompatClient(
            api_key="test-key", base_url="http://localhost:8000/v1"
        )

        with patch.object(
            client, "_make_request", new_callable=AsyncMock
        ) as mock_request:
            mock_request.return_value = {
                "id": "test-id",
                "model": "gpt-4",
                "choices": [],
            }
            result = await client.connect()
            assert result is not None

    @pytest.mark.asyncio
    async def test_connection_with_invalid_key(self):
        """Verifica que rechaza API key inválida."""
        from src.llm.models import OpenAICompatClient

        client = OpenAICompatClient(api_key=None, base_url="http://localhost:8000/v1")

        with pytest.raises(ValueError, match="api_key es requerido"):
            await client.connect()
