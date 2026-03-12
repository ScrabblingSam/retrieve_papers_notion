#!/usr/bin/env python3
"""Initialize the local SQLite experimental database."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = PROJECT_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from rna_literature_mcp.config import DEFAULT_DB_PATH  # noqa: E402
from rna_literature_mcp.database import initialize_database  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint."""

    parser = argparse.ArgumentParser(description="Initialize the experimental SQLite database.")
    parser.add_argument("--db-path", type=Path, default=DEFAULT_DB_PATH, help="Target SQLite path.")
    parser.add_argument("--force", action="store_true", help="Replace the database if it already exists.")
    args = parser.parse_args(argv)

    db_path = initialize_database(args.db_path, replace=args.force)
    print(db_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
