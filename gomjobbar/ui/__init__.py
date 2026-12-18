"""Operator UI for the Gom-Jobbar pipeline (Decision 0022).

Home + Admin. Import `gomjobbar.ui.loop` / `autorun` without Streamlit.
"""

from __future__ import annotations

__all__ = ["run"]


def run() -> None:
    from .app import run as _run

    _run()
