import json
import asyncio
import shlex
from typing import Dict, Callable, List, Any, Optional
from .mcp import (
    connect_to_mcp_server,
    connect_to_mcp_server_remote,
    disconnect_mcp_server,
    list_mcp_servers,
    get_mcp_client,
    MCPTool,
)


def mask_api_key(key: str) -> str:
    if len(key) <= 8:
        return "*" * len(key)
    return key[:4] + "*" * (len(key) - 8) + key[-4:]


async def handle_help(app_ref, args: List[str] = None) -> str:
    return """
[cyan]Available Commands:[/cyan]

[b]Navigation[/b]
  /new                     Start a new conversation
  /sessions                List saved sessions
  /sessions load <name>   Load a session
  /save [name]            Save current session
  /clear                   Clear conversation

[b]Configuration[/b]
  /config                  Show/edit configuration
  /config set <key> <val>  Set a value (see /config for keys)
  /model                   Show/change model
  /system_prompt           Show/change system prompt

[b]MCP Servers[/b]
  /mcp                     List connected servers
  /mcp add local <name> <cmd> [args...]  Add local server
  /mcp add remote <name> <url>           Add remote server
  /mcp remove <name>       Remove a server

[b]Tools[/b]
  /tools                   List available tools
  /tools run <name> <args> Execute a tool

[b]Other[/b]
  /help                    Show this help
  /quit, /exit             Exit
"""


async def handle_new(app_ref, args: List[str]) -> str:
    app_ref.llm.clear_messages()
    app_ref.current_chat_name = "default"
    return "[green]Started new conversation[/green]"


async def handle_config(app_ref, args: List[str]) -> str:
    VALID_KEYS = {
        "api_key": "api_key",
        "apikey": "api_key",
        "key": "api_key",
        "base_url": "base_url",
        "url": "base_url",
        "baseurl": "base_url",
        "model": "model",
        "temperature": "temperature",
        "temp": "temperature",
        "stream": "streaming",
        "streaming": "streaming",
    }

    def get_display(key: str) -> str:
        val = app_ref.config.get(key, "")
        if key == "api_key":
            return mask_api_key(val) if val else "(not set)"
        return str(val) if val else "(not set)"

    if not args:
        lines = ["[cyan]Configuration:[/cyan]", ""]
        lines.append(f"  1. api_key     = {get_display('api_key')}")
        lines.append(f"  2. base_url   = {get_display('base_url')}")
        lines.append(f"  3. model      = {get_display('model')}")
        lines.append(f"  4. temperature = {get_display('temperature')}")
        lines.append(f"  5. streaming   = {app_ref.config.get('streaming', True)}")
        lines.append("")
        lines.append("[dim]Examples:[/dim]")
        lines.append("  /config set api_key sk-...")
        lines.append("  /config set base_url https://...")
        lines.append("  /config set model gpt-4")
        lines.append("  /config set temperature 0.7")
        lines.append("  /config set streaming false")
        return "\n".join(lines)

    if args[0] == "set" and len(args) >= 2:
        try:
            raw_key = args[1].lower()
            key = VALID_KEYS.get(raw_key)

            if not key:
                return f"[red]Invalid key: {args[1]}[/red]\n[yellow]Valid: api_key, base_url, model, temperature[/yellow]"

            value = " ".join(args[2:])

            old_value = app_ref.config.get(key)

            if key == "temperature":
                try:
                    value = float(value)
                except ValueError:
                    return "[red]Temperature must be a number[/red]"

            if key == "streaming":
                value = value.lower() in ("true", "1", "yes", "on")

            app_ref.config[key] = value
            await app_ref.storage.save_config(app_ref.config)

            if key == "api_key" and value:
                from .llm import OpenAIClient

                app_ref.llm = OpenAIClient(
                    api_key=value,
                    base_url=app_ref.config.get(
                        "base_url", "https://api.openai.com/v1"
                    ),
                    model=app_ref.config.get("model", "gpt-4"),
                )
                app_ref.llm._messages = app_ref.llm._messages or []

            return f"[green]Updated {key}: {old_value or '(empty)'} -> {value}[/green]"
        except Exception as e:
            return f"[red]Error: {e}[/red]"

    return "[yellow]Usage: /config set <key> <value>[/yellow]\nExample: /config set api_key sk-..."


