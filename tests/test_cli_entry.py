"""Operate-or-FAIL: the installed CLI answers ``--help`` without an LLM.

How this fails:
- ``gomjobbar/__main__.py`` stops delegating to ``main_cli`` → ``python -m``
  exits non-zero or prints no usage.
- The console script is missing beside ``sys.executable`` (venv not activated,
  or ``sys.executable`` was realpath'd off the venv symlink) → ``shutil.which``
  returns nothing and this test fails.

Recover: run with ``.venv-ci/bin/python`` from the repo root (``./scripts/ci-local.sh``
activates that venv). Do not require a ``gomjobbar`` entry on ``PATH``.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
_DROP_KEYS = (
    "GROK_API_KEY",
    "XAI_API_KEY",
    "OPENAI_API_KEY",
    "ANTHROPIC_API_KEY",
)


def _clean_env() -> dict[str, str]:
    env = os.environ.copy()
    for key in _DROP_KEYS:
        env.pop(key, None)
    env["USE_OLLAMA"] = "false"
    return env


def _assert_help(proc: subprocess.CompletedProcess[str]) -> None:
    assert proc.returncode == 0, proc.stderr
    assert "usage" in proc.stdout.lower()
    assert "gomjobbar" in proc.stdout.lower()


def test_python_m_gomjobbar_help() -> None:
    proc = subprocess.run(
        [sys.executable, "-m", "gomjobbar", "--help"],
        cwd=_ROOT,
        env=_clean_env(),
        capture_output=True,
        text=True,
        check=False,
    )
    _assert_help(proc)


def test_console_script_help_beside_interpreter() -> None:
    """``.venv-ci/bin/gomjobbar`` when pytest is that venv's Python.

    ``shutil.which`` is pointed at ``dirname(sys.executable)`` only.
    Do not ``realpath`` the interpreter: the venv ``python`` is a symlink
    and the script lives next to the symlink, not next to the base binary.
    """
    script = shutil.which("gomjobbar", path=os.path.dirname(sys.executable))
    assert script, f"gomjobbar not beside {sys.executable}"
    proc = subprocess.run(
        [script, "--help"],
        cwd=_ROOT,
        env=_clean_env(),
        capture_output=True,
        text=True,
        check=False,
    )
    _assert_help(proc)
