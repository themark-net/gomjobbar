#!/usr/bin/env bash
# Seed the simulation dogfood journal (dummy Alex Example data, no live IMAP).
#
# Usage:
#   ./scripts/seed-sim-dogfood.sh
#   ./scripts/seed-sim-dogfood.sh --force
#   ./scripts/seed-sim-dogfood.sh --user sim --db artifacts/sim-dogfood/journal.db
#   ./scripts/seed-sim-dogfood.sh --print-role 0
#
# Default DB is artifacts/sim-dogfood/journal.db (gitignored). Does not write
# gomjobbar_journal.db or user key "default" unless you pass --force.
# See docs/ops/sim-dogfood-checklist.md

set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

if [[ ! -f pyproject.toml ]]; then
  echo "ERROR: run from the gom-jobbar repo root (pyproject.toml missing)." >&2
  exit 1
fi

exec uv run python -m gomjobbar.sim_dogfood "$@"
