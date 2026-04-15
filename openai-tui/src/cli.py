import json
import sys
import asyncio
import os
import readline
from typing import List, Dict, Optional
from rich.console import Console

_PROJECT_ROOT = os.path.dirname(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
)
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)

from src.llm.models import OpenAICompatClient
from src.mcp.client import MCPStdioClient, MCPTool

history_file = os.path.expanduser("~/.openai-cli-history")
try:
    readline.read_history_file(history_file)
except FileNotFoundError:
    pass
readline.parse_and_bind("tab: complete")

from openai_tui.src.services.commands import get_command_handler
from openai_tui.src.services.storage import Storage


class MCPClientManager:
    def __init__(self):
        self._clients: Dict[str, MCPStdioClient] = {}

    async def connect(self, name: str, command: str, args: List[str]) -> MCPStdioClient:
        client = MCPStdioClient(command, args)
        await client.connect()
        self._clients[name] = client
        return client

    def disconnect(self, name: str) -> None:
        if name in self._clients:
            del self._clients[name]

    async def list_tools(self) -> List[Dict]:
        all_tools = []
        for name, client in self._clients.items():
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

    async def call_tool(self, name: str, arguments: Dict) -> str:
        for client_name, client in self._clients.items():
            try:
                result = await client.call_tool(name, arguments)
                content = result.get("content", [])
                if isinstance(content, list):
                    return "\n".join(
                        c.get("text", "") for c in content if c.get("text")
                    )
                return str(content)
            except Exception:
                continue
        raise Exception(f"Tool '{name}' not found")


class LLMClient:
    def __init__(
        self, api_key: str, base_url: str, model: str, system_prompt: str = ""
    ):
        self._client = OpenAICompatClient(api_key=api_key, base_url=base_url)
        self._model = model
        self._system_prompt = system_prompt
        self._messages: List[Dict] = []

    async def initialize(self):
        await self._client.connect()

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

    @property
    def messages(self) -> List[Dict]:
        msgs = self._messages.copy()
        if self._system_prompt:
            msgs.insert(0, {"role": "system", "content": self._system_prompt})
        return msgs

    async def chat(self, tools: Optional[List[Dict]] = None) -> Dict:
        msgs = self.messages
        completion = await self._client.chat.completions.create(
            model=self._model,
            messages=msgs,
            tools=tools,
        )
        return completion.model_dump()

    async def chat_stream(self, tools: Optional[List[Dict]] = None):
        pass


