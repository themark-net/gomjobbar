# Runbook: Local CI (before GitHub Actions)

**Goal:** Reproduce the `CI` workflow (`.github/workflows/ci.yml`) on this machine so failed lint/types/tests never waste a GitHub run.

## What GitHub CI does

| Step | Tool |
|------|------|
| Install | `pip install -e ".[documents,ui]" ruff pyright pytest pytest-mock` |
| Lint | `ruff check gomjobbar tests streamlit_app.py gom_jobbar.py` |
| Types | `pyright` |
| Tests | `pytest -q --tb=short` |
| Secrets | TruffleHog verified-only + `.trufflehog-exclude` |

**Not in local Python CI:** the Release workflow (PyInstaller / wheel upload) — only runs on release / manual dispatch.

## Quick start

```bash
cd /path/to/gomjobbar

# Fast: host Python 3.12 + .venv-ci (default)
./scripts/ci-local.sh

# Closer to ubuntu-latest: official Python 3.12 image via Podman
./scripts/ci-local.sh podman

# Python checks only (no TruffleHog pull)
./scripts/ci-local.sh native --skip-secrets

# Secrets only
./scripts/ci-local.sh --only-secrets
```

Requires: `bash`, `python3` (native mode) or `podman` (podman / secret scan).  
Optional: `uv` for faster native venv creation.

## Recommended workflow

1. Edit / commit locally.
2. `./scripts/ci-local.sh` (or `podman` if you changed env/deps).
3. Only then `git push`.
4. Use GitHub Actions as confirmation, not as the first feedback loop.

## Keeping it in sync

When you change `.github/workflows/ci.yml` install flags or check commands, update the constants at the top of `scripts/ci-local.sh` (`PIP_PACKAGES`, `RUFF_TARGETS`, image tags).

TruffleHog image tag should match the action pin in `ci.yml` (currently `v3.95.9` → image `3.95.9`).

## Env overrides

| Variable | Default | Purpose |
|----------|---------|---------|
| `CI_PYTHON_IMAGE` | `docker.io/library/python:3.12-bookworm` | Podman Python image |
| `CI_TRUFFLEHOG_IMAGE` | `ghcr.io/trufflesecurity/trufflehog:3.95.9` | Secret scan image |
| `CI_PODMAN_VOLUME_OPTS` | auto `:Z` on SELinux | Volume mount suffix |

## Differences from GitHub

| Topic | Local | GitHub |
|-------|--------|--------|
| OS | host or bookworm container | `ubuntu-latest` (24.04) |
| Checkout | working tree as-is | clean clone |
| Secret scan | `git` mode. A git error fails the step. A worktree mounts the git common dir read-only at its host path | TruffleHog Action |
| Cache | local venv / image layers | Actions pip cache |

If local passes and GitHub fails, compare Python patch version and whether uncommitted files exist only on one side.
