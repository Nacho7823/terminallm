import json
import sys
import asyncio
import os
import readline
from typing import List, Dict
from rich.console import Console

history_file = os.path.expanduser("~/.openai-cli-history")
try:
    readline.read_history_file(history_file)
except FileNotFoundError:
    pass
readline.parse_and_bind("tab: complete")

from .services.commands import get_command_handler, handle_help
from .services.storage import Storage
from .services.llm import OpenAIClient, MockOpenAIClient
from .services.mcp import connect_to_mcp_server, get_all_tools, execute_tool


class CLI:
    def __init__(self):
        self.console = Console()
        self.storage = Storage()
        self.config = {}
        self.llm = None
        self.current_chat_name = "default"
        self.mcp_clients = {}
        self.running = True
        self.system_prompt = ""

    async def initialize(self) -> None:
        import asyncio

        self.config = await self.storage.load_config()

        base_url = self.config.get("base_url", "https://api.openai.com/v1")
        model = self.config.get("model", "gpt-4")
        api_key = self.config.get("api_key", "")
        self.system_prompt = self.config.get("system_prompt", "")

        if base_url != "https://api.openai.com/v1" or api_key:
            self.llm = OpenAIClient(
                api_key=api_key or "not-needed",
                base_url=base_url,
                model=model,
                system_prompt=self.system_prompt,
            )
        else:
            self.llm = MockOpenAIClient()

        for server in self.config.get("mcp_servers", []):
            name = server.get("name")
            server_type = server.get("type", "local")
            timeout = 10

            try:
                if server_type == "remote":
                    url = server.get("url")
                    if name and url:
                        from .services.mcp import connect_to_mcp_server_remote

                        client = await asyncio.wait_for(
                            connect_to_mcp_server_remote(name, url), timeout=timeout
                        )
                        self.mcp_clients[name] = client
                        self.console.print(
                            f"[green]Connected to MCP server: {name}[/green]"
                        )
                else:
                    cmd = server.get("command")
                    args = server.get("args", [])
                    if name and cmd:
                        client = await asyncio.wait_for(
                            connect_to_mcp_server(name, cmd, args), timeout=timeout
                        )
                        self.mcp_clients[name] = client
                        self.console.print(
                            f"[green]Connected to MCP server: {name}[/green]"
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

    async def _get_non_streaming_response(self, tools: List = None) -> Dict:
        response = await self.llm.chat(self.llm.messages, tools=tools)
        return response

    async def _handle_tool_calls(self, response: Dict) -> bool:
        """Returns True if tool calls were handled, False otherwise."""
        choice = response.get("choices", [{}])[0]
        message = choice.get("message", {})
        tool_calls = message.get("tool_calls", [])

        if not tool_calls:
            return False

        for tool_call in tool_calls:
            tool_name = tool_call["function"]["name"]
            tool_args = json.loads(tool_call["function"]["arguments"])
            tool_call_id = tool_call["id"]

            self.console.print(f"\n[dim]🔧 Calling tool: {tool_name}[/dim]")

            try:
                result = await execute_tool(tool_name, tool_args)
                self.console.print(
                    f"[dim]Result:[/dim] {result[:200]}{'...' if len(result) > 200 else ''}"
                )
                self.llm.add_tool_result(tool_call_id, result)
            except Exception as e:
                self.console.print(f"[red]Tool error: {e}[/red]")
                self.llm.add_tool_result(tool_call_id, f"Error: {str(e)}")

        return True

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
            tools = await get_all_tools()

            if not tools:
                self.console.print("[green]▸ Assistant:[/green] ", end="")
                use_streaming = self.config.get("streaming", True)

                if use_streaming:
                    try:
                        async for response in self.llm.chat_stream(self.llm.messages):
                            if response.get("choices"):
                                delta = response["choices"][0].get("delta", {})
                                chunk = delta.get("content", "")
                                if chunk:
                                    self.console.print(chunk, end="")
                        self.console.print()
                    except Exception as e:
                        self.console.print(
                            f"\n[yellow]Stream failed, falling back...[/yellow]"
                        )
                        response = await self._get_non_streaming_response()
                        content = (
                            response.get("choices", [{}])[0]
                            .get("message", {})
                            .get("content", "")
                        )
                        self.console.print(content)
                        if content:
                            self.llm.add_message("assistant", content)
                else:
                    response = await self._get_non_streaming_response()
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
        """Handle chat with tool support, including multiple tool call rounds."""
        max_rounds = 10
        use_streaming = self.config.get("streaming", True)

        for round_num in range(max_rounds):
            self.console.print("[green]▸ Assistant:[/green] ", end="")

            response_text = ""
            response = None

            if use_streaming:
                try:
                    async for resp in self.llm.chat_stream(
                        self.llm.messages, tools=tools
                    ):
                        response = resp
                        if resp.get("choices"):
                            delta = resp["choices"][0].get("delta", {})

                            content_chunk = delta.get("content", "")
                            if content_chunk:
                                response_text += content_chunk
                                self.console.print(content_chunk, end="")

                            tool_calls = (
                                resp["choices"][0]
                                .get("delta", {})
                                .get("tool_calls", [])
                            )
                            for tc in tool_calls:
                                fn = tc.get("function", {})
                                if fn.get("name"):
                                    self.console.print(
                                        f"\n[dim]🔧 Calling: {fn['name']}[/dim]",
                                        end="",
                                    )
                    self.console.print()
                except Exception as e:
                    self.console.print(
                        f"\n[yellow]Stream failed, falling back...[/yellow]"
                    )
                    response = await self._get_non_streaming_response(tools=tools)
            else:
                response = await self._get_non_streaming_response(tools=tools)
                msg = response.get("choices", [{}])[0].get("message", {})
                response_text = msg.get("content", "")
                self.console.print(response_text)

            if response:
                choice = response.get("choices", [{}])[0]
                message = choice.get("message", {})

                if response_text:
                    self.llm.add_message("assistant", response_text)

                tool_calls = message.get("tool_calls", [])
                if tool_calls:
                    for tool_call in tool_calls:
                        tool_name = tool_call["function"]["name"]
                        tool_args = json.loads(tool_call["function"]["arguments"])
                        tool_call_id = tool_call["id"]

                        try:
                            result = await execute_tool(tool_name, tool_args)
                            self.console.print(
                                f"\n[dim]✓ Result:[/dim] {result[:300]}{'...' if len(result) > 300 else ''}"
                            )
                            self.llm.add_tool_result(tool_call_id, result)
                        except Exception as e:
                            error_msg = f"Error: {str(e)}"
                            self.console.print(f"\n[red]✗ {error_msg}[/red]")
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