class CLI:
    def __init__(self):
        self.console = Console()
        self.storage = Storage()
        self.config = {}
        self.llm: Optional[LLMClient] = None
        self.current_chat_name = "default"
        self.mcp = MCPClientManager()
        self.running = True

    async def initialize(self) -> None:
        self.config = await self.storage.load_config()

        base_url = self.config.get("base_url", "https://api.openai.com/v1")
        model = self.config.get("model", "gpt-4")
        api_key = self.config.get("api_key", "")
        system_prompt = self.config.get("system_prompt", "")

        self.llm = LLMClient(
            api_key=api_key or "not-needed",
            base_url=base_url,
            model=model,
            system_prompt=system_prompt,
        )
        await self.llm.initialize()

        for server in self.config.get("mcp_servers", []):
            name = server.get("name")
            server_type = server.get("type", "local")
            timeout = 10

            try:
                if server_type == "local":
                    cmd = server.get("command")
                    args = server.get("args", [])
                    if name and cmd:
                        await asyncio.wait_for(
                            self.mcp.connect(name, cmd, args), timeout=timeout
                        )
                        self.console.print(
                            f"[green]Connected to MCP server: {name}[/green]"
                        )
                elif server_type == "remote":
                    self.console.print(
                        f"[yellow]Remote MCP not yet implemented[/yellow]"
                    )
            except asyncio.TimeoutError:
                self.console.print(
                    f"[yellow]Timeout connecting to {name} (took > {timeout}s)[/yellow]"
                )
            except Exception as e:
                self.console.print(f"[yellow]Failed to connect to {name}: {e}[/yellow]")

    def print_welcome(self) -> None:
        self.console.print("""
[bold cyan]╔══════════════════════════════════════════╗[/bold cyan]
[bold cyan]║         OpenAI CLI v0.1.0                ║[/bold cyan]
[bold cyan]╚══════════════════════════════════════════╝[/bold cyan]
""")

        base_url = self.config.get("base_url", "https://api.openai.com/v1")
        api_key = self.config.get("api_key", "")
        model = self.config.get("model", "gpt-4")
        mcp_count = len(self.config.get("mcp_servers", []))

        self.console.print(f"[dim]Model:[/dim] {model}")
        self.console.print(f"[dim]Base URL:[/dim] {base_url}")
        self.console.print(
            f"[dim]Streaming:[/dim] {self.config.get('streaming', True)}"
        )
        self.console.print(f"[dim]MCP Servers:[/dim] {mcp_count}")

        if base_url == "https://api.openai.com/v1" and not api_key:
            self.console.print("\n[yellow]No API key configured.[/yellow]")
            self.console.print(
                "[dim]Set it with:[/dim] [cyan]/config set api_key sk-...[/cyan]"
            )

        self.console.print("\n[dim]Type /help for commands[/dim]")
        self.console.print("[dim]Press Ctrl+C or /quit to exit[/dim]\n")

    async def process_input(self, user_input: str) -> None:
        user_input = user_input.strip()
        if not user_input:
            return

        if user_input.startswith("/"):
            parts = user_input.split()
            command = parts[0]
            args = parts[1:]

            handler = get_command_handler(command)
            if handler:
                try:
                    result = await handler(self, args)
                    self.console.print(result)
                except Exception as e:
                    self.console.print(f"[red]Error: {e}[/red]")
            else:
                self.console.print(f"[red]Unknown command: {command}[/red]")
                self.console.print("[dim]Type /help for available commands[/dim]")
            return

        if not self.llm:
            self.console.print(
                "[yellow]No LLM client configured. Set API key with /config set api_key=...[/yellow]"
            )
            return

        self.console.print(f"[cyan]▸ You:[/cyan] {user_input}")

        try:
            self.llm.add_message("user", user_input)
            tools = await self.mcp.list_tools()

            if not tools:
                self.console.print("[green]▸ Assistant:[/green] ", end="")
                use_streaming = self.config.get("streaming", True)

                if use_streaming:
                    self.console.print(
                        "[yellow](streaming not yet implemented)[/yellow]"
                    )

                response = await self.llm.chat()
                content = (
                    response.get("choices", [{}])[0]
                    .get("message", {})
                    .get("content", "")
                )
                self.console.print(content)
                if content:
                    self.llm.add_message("assistant", content)
            else:
                await self._chat_with_tools(tools)

        except Exception as e:
            self.console.print(f"\n[red]▸ Error:[/red] {str(e)}")

    async def _chat_with_tools(self, tools: List) -> None:
        max_rounds = 10

        for round_num in range(max_rounds):
            response = await self.llm.chat(tools=tools)

            choice = response.get("choices", [{}])[0]
            message = choice.get("message", {})

            response_text = message.get("content", "") or ""
            tool_calls = message.get("tool_calls", []) or []

            if response_text:
                self.console.print("[green]▸ Assistant:[/green]")
                self.console.print(response_text)
                self.llm.add_message("assistant", response_text)

            if tool_calls:
                for tc in tool_calls:
                    tool_name = tc["function"]["name"]
                    tool_args = json.loads(tc["function"]["arguments"])
                    tool_call_id = tc["id"]

                    self.console.print(f"\n[dim]🔧 Calling: {tool_name}[/dim]")
                    try:
                        result = await self.mcp.call_tool(tool_name, tool_args)
                        self.console.print(
                            f"[dim]✓ Result:[/dim] {result[:500]}{'...' if len(result) > 500 else ''}"
                        )
                        self.llm.add_tool_result(tool_call_id, result)
                    except Exception as e:
                        error_msg = f"Error: {str(e)}"
                        self.console.print(f"[red]✗ {error_msg}[/red]")
                        self.llm.add_tool_result(tool_call_id, error_msg)
                continue

            break

    async def run(self) -> None:
        await self.initialize()
        self.print_welcome()

        while self.running:
            try:
                user_input = await asyncio.get_event_loop().run_in_executor(
                    None, lambda: input("\n> ")
                )

                if user_input.lower() in ("exit", "quit", "/exit"):
                    self.running = False
                    continue

                await self.process_input(user_input)

            except EOFError:
                break
            except KeyboardInterrupt:
                self.running = False
                continue

        self.console.print("\n[dim]Goodbye![/dim]")
        try:
            readline.write_history_file(history_file)
        except Exception:
            pass


async def run_cli() -> None:
    cli = CLI()
    await cli.run()
