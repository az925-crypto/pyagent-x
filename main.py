#!/usr/bin/env python3
"""
OSINT Agent-X — Python version
Usage:
  python main.py          → Start CLI (interactive terminal)
  python main.py --server → Start web server
  python main.py --cli    → Start CLI (explicit)
"""
import sys
import os
from dotenv import load_dotenv

load_dotenv()

# Inject stored config/credentials (~/.config/agent-x/, ~/.local/share/agent-x/)
# into the environment without overriding anything already set by env/.env.
from agent import config as agent_config
agent_config.load_into_env()


def main():
    args = sys.argv[1:]
    if args and args[0] in ("--setup", "setup"):
        from rich.console import Console
        from agent.setup_wizard import run_setup
        run_setup(Console())
        return
    if args and args[0] in ("--server", "-s"):
        from server import start_server
        port = int(os.environ.get("PORT", "3000"))
        host = os.environ.get("HOST", "127.0.0.1")
        start_server(host=host, port=port)
    else:
        from cli import main as cli_main
        cli_main()


if __name__ == "__main__":
    main()
