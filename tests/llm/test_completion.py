import pytest
from unittest.mock import AsyncMock, patch


class TestLLMCompletion:
    """Tests para verificar completado (respuesta del modelo)."""

    @pytest.mark.asyncio
    async def test_create_completion(self):
        """Verifica que puede crear un completado."""
        from src.llm.models import OpenAICompatClient

        client = OpenAICompatClient(
            api_key="test-key", base_url="http://localhost:8000/v1"
        )

        mock_response = {
            "id": "chatcmpl-123",
            "model": "gpt-4",
            "choices": [
                {
                    "message": {
                        "role": "assistant",
                        "content": "Hola, soy un asistente.",
                    },
                    "finish_reason": "stop",
                }
            ],
        }

        with patch.object(
            client, "_make_request", new_callable=AsyncMock
        ) as mock_request:
            mock_request.return_value = mock_response
            result = await client.chat.completions.create(
                model="gpt-4",
                messages=[{"role": "user", "content": "Hola"}],
            )
            assert result.choices[0].message.content == "Hola, soy un asistente."

    @pytest.mark.asyncio
    async def test_completion_with_tools(self):
        """Verifica que puede enviar tools y recibir tool_calls."""
        from src.llm.models import OpenAICompatClient

        client = OpenAICompatClient(
            api_key="test-key", base_url="http://localhost:8000/v1"
        )

        mock_response = {
            "id": "chatcmpl-123",
            "model": "gpt-4",
            "choices": [
                {
                    "message": {
                        "role": "assistant",
                        "tool_calls": [
                            {
                                "id": "call_123",
                                "type": "function",
                                "function": {
                                    "name": "get_weather",
                                    "arguments": '{"city": "Madrid"}',
                                },
                            }
                        ],
                    },
                    "finish_reason": "tool_calls",
                }
            ],
        }

        with patch.object(
            client, "_make_request", new_callable=AsyncMock
        ) as mock_request:
            mock_request.return_value = mock_response
            result = await client.chat.completions.create(
                model="gpt-4",
                messages=[{"role": "user", "content": "Dame el clima de Madrid"}],
                tools=[
                    {
                        "type": "function",
                        "function": {
                            "name": "get_weather",
                            "description": "Obtiene el clima",
                            "parameters": {
                                "type": "object",
                                "properties": {"city": {"type": "string"}},
                                "required": ["city"],
                            },
                        },
                    }
                ],
            )
            assert len(result.choices[0].message.tool_calls) == 1
            assert (
                result.choices[0].message.tool_calls[0].function.name == "get_weather"
            )
