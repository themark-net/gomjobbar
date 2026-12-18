"""Support `python -m gomjobbar` for the clean package (Decision 0010)."""

from .cli import main_cli
import sys

if __name__ == "__main__":
    raise SystemExit(main_cli(sys.argv[1:]))
