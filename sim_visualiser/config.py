"""Central configuration and structured logging for sim_visualiser."""

from __future__ import annotations

import logging
from pathlib import Path

PACKAGE_DIR = Path(__file__).resolve().parent
REPO_ROOT = PACKAGE_DIR.parent
STATIC_DIR = PACKAGE_DIR / "static"
CACHE_DIR = REPO_ROOT / ".ostep_viz_cache"

DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 8765

MAX_STEP_HISTORY = 1500
MAX_SCRIPT_STEPS = 15000
MAX_TRACE_EVENTS = 5000


def configure_logging(level: int = logging.INFO) -> logging.Logger:
    """Configure consistent application logging and return root package logger."""
    logger = logging.getLogger("sim_visualiser")
    if not logger.handlers:
        handler = logging.StreamHandler()
        formatter = logging.Formatter(
            "[%(asctime)s] %(levelname)s %(name)s: %(message)s",
            datefmt="%H:%M:%S",
        )
        handler.setFormatter(formatter)
        logger.addHandler(handler)
    logger.setLevel(level)
    return logger


logger = configure_logging()
