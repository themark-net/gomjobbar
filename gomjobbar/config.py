"""Shared configuration and logging.

Loaded once at import; respects .env and CAREER_OPS_PATH for loose interop
with sibling career-ops/ (Decision 0005).
"""

from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import Any, Dict

import structlog
from dotenv import load_dotenv

# CLI JSON on stdout (`--print-role`, `score`, `journal --get`) must stay parseable.
# Default structlog writes to stdout and used to break:
#   gomjobbar score USER --job "$(python -m gomjobbar.sim_dogfood --print-role 0)"
# with `Bad --job JSON: Extra data: line 1 column 5`.
# Quiet by default: debug and info lines ("config loaded", "journal upserted")
# cluttered first-run output. Set GOMJOBBAR_LOG_LEVEL=debug or info to see them.
_LEVELS = {"debug": 10, "info": 20, "warning": 30, "error": 40, "critical": 50}
_log_level = _LEVELS.get(os.environ.get("GOMJOBBAR_LOG_LEVEL", "").strip().lower(), 30)
structlog.configure(
    logger_factory=structlog.PrintLoggerFactory(file=sys.stderr),
    wrapper_class=structlog.make_filtering_bound_logger(_log_level),
)
logger = structlog.get_logger("gomjobbar")

_DB_NAME = "gomjobbar_journal.db"


def data_dir() -> Path:
    """Folder for the journal, blobs, artifacts, application rows, and .env.

    ``GOMJOBBAR_DATA_DIR`` when that variable is set. Otherwise
    ``${XDG_DATA_HOME:-$HOME/.local/share}/gomjobbar``. Not the working
    directory and not a path under a checkout.
    """
    raw = os.environ.get("GOMJOBBAR_DATA_DIR", "").strip()
    if raw:
        return Path(raw).expanduser()
    xdg = os.environ.get("XDG_DATA_HOME", "").strip()
    base = Path(xdg).expanduser() if xdg else Path.home() / ".local" / "share"
    return base / "gomjobbar"


def artifacts_dir() -> Path:
    """Default directory for tailored files. Lives under :func:`data_dir`."""
    return data_dir() / "artifacts"


def journal_db_path() -> str:
    """SQLite path. ``JOURNAL_DB_PATH`` wins, even when the data dir is also set."""
    explicit = os.environ.get("JOURNAL_DB_PATH", "").strip()
    if explicit:
        if explicit == ":memory:":
            return explicit
        return str(Path(explicit).expanduser())
    return str(data_dir() / _DB_NAME)


def _load_environment() -> None:
    """Load the data-folder ``.env`` only when ``GOMJOBBAR_DATA_DIR`` is already set.

    Process environment wins. The data-folder file fills unset variables.
    A cwd ``.env`` still fills anything left unset. An XDG folder's ``.env``
    is not read unless the operator pointed ``GOMJOBBAR_DATA_DIR`` at it.
    """
    raw = os.environ.get("GOMJOBBAR_DATA_DIR", "").strip()
    if raw:
        env_file = Path(raw).expanduser() / ".env"
        if env_file.is_file():
            load_dotenv(env_file, override=False)
    load_dotenv()


def load_config() -> Dict[str, Any]:
    """Load env via dotenv + sensible defaults. Respects career-ops adjacent layout if present."""
    _load_environment()
    workspace_root = Path(__file__).resolve().parents[1]  # package dir -> repo root
    # Allow sibling career-ops/ checkout for data sources
    # See Decision 0005 in docs/DECISIONS.md (loose file-level interop, never mutate user layer)
    career_ops_path = os.getenv("CAREER_OPS_PATH", str(workspace_root.parent / "career-ops"))

    smoke = os.getenv("LLM_SMOKE_MODE", "false").lower() in ("1", "true", "yes")
    if os.getenv("GOMJOBBAR_SMOKE", "").lower() in ("1", "true", "yes"):
        smoke = True
    # Default Ollama model is small enough for interactive tests; override for heavy local work.
    default_ollama = "llama3.1:8b" if smoke else os.getenv("OLLAMA_MODEL", "llama3.1:8b")
    cfg = {
        "grok_api_key": os.getenv("GROK_API_KEY") or os.getenv("XAI_API_KEY"),
        "use_ollama": os.getenv("USE_OLLAMA", "false").lower() in ("1", "true", "yes"),
        "ollama_model": os.getenv("OLLAMA_MODEL", default_ollama),
        "ollama_model_smoke": os.getenv("OLLAMA_MODEL_SMOKE", "llama3.1:8b"),
        "ollama_host": os.getenv("OLLAMA_HOST", "http://localhost:11434"),
        "default_model": os.getenv("DEFAULT_MODEL", "xai/grok-4"),
        "temperature": float(os.getenv("TEMPERATURE", "0.7")),
        "max_tokens": int(os.getenv("MAX_TOKENS", "1024")),
        "max_tokens_smoke": int(os.getenv("MAX_TOKENS_SMOKE", "512")),
        "llm_timeout_sec": float(os.getenv("LLM_TIMEOUT_SEC", "120")),
        "max_llm_calls": int(os.getenv("LLM_MAX_CALLS", "6")),
        "llm_smoke_mode": smoke,
        "db_path": journal_db_path(),
        "data_dir": str(data_dir()),
        "artifacts_dir": str(artifacts_dir()),
        "career_ops_path": career_ops_path,
        "reactive_resume_url": os.getenv("REACTIVE_RESUME_URL"),
        "gmx_imap_password": os.getenv("GMX_IMAP_PASSWORD"),
        "gmx_imap_user": os.getenv("GMX_IMAP_USER"),
        "gmx_imap_host": os.getenv("GMX_IMAP_HOST", "imap.gmx.com"),
        "gmx_imap_port": int(os.getenv("GMX_IMAP_PORT", "993")),
        "land_token": os.getenv("GOMJOBBAR_LAND_TOKEN", ""),
        "land_host": os.getenv("GOMJOBBAR_LAND_HOST", "127.0.0.1"),
        "land_port": int(os.getenv("GOMJOBBAR_LAND_PORT", "8765")),
        "land_user": os.getenv("GOMJOBBAR_LAND_USER", ""),
    }
    logger.info(
        "config loaded",
        use_ollama=cfg["use_ollama"],
        model=cfg["default_model"],
        ollama_model=cfg["ollama_model"],
        smoke=cfg["llm_smoke_mode"],
        llm_timeout_sec=cfg["llm_timeout_sec"],
    )
    return cfg


CONFIG: Dict[str, Any] = load_config()
