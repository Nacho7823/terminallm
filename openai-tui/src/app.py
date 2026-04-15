import asyncio
from .cli import run_cli


def main():
    asyncio.run(run_cli())


if __name__ == "__main__":
    main()
