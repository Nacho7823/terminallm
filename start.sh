PYTHONPATH=/mnt/sda3/Projects/openaiclient python -c "
import asyncio
from openai_tui.src.cli import run_cli
asyncio.run(run_cli())
"
