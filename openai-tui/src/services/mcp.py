import json
import httpx
from typing import Any, Dict, List, Optional
from dataclasses import dataclass
import asyncio


@dataclass
class MCPTool:
    name: str
    description: str
    input_schema: Dict[str, Any]


@dataclass
class MCPCapabilities:
    tools: Optional[Dict[str, Any]] = None


@dataclass
class MCPServerInfo:
    name: str
    version: str


class MCPClient:
    PROTOCOL_VERSION = "2025-06-18"

    def __init__(
        self, read_stream: asyncio.StreamReader, write_stream: asyncio.StreamWriter
    ):
        self._read = read_stream
        self._write = write_stream
        self._request_id = 0
        self._connected = False
        self.capabilities: Optional[MCPCapabilities] = None
        self.server_info: Optional[MCPServerInfo] = None

    async def connect(self) -> None:
        self._request_id = 1
        request = self._build_request(
            "initialize",
            {
                "protocolVersion": self.PROTOCOL_VERSION,
                "capabilities": {},
                "clientInfo": {"name": "openai-tui", "version": "0.1.0"},
            },
        )
        self._write.write((json.dumps(request) + "\n").encode())
        await self._write.drain()

        response = await self._read.readline()
        response_json = json.loads(response)

        if "error" in response_json:
            raise Exception(response_json["error"])

        result = response_json["result"]
        self.capabilities = MCPCapabilities(**result.get("capabilities", {}))
        self.server_info = MCPServerInfo(**result["serverInfo"])
        self._connected = True

    async def list_tools(self) -> List[MCPTool]:
        if not self._connected:
            await self.connect()

        request = self._build_request("tools/list", {})
        self._write.write((json.dumps(request) + "\n").encode())
        await self._write.drain()

        response = await self._read.readline()
        response_json = json.loads(response)

        if "error" in response_json:
            raise Exception(response_json["error"])

        tools_data = response_json["result"]["tools"]
        return [
            MCPTool(
                name=t["name"],
                description=t["description"],
                input_schema=t.get("inputSchema", {}),
            )
            for t in tools_data
        ]

    async def call_tool(
        self,
        name: str,
        arguments: Dict[str, Any],
    ) -> Dict[str, Any]:
        if not self._connected:
            await self.connect()

        request = self._build_request(
            "tools/call",
            {"name": name, "arguments": arguments},
        )
        self._write.write((json.dumps(request) + "\n").encode())
        await self._write.drain()

        response = await self._read.readline()
        response_json = json.loads(response)

        if "error" in response_json:
            raise Exception(response_json["error"])

        return response_json["result"]

    def _build_request(self, method: str, params: Dict[str, Any]) -> Dict[str, Any]:
        request = {
            "jsonrpc": "2.0",
            "id": self._request_id,
            "method": method,
            "params": params,
        }
        self._request_id += 1
        return request

    async def close(self) -> None:
        if self._write:
            self._write.close()
            await self._write.wait_for_closed()


class MCPClientRemote:
    PROTOCOL_VERSION = "2025-06-18"

    def __init__(self, url: str):
        self.url = url
        self._http_client: Optional[httpx.AsyncClient] = None
        self._connected = False
        self.capabilities: Optional[MCPCapabilities] = None
        self.server_info: Optional[MCPServerInfo] = None

    async def connect(self) -> None:
        self._http_client = httpx.AsyncClient(timeout=30.0)

        response = await self._http_client.post(
            self.url,
            json={
                "jsonrpc": "2.0",
                "id": 0,
                "method": "initialize",
                "params": {
                    "protocolVersion": self.PROTOCOL_VERSION,
                    "capabilities": {},
                    "clientInfo": {"name": "openai-tui", "version": "0.1.0"},
                },
            },
        )
        response.raise_for_status()
        response_json = response.json()

        if "error" in response_json:
            raise Exception(response_json["error"])

        result = response_json["result"]
        self.capabilities = MCPCapabilities(**result.get("capabilities", {}))
        self.server_info = MCPServerInfo(**result["serverInfo"])
        self._connected = True

    async def list_tools(self) -> List[MCPTool]:
        if not self._connected:
            await self.connect()

        response = await self._http_client.post(
            self.url,
            json={
                "jsonrpc": "2.0",
                "id": 1,
                "method": "tools/list",
                "params": {},
            },
        )
        response.raise_for_status()
        response_json = response.json()

        if "error" in response_json:
            raise Exception(response_json["error"])

        tools_data = response_json["result"]["tools"]
        return [
            MCPTool(
                name=t["name"],
                description=t["description"],
                input_schema=t.get("inputSchema", {}),
            )
            for t in tools_data
        ]

    async def call_tool(
        self,
        name: str,
        arguments: Dict[str, Any],
    ) -> Dict[str, Any]:
        if not self._connected:
            await self.connect()

        response = await self._http_client.post(
            self.url,
            json={
                "jsonrpc": "2.0",
                "id": 2,
                "method": "tools/call",
                "params": {"name": name, "arguments": arguments},
            },
        )
        response.raise_for_status()
        response_json = response.json()

        if "error" in response_json:
            raise Exception(response_json["error"])

        return response_json["result"]

    async def close(self) -> None:
        if self._http_client:
            await self._http_client.aclose()


MCPCLIENTS: Dict[str, MCPClient] = {}


async def connect_to_mcp_server(
    name: str,
    command: str,
    args: List[str] = None,
) -> MCPClient:
    process = await asyncio.create_subprocess_exec(
        command,
        *(args or []),
        stdin=asyncio.subprocess.PIPE,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )

    client = MCPClient(process.stdout, process.stdin)
    await client.connect()
    MCPCLIENTS[name] = client
    return client


async def connect_to_mcp_server_remote(
    name: str,
    url: str,
) -> MCPClientRemote:
    client = MCPClientRemote(url)
    await client.connect()
    MCPCLIENTS[name] = client
    return client


async def disconnect_mcp_server(name: str) -> None:
    if name in MCPCLIENTS:
        await MCPCLIENTS[name].close()
        del MCPCLIENTS[name]


def get_mcp_client(name: str) -> Optional[Any]:
    return MCPCLIENTS.get(name)


async def list_mcp_servers() -> List[str]:
    return list(MCPCLIENTS.keys())


async def get_all_tools() -> List[Dict[str, Any]]:
    all_tools = []
    for name, client in MCPCLIENTS.items():
        try:
            tools = await client.list_tools()
            for tool in tools:
                all_tools.append(
                    {
                        "type": "function",
                        "function": {
                            "name": tool.name,
                            "description": tool.description,
                            "parameters": tool.input_schema,
                        },
                    }
                )
        except Exception:
            pass
    return all_tools


async def execute_tool(tool_name: str, arguments: Dict[str, Any]) -> str:
    for name, client in MCPCLIENTS.items():
        try:
            result = await client.call_tool(tool_name, arguments)
            content = result.get("content", [])
            if isinstance(content, list):
                return "\n".join(c.get("text", "") for c in content if c.get("text"))
            return str(content)
        except Exception:
            continue
    raise Exception(f"Tool '{tool_name}' not found")
