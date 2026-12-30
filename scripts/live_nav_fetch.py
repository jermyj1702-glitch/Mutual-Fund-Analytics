"""Wrapper exposing live NAV fetching inside scripts/ while keeping a single source of truth."""

from pathlib import Path
import sys

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from live_nav_fetch import SCHEMES, fetch_nav, main, validate_existing_live_files

__all__ = ["SCHEMES", "fetch_nav", "main", "validate_existing_live_files"]

if __name__ == "__main__":
    main()
