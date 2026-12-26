"""CLI entrypoint for launching the OSTEP Unified System Studio server."""

from __future__ import annotations

import argparse
import logging

import uvicorn

from sim_visualiser.config import DEFAULT_HOST, DEFAULT_PORT

logger = logging.getLogger("sim_visualiser")


def main() -> None:
    parser = argparse.ArgumentParser(description="Launch the OSTEP Unified System Visualiser Studio.")
    parser.add_argument("--host", default=DEFAULT_HOST, help=f"Bind host (default: {DEFAULT_HOST})")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT, help=f"Bind port (default: {DEFAULT_PORT})")
    parser.add_argument("--reload", action="store_true", help="Enable auto-reload for development")
    args = parser.parse_args()

    logger.info("Starting OSTEP System Studio at http://%s:%d", args.host, args.port)
    uvicorn.run(
        "sim_visualiser.server.app:app",
        host=args.host,
        port=args.port,
        reload=args.reload,
        log_level="info",
    )


if __name__ == "__main__":
    main()
