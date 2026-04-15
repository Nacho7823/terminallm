import pytest
from unittest.mock import AsyncMock, patch


class TestLLMConversation:
    """Tests para verificar conversación multi-ronda."""

    @pytest.mark.asyncio
    async def test_conversation_history(self):
        """Verifica que el historial se mantiene entre mensajes."""
        from src.llm.models import OpenAICompatClient

        client = OpenAICompatClient(
            api_key="test-key", base_url="http://localhost:8000/v1"
        )

        responses = [
            {
                "id": "chatcmpl-1",
                "model": "gpt-4",
                "choices": [
                    {
                        "message": {"role": "assistant", "content": "Hola!"},
                        "finish_reason": "stop",
                    }
                ],
            },
            {
                "id": "chatcmpl-2",
                "model": "gpt-4",
                "choices": [
                    {
                        "message": {"role": "assistant", "content": "Gracias!"},
                        "finish_reason": "stop",
                    }
                ],
            },
        ]

        call_count = 0

        async def mock_request(method, endpoint, **kwargs):
            nonlocal call_count
            result = responses[call_count]
            call_count += 1
            return result

        with patch.object(client, "_make_request", side_effect=mock_request):
            await client.chat.completions.create(
                model="gpt-4",
                messages=[{"role": "user", "content": "Hola"}],
            )
            await client.chat.completions.create(
                model="gpt-4",
                messages=[{"role": "user", "content": "Gracias"}],
            )

            messages = client.chat.completions.messages
            assert len(messages) == 4

    @pytest.mark.asyncio
    async def test_conversation_clear(self):
        """Verifica que se puede limpiar el historial."""
        from src.llm.models import OpenAICompatClient

        client = OpenAICompatClient(
            api_key="test-key", base_url="http://localhost:8000/v1"
        )

        with patch.object(
            client, "_make_request", new_callable=AsyncMock
        ) as mock_request:
            mock_request.return_value = {
                "id": "chatcmpl-1",
                "model": "gpt-4",
                "choices": [
                    {
                        "message": {"role": "assistant", "content": "Hola!"},
                        "finish_reason": "stop",
                    }
                ],
            }
            await client.chat.completions.create(
                model="gpt-4",
                messages=[{"role": "user", "content": "Hola"}],
            )
            assert len(client.chat.completions.messages) == 2

            client.chat.completions.clear()

            assert len(client.chat.completions.messages) == 0
