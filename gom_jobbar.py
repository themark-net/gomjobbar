"""Compatibility shim for gom_jobbar (Decision 0010 package refactor).

The real implementation now lives in the `gomjobbar` package directory.
Legacy imports (`from gom_jobbar import ...`) and `python -m gom_jobbar`
continue to work via this thin re-export layer.

Prefer the new import style going forward:
    from gomjobbar import GomJobbar, load_journal_from, ...
    gomjobbar journal ...
"""

import warnings

# Re-export the entire public API from the new package
from gomjobbar import *  # noqa: F401,F403
from gomjobbar.cli import main_cli as _main_cli  # noqa: F401

# Keep the old name working for entry points that still reference "gom_jobbar:main_cli"
def main_cli(argv: list[str] | None = None) -> int:
    warnings.warn(
        "The top-level 'gom_jobbar' module is a compatibility shim. "
        "Use 'import gomjobbar' and the 'gomjobbar' console script (or python -m gomjobbar) going forward. "
        "See Decision 0010.",
        DeprecationWarning,
        stacklevel=2,
    )
    return _main_cli(argv)


if __name__ == "__main__":
    import sys
    raise SystemExit(main_cli(sys.argv[1:]))


# (Legacy implementation removed by Decision 0010 package refactor.
# (All original logic moved to gomjobbar/ per Decision 0010.)
