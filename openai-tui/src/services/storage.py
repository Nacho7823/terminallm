import json
import os
from pathlib import Path
from typing import Optional, List, Dict, Any
import aiofiles


class Storage:
    def __init__(self, data_dir: str = os.path.expanduser("~/.openai-tui")):
        self.data_dir = Path(data_dir)
        self.conversations_dir = self.data_dir / "conversations"
        self.conversations_dir.mkdir(parents=True, exist_ok=True)
        self.config_file = self.data_dir / "config.json"

    async def load_config(self) -> Dict[str, Any]:
        default_config = {
            "api_key": "",
            "base_url": "https://api.openai.com/v1",
            "model": "gpt-4",
            "temperature": 0.7,
            "mcp_servers": [],
        }
        if self.config_file.exists():
            async with aiofiles.open(self.config_file, "r") as f:
                content = await f.read()
                return {**default_config, **json.loads(content)}
        return default_config

    async def save_config(self, config: Dict[str, Any]) -> None:
        async with aiofiles.open(self.config_file, "w") as f:
            await f.write(json.dumps(config, indent=2))

    async def load_conversation(self, name: str) -> Optional[Dict[str, Any]]:
        file_path = self.conversations_dir / f"{name}.json"
        if file_path.exists():
            async with aiofiles.open(file_path, "r") as f:
                content = await f.read()
                return json.loads(content)
        return None

    async def save_conversation(self, name: str, conversation: Dict[str, Any]) -> None:
        file_path = self.conversations_dir / f"{name}.json"
        async with aiofiles.open(file_path, "w") as f:
            await f.write(json.dumps(conversation, indent=2))

    async def list_conversations(self) -> List[str]:
        return [f.stem for f in self.conversations_dir.glob("*.json")]

    async def delete_conversation(self, name: str) -> bool:
        file_path = self.conversations_dir / f"{name}.json"
        if file_path.exists():
            file_path.unlink()
            return True
        return False

    async def export_conversation(self, name: str, format: str = "json") -> str:
        conv = await self.load_conversation(name)
        if not conv:
            return ""
        if format == "markdown":
            lines = [f"# {conv.get('title', name)}", ""]
            for msg in conv.get("messages", []):
                role = msg.get("role", "unknown")
                content = msg.get("content", "")
                tool_calls = msg.get("tool_calls", [])
                lines.append(f"## {role.upper()}")
                lines.append(content)
                for tc in tool_calls:
                    lines.append(f"### Tool Call: {tc.get('function', {}).get('name')}")
                    lines.append(tc.get("function", {}).get("arguments", ""))
                lines.append("")
            return "\n".join(lines)
        return json.dumps(conv, indent=2)
