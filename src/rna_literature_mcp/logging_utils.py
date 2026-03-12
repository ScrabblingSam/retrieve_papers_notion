"""Logging helpers."""

from __future__ import annotations

import logging
import sys


def configure_logging(level_name: str) -> None:
    """Configure stderr logging without touching stdout."""

    level = getattr(logging, level_name.upper(), logging.INFO)
    logging.basicConfig(
        level=level,
        stream=sys.stderr,
        format="%(asctime)s %(levelname)s %(name)s - %(message)s",
    )