async def handle_mcp(app_ref, args: List[str]) -> str:
    if not args:
        servers = await list_mcp_servers()
        if not servers:
            return "[yellow]No MCP servers connected.[/yellow]\n[dim]Use /mcp add local|remote ...[/dim]"

        lines = ["[cyan]Connected MCP Servers:[/cyan]", ""]
        for name in servers:
            client = get_mcp_client(name)
            if client and client.server_info:
                lines.append(
                    f"  [green]{name}[/green] ({client.server_info.name} v{client.server_info.version})"
                )
            else:
                lines.append(f"  [green]{name}[/green]")
        lines.append("")
        lines.append("[dim]Use /mcp add local|remote ... or /mcp remove <name>[/dim]")
        return "\n".join(lines)

    if args[0] == "add":
        if len(args) < 3:
            return """[yellow]Usage:[/yellow]
  /mcp add local <name> <command> [args...]
    Example: /mcp add local memory npx -y @modelcontextprotocol/server-memory
  
  /mcp add remote <name> <url>
    Example: /mcp add remote myserver https://mcp.example.com/sse"""

        server_type = args[1]

        if server_type == "local":
            if len(args) < 4:
                return (
                    "[yellow]Usage: /mcp add local <name> <command> [args...][/yellow]"
                )

            name = args[2]
            command = args[3]
            server_args = args[4:] if len(args) > 4 else []

            try:
                client = await connect_to_mcp_server(name, command, server_args)
                app_ref.mcp_clients[name] = client

                servers = app_ref.config.get("mcp_servers", [])
                servers.append(
                    {
                        "name": name,
                        "type": "local",
                        "command": command,
                        "args": server_args,
                    }
                )
                app_ref.config["mcp_servers"] = servers
                await app_ref.storage.save_config(app_ref.config)

                return f"[green]Connected to MCP server: {name}[/green]"
            except Exception as e:
                return f"[red]Failed to connect to {name}: {e}[/red]"

        elif server_type == "remote":
            if len(args) < 4:
                return "[yellow]Usage: /mcp add remote <name> <url>[/yellow]"

            name = args[2]
            url = args[3]

            try:
                client = await connect_to_mcp_server_remote(name, url)
                app_ref.mcp_clients[name] = client

                servers = app_ref.config.get("mcp_servers", [])
                servers.append({"name": name, "type": "remote", "url": url})
                app_ref.config["mcp_servers"] = servers
                await app_ref.storage.save_config(app_ref.config)

                return f"[green]Connected to MCP server: {name}[/green]"
            except Exception as e:
                return f"[red]Failed to connect to {name}: {e}[/red]"

        else:
            return f"[red]Unknown server type: {server_type}[/red]\n[yellow]Use 'local' or 'remote'[/yellow]"

    if args[0] == "remove":
        if len(args) < 2:
            return "[yellow]Usage: /mcp remove <name>[/yellow]"

        name = args[1]
        try:
            await disconnect_mcp_server(name)
            if name in app_ref.mcp_clients:
                del app_ref.mcp_clients[name]

            servers = app_ref.config.get("mcp_servers", [])
            servers = [s for s in servers if s.get("name") != name]
            app_ref.config["mcp_servers"] = servers
            await app_ref.storage.save_config(app_ref.config)

            return f"[green]Disconnected MCP server: {name}[/green]"
        except Exception as e:
            return f"[red]Error removing {name}: {e}[/red]"

    return "[yellow]Usage: /mcp [add local|remote ...|remove ...][/yellow]"


async def handle_tools(app_ref, args: List[str]) -> str:
    if not args or args[0] != "run":
        all_tools: List[tuple] = []

        for name, client in app_ref.mcp_clients.items():
            try:
                tools = await client.list_tools()
                for tool in tools:
                    all_tools.append((name, tool))
            except Exception:
                pass

        if not all_tools:
            return "[yellow]No tools available.[/yellow]\n[dim]Connect MCP servers with /mcp add[/dim]"

        lines = ["[cyan]Available Tools:[/cyan]", ""]
        for server_name, tool in all_tools:
            desc = (
                tool.description[:50] + "..."
                if len(tool.description) > 50
                else tool.description
            )
            lines.append(f"  [green]{tool.name}[/green] ({server_name})")
            lines.append(f"    {desc}")
        lines.append("")
        lines.append("[dim]Use /tools run <name> <args-json> to execute[/dim]")
        return "\n".join(lines)

    if args[0] == "run":
        if len(args) < 2:
            return "[yellow]Usage: /tools run <name> [args-json][/yellow]"

        tool_name = args[1]
        tool_args = {}
        if len(args) > 2:
            try:
                tool_args = json.loads(" ".join(args[2:]))
            except json.JSONDecodeError:
                return "[red]Invalid JSON in arguments[/red]"

        for server_name, client in app_ref.mcp_clients.items():
            try:
                result = await client.call_tool(tool_name, tool_args)
                content = result.get("content", [])
                if isinstance(content, list):
                    text = "\n".join(
                        c.get("text", "") for c in content if c.get("text")
                    )
                else:
                    text = str(content)
                return f"[green]Result from {tool_name}:[/green]\n{text}"
            except Exception:
                continue

        return f"[red]Tool '{tool_name}' not found or execution failed[/red]"

    return "[yellow]Usage: /tools [run <name> args-json][/yellow]"


