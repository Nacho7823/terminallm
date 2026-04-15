import json
from typing import Any, Dict, List, Optional, AsyncIterator
from dataclasses import dataclass, field


@dataclass
class MCPTool:
    name: str
    description: str
    input_schema: Dict[str, Any]


@dataclass
class MCPCapabilities:
    tools: Optional[Dict[str, Any]] = None
    resources: Optional[Dict[str, Any]] = None


@dataclass
class MCPServerInfo:
    name: str
    version: str


class MCPClient:
    PROTOCOL_VERSION = "2025-06-18"

    def __init__(
        self,
        read_stream: AsyncIterator[bytes],
        write_stream: Any,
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
                "clientInfo": {"name": "openai-client-lib", "version": "0.1.0"},
            },
        )
        await self._write.write(json.dumps(request) + "\n")

        response = await self._read.read()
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
        await self._write.write(json.dumps(request) + "\n")

        response = await self._read.read()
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
        await self._write.write(json.dumps(request) + "\n")

        response = await self._read.read()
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


class StdinWrapper:
    def __init__(self, process):
        self._stdin = process.stdin

    async def write(self, data: str) -> None:
        self._stdin.write(data.encode())
        self._stdin.flush()


class StdoutReader:
    def __init__(self, process):
        self._stdout = process.stdout

    async def read(self) -> str:
        return self._stdout.readline().decode()


class MCPStdioClient(MCPClient):
    def __init__(self, command: str, args: List[str] = None):
        from subprocess import Popen, PIPE

        self._process = Popen(
            [command] + (args or []),
            stdin=PIPE,
            stdout=PIPE,
            stderr=PIPE,
        )

        super().__init__(StdoutReader(self._process), StdinWrapper(self._process))
