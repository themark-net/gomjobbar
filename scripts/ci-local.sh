#!/usr/bin/env bash
# Local mirror of .github/workflows/ci.yml — run this *before* pushing so we
# do not burn GitHub Actions minutes on failures already visible here.
#
# Usage:
#   ./scripts/ci-local.sh              # native Python 3.12 venv (fast)
#   ./scripts/ci-local.sh podman       # containerized, closer to ubuntu-latest
#   ./scripts/ci-local.sh native --skip-secrets
#   ./scripts/ci-local.sh --only-secrets
#
# Exit non-zero on first failed step (same as CI without continue-on-error).

set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

MODE="${1:-native}"
if [[ "$MODE" == --* ]]; then
  MODE="native"
else
  shift || true
fi

SKIP_SECRETS=0
ONLY_SECRETS=0
for arg in "$@"; do
  case "$arg" in
    --skip-secrets) SKIP_SECRETS=1 ;;
    --only-secrets|--only=secrets) ONLY_SECRETS=1 ;;
    -h|--help)
      sed -n '2,16p' "$0"
      exit 0
      ;;
    *)
      echo "Unknown option: $arg" >&2
      exit 2
      ;;
  esac
done

# Keep in sync with .github/workflows/ci.yml
PYTHON_IMAGE="${CI_PYTHON_IMAGE:-docker.io/library/python:3.12-bookworm}"
TRUFFLEHOG_IMAGE="${CI_TRUFFLEHOG_IMAGE:-ghcr.io/trufflesecurity/trufflehog:3.95.9}"
# Install targets (array — do not quote as one string)
PIP_PKGS=(-e ".[documents,ui,pdf]" ruff pyright pytest pytest-mock)
RUFF_TARGETS=(gomjobbar tests streamlit_app.py gom_jobbar.py)

# SELinux-friendly mount (no-op where :Z is ignored)
volume_flags() {
  if [[ -n "${CI_PODMAN_VOLUME_OPTS:-}" ]]; then
    echo "$CI_PODMAN_VOLUME_OPTS"
  elif [[ "$(uname -s)" == Linux ]] && command -v getenforce >/dev/null 2>&1; then
    echo ":Z"
  else
    echo ""
  fi
}

step() {
  echo ""
  echo "======== $* ========"
}

need_cmd() {
  command -v "$1" >/dev/null 2>&1 || {
    echo "Missing required command: $1" >&2
    exit 1
  }
}

run_secret_scan() {
  step "Secret scan (trufflehog ${TRUFFLEHOG_IMAGE##*:})"
  need_cmd podman
  local z log status mounts=() common
  z="$(volume_flags)"
  # A worktree .git file points at the host git common dir. Mount that dir
  # read-only at the same path so git mode works. A real git error must fail
  # the step. Do not fall back to a scan that exits 0.
  if [[ -f "${ROOT}/.git" ]]; then
    common="$(git -C "${ROOT}" rev-parse --git-common-dir)"
    if [[ "${common}" != /* ]]; then
      common="$(cd "${ROOT}" && cd "${common}" && pwd)"
    fi
    mounts+=(-v "${common}:${common}:ro")
  fi
  log="$(mktemp)"
  set +e
  podman run --rm \
    -v "${ROOT}:/src${z}" \
    ${mounts[@]+"${mounts[@]}"} \
    -w /src \
    -e GIT_CONFIG_COUNT=1 \
    -e GIT_CONFIG_KEY_0=safe.directory \
    -e GIT_CONFIG_VALUE_0='*' \
    "$TRUFFLEHOG_IMAGE" \
    git file:///src \
    --results=verified \
    --exclude-paths=/src/.trufflehog-exclude \
    --fail \
    >"${log}" 2>&1
  status=$?
  set -e
  cat "${log}"
  # Git mode scans committed history only. Uncommitted files are not scanned,
  # which is fine for a pinned SHA. Any "fatal:" line or a git error line
  # fails the step, not only a known list of messages.
  if grep -E -i -q 'fatal:|repository does not exist|exit status 128|(error|failed).{0,80}\bgit\b|\bgit\b.{0,80}(error|failed)' "${log}"; then
    echo "Secret scan failed: trufflehog git mode hit a git error and must not pass." >&2
    rm -f "${log}"
    exit 1
  fi
  rm -f "${log}"
  if [[ "${status}" -ne 0 ]]; then
    exit "${status}"
  fi
}

run_python_ci_native() {
  need_cmd python3
  step "Install dependencies (native venv .venv-ci)"
  if [[ ! -d .venv-ci ]]; then
    if command -v uv >/dev/null 2>&1; then
      uv venv .venv-ci --python 3.12
    else
      python3 -m venv .venv-ci
    fi
  fi
  # shellcheck disable=SC1091
  source .venv-ci/bin/activate
  if command -v uv >/dev/null 2>&1; then
    uv pip install -q "${PIP_PKGS[@]}"
  else
    python -m ensurepip --upgrade >/dev/null 2>&1 || true
    python -m pip install -q --upgrade pip
    pip install -q "${PIP_PKGS[@]}"
  fi

  step "Lint with ruff"
  ruff check "${RUFF_TARGETS[@]}"

  step "Type check with pyright"
  pyright

  step "Run tests"
  pytest -q --tb=short
}

run_python_ci_podman() {
  need_cmd podman
  local z
  z="$(volume_flags)"
  step "Python CI in ${PYTHON_IMAGE}"
  # Match GHA: fresh env, pip install editable package + tools, then checks
  podman run --rm \
    -v "${ROOT}:/src${z}" \
    -w /src \
    -e PIP_DISABLE_PIP_VERSION_CHECK=1 \
    -e PYTHONDONTWRITEBYTECODE=1 \
    "$PYTHON_IMAGE" \
    bash -ec '
      set -euo pipefail
      export DEBIAN_FRONTEND=noninteractive
      apt-get update
      apt-get install -y --no-install-recommends poppler-utils
      python -m pip install -q --upgrade pip
      pip install -q -e ".[documents,ui,pdf]" ruff pyright pytest pytest-mock
      echo "--- ruff ---"
      ruff check gomjobbar tests streamlit_app.py gom_jobbar.py
      echo "--- pyright ---"
      pyright
      echo "--- pytest ---"
      pytest -q --tb=short
    '
}

echo "Local CI (mirrors .github/workflows/ci.yml)  mode=${MODE}  root=${ROOT}"

if [[ "$ONLY_SECRETS" -eq 1 ]]; then
  run_secret_scan
  echo ""
  echo "OK: secret scan only."
  exit 0
fi

case "$MODE" in
  native)
    run_python_ci_native
    ;;
  podman|container)
    run_python_ci_podman
    ;;
  *)
    echo "Usage: $0 [native|podman] [--skip-secrets|--only-secrets]" >&2
    exit 2
    ;;
esac

if [[ "$SKIP_SECRETS" -eq 0 ]]; then
  run_secret_scan
else
  echo ""
  echo "(skipped secret scan)"
fi

echo ""
echo "OK: local CI passed. Safe to push if git status is what you intend."