async def handle_sessions(app_ref, args: List[str]) -> str:
    if not args or args[0] != "load":
        conversations = await app_ref.storage.list_conversations()

        if not conversations:
            return "[yellow]No saved sessions.[/yellow]\n[dim]Use /save [name] to save current chat[/dim]"

        lines = ["[cyan]Saved Sessions:[/cyan]", ""]
        for name in sorted(conversations, reverse=True)[:10]:
            lines.append(f"  [green]{name}[/green]")
        lines.append("")
        lines.append("[dim]Use /sessions load <name> to load a session[/dim]")
        return "\n".join(lines)

    if args[0] == "load":
        if len(args) < 2:
            return "[yellow]Usage: /sessions load <name>[/yellow]"

        name = args[1]
        conv = await app_ref.storage.load_conversation(name)

        if not conv:
            return f"[red]Session '{name}' not found[/red]"

        messages = conv.get("messages", [])
        app_ref.llm.load_messages(messages)
        app_ref.current_chat_name = name

        return f"[green]Loaded session: {name}[/green] ({len(messages)} messages)"

    return "[yellow]Usage: /sessions [load <name>][/yellow]"


async def handle_save(app_ref, args: List[str]) -> str:
    messages = app_ref.llm.messages

    if not messages:
        return "[yellow]Nothing to save (no messages)[/yellow]"

    name = args[0] if args else None
    if not name:
        first_msg = messages[0].get("content", "")[:30] if messages else "chat"
        name = first_msg.replace(" ", "_").replace("/", "").replace("\\", "")[:20]

    conv = {
        "title": name,
        "messages": messages,
        "updated": __import__("datetime").datetime.now().isoformat(),
    }

    await app_ref.storage.save_conversation(name, conv)
    app_ref.current_chat_name = name

    return f"[green]Saved session: {name}[/green]"


async def handle_clear(app_ref, args: List[str]) -> str:
    app_ref.llm.clear_messages()
    app_ref.current_chat_name = "default"
    return "[yellow]Conversation cleared[/yellow]"


async def handle_model(app_ref, args: List[str]) -> str:
    if not args or args[0] != "set":
        current = app_ref.config.get("model", "gpt-4")
        return f"[cyan]Current model:[/cyan] {current}\n[dim]Use /model set <name> to change[/dim]"

    if args[0] == "set":
        if len(args) < 2:
            return "[yellow]Usage: /model set <model-name>[/yellow]"

        model = args[1]
        app_ref.config["model"] = model

        if app_ref.llm:
            app_ref.llm.model = model

        await app_ref.storage.save_config(app_ref.config)
        return f"[green]Model set to: {model}[/green]"

    return "[yellow]Usage: /model [set <name>][/yellow]"


async def handle_quit(app_ref, args: List[str]) -> str:
    app_ref.running = False
    return "[dim]Goodbye![/dim]"


async def handle_system_prompt(app_ref, args: List[str]) -> str:
    if not args or args[0] != "set":
        current = app_ref.config.get("system_prompt", "")
        if current:
            return f"[cyan]Current system prompt:[/cyan]\n{current}\n\n[dim]Use /system_prompt set <text> to change[/dim]"
        return f"[cyan]No system prompt set.[/cyan]\n[dim]Use /system_prompt set <text> to set one[/dim]"

    if args[0] == "set":
        system_prompt = " ".join(args[1:])
        app_ref.config["system_prompt"] = system_prompt
        app_ref.system_prompt = system_prompt
        await app_ref.storage.save_config(app_ref.config)

        if app_ref.llm and hasattr(app_ref.llm, "system_prompt"):
            app_ref.llm.system_prompt = system_prompt

        return f"[green]System prompt set[/green]"

    return "[yellow]Usage: /system_prompt [set <text>][/yellow]"


COMMANDS: Dict[str, Callable] = {
    "/help": handle_help,
    "/new": handle_new,
    "/sessions": handle_sessions,
    "/save": handle_save,
    "/clear": handle_clear,
    "/config": handle_config,
    "/model": handle_model,
    "/mcp": handle_mcp,
    "/tools": handle_tools,
    "/quit": handle_quit,
    "/exit": handle_quit,
    "/system_prompt": handle_system_prompt,
}


def get_command_handler(command: str) -> Optional[Callable]:
    return COMMANDS.get(command)


def get_all_commands() -> List[str]:
    return list(COMMANDS.keys())
