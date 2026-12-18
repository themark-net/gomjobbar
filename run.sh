#!/usr/bin/env bash
#
# One-command launcher for Gom-Jobbar graphical UI.
#
# Usage:
#   ./run.sh
#   ./run.sh --server.port 8502   # pass extra streamlit args
#
# This script:
# - Ensures a uv-managed virtualenv exists
# - Installs the package in editable mode with the [ui] extra (Streamlit)
# - Launches the Streamlit UI
#
# After first run you only need to re-run this script (or `streamlit run streamlit_app.py`).
# Full features (Grok, catchbox, career-ops interop, etc.) require a properly filled .env
# (copy from .env.example and edit).

set -euo pipefail

echo "==> Gom-Jobbar UI launcher"

# Ensure we're in the project root
if [[ ! -f pyproject.toml ]]; then
  echo "ERROR: Run this from the project root (where pyproject.toml lives)."
  exit 1
fi

# Bootstrap .env if missing (user still needs to fill keys)
if [[ ! -f .env && -f .env.example ]]; then
  echo "==> No .env found — copying .env.example (you must edit it with real keys)"
  cp .env.example .env
fi

echo "==> Running with uv (creates venv + installs editable + [ui] if needed)..."

# The magic one-liner: uv run handles venv creation, then we install editable with extras
# and execute streamlit. Any extra args after -- are passed to streamlit.
uv run \
  --with-editable '.[ui]' \
  streamlit run streamlit_app.py \
  --server.headless true \
  --server.port 8501 \
  "$@"

echo "==> UI exited. Re-run ./run.sh anytime."
