"""
CLI untuk autohedge-risk-intelligence.
"""

import sys
from typing import Any

import uvicorn


def run_server(host: str = "0.0.0.0", port: int = 8000, reload: bool = False) -> None:
    """Run the API server."""
    from autohedge_risk_intelligence.api import app

    uvicorn.run(
        app,
        host=host,
        port=port,
        reload=reload,
    )


def main() -> None:
    """Main CLI entry point."""
    import argparse

    parser = argparse.ArgumentParser(
        description="AutoHedge Risk Intelligence Engine"
    )
    subparsers = parser.add_subparsers(dest="command", help="Available commands")

    # Server command
    server_parser = subparsers.add_parser("server", help="Run the API server")
    server_parser.add_argument("--host", default="0.0.0.0", help="Host to bind to")
    server_parser.add_argument("--port", type=int, default=8000, help="Port to bind to")
    server_parser.add_argument(
        "--reload", action="store_true", help="Enable auto-reload"
    )

    # Test command
    test_parser = subparsers.add_parser("test", help="Run tests")

    args = parser.parse_args()

    if args.command == "server":
        run_server(host=args.host, port=args.port, reload=args.reload)
    elif args.command == "test":
        import subprocess

        sys.exit(subprocess.run(["pytest", "-v"]).returncode)
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
