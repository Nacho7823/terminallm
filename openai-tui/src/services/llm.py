import json
from typing import Optional, List, Dict, Any, AsyncIterator
import httpx


class OpenAIClient:
    def __init__(
        self,
        api_key: str,
        base_url: str = "https://api.openai.com/v1",
        model: str = "gpt-4",
        timeout: float = 60.0,
        system_prompt: str = "",
    ):
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.timeout = timeout
        self.system_prompt = system_prompt
        self._http_client: Optional[httpx.AsyncClient] = None
        self._messages: List[Dict[str, str]] = []

    def _build_messages(
        self, messages: List[Dict[str, str]] = None
    ) -> List[Dict[str, str]]:
        msgs = messages if messages is not None else self._messages
        if self.system_prompt:
            return [{"role": "system", "content": self.system_prompt}] + msgs
        return msgs

    @property
    def messages(self) -> List[Dict[str, str]]:
        return self._messages

    async def connect(self) -> None:
        headers = {}
        if self.api_key and self.api_key != "not-needed":
            headers["Authorization"] = f"Bearer {self.api_key}"
        self._http_client = httpx.AsyncClient(
            base_url=self.base_url,
            headers=headers,
            timeout=self.timeout,
        )

    async def close(self) -> None:
        if self._http_client:
            await self._http_client.aclose()
            self._http_client = None

    async def chat(
        self,
        messages: List[Dict[str, str]] = None,
        tools: Optional[List[Dict[str, Any]]] = None,
        temperature: float = 0.7,
        max_tokens: Optional[int] = None,
        stream: bool = False,
    ) -> Dict[str, Any]:
        if not self._http_client:
            await self.connect()

        msgs = self._build_messages(messages)

        payload = {
            "model": self.model,
            "messages": msgs,
            "temperature": temperature,
            "stream": stream,
        }
        if tools:
            payload["tools"] = tools
        if max_tokens:
            payload["max_tokens"] = max_tokens

        response = await self._http_client.request(
            "POST",
            "chat/completions",
            json=payload,
        )
        response.raise_for_status()
        return response.json()

    async def chat_stream(
        self,
        messages: List[Dict[str, str]] = None,
        tools: Optional[List[Dict[str, Any]]] = None,
        temperature: float = 0.7,
    ) -> AsyncIterator[Dict[str, Any]]:
        if not self._http_client:
            await self.connect()

        msgs = self._build_messages(messages)

        payload = {
            "model": self.model,
            "messages": msgs,
            "temperature": temperature,
            "stream": True,
        }
        if tools:
            payload["tools"] = tools

        async with self._http_client.stream(
            "POST",
            "chat/completions",
            json=payload,
        ) as response:
            response.raise_for_status()
            async for line in response.aiter_lines():
                line = line.strip()
                if not line or not line.startswith("data: "):
                    continue
                data = line[6:]
                if data == "[DONE]":
                    break
                try:
                    yield json.loads(data)
                except json.JSONDecodeError:
                    continue

    def add_message(self, role: str, content: str) -> None:
        self._messages.append({"role": role, "content": content})

    def add_tool_call(self, tool_call_id: str, name: str, arguments: str) -> None:
        self._messages.append(
            {
                "role": "assistant",
                "tool_calls": [
                    {
                        "id": tool_call_id,
                        "type": "function",
                        "function": {
                            "name": name,
                            "arguments": arguments,
                        },
                    }
                ],
            }
        )

    def add_tool_result(self, tool_call_id: str, content: str) -> None:
        self._messages.append(
            {
                "role": "tool",
                "tool_call_id": tool_call_id,
                "content": content,
            }
        )

    def clear_messages(self) -> None:
        self._messages.clear()

    def load_messages(self, messages: List[Dict[str, str]]) -> None:
        self._messages = messages


class MockOpenAIClient:
    def __init__(self, api_key: str = "", model: str = "gpt-4"):
        self.api_key = api_key
        self.model = model
        self._messages: List[Dict[str, str]] = []

    @property
    def messages(self) -> List[Dict[str, str]]:
        return self._messages

    async def chat(
        self,
        messages: List[Dict[str, str]],
        tools: Optional[List[Dict[str, Any]]] = None,
        temperature: float = 0.7,
        max_tokens: Optional[int] = None,
    ) -> Dict[str, Any]:
        last_message = messages[-1]["content"] if messages else ""
        return {
            "id": "mock-" + str(len(self._messages)),
            "model": self.model,
            "choices": [
                {
                    "message": {
                        "role": "assistant",
                        "content": f"Mock response: {last_message}",
                    },
                    "finish_reason": "stop",
                }
            ],
        }

    def add_message(self, role: str, content: str) -> None:
        self._messages.append({"role": role, "content": content})

    def add_tool_result(self, tool_call_id: str, content: str) -> None:
        self._messages.append(
            {
                "role": "tool",
                "tool_call_id": tool_call_id,
                "content": content,
            }
        )

    def clear_messages(self) -> None:
        self._messages.clear()
